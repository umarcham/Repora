from flask import Blueprint, request, jsonify, send_file, current_app, abort, url_for
import os
import json
import shutil
import time
import requests
from werkzeug.utils import secure_filename
from doc_editor import storage, parsers, llm, applyer, pdf_gen, onlyoffice
from doc_editor.auth import verify_token
from doc_editor import redis_client
from concurrent.futures import ThreadPoolExecutor

# Global thread pool — hard cap of 5 simultaneous report generations.
# Submitting beyond this limit returns a 429 immediately rather than
# spawning unlimited threads that could OOM the server.
_generation_executor = ThreadPoolExecutor(max_workers=5, thread_name_prefix="repora_gen")

doc_bp = Blueprint('doc', __name__)

@doc_bp.route('/api/analytics')
def get_analytics_api():
    current_app.logger.debug("Analytics API route hit")
    data = storage.get_analytics_data()
    return jsonify(data)

@doc_bp.route('/dashboard')
def dashboard():
    # Main dashboard
    return current_app.send_static_file('dashboard.html')

@doc_bp.route('/user/me', methods=['GET'])
@verify_token
def get_user_profile():
    profile = storage.get_provider().get_or_create_user()
    if profile:
        return jsonify(profile)
    return jsonify({"error": "Unauthorized"}), 401

@doc_bp.route('/documents')
@verify_token
def get_documents_list():
    # List all documents for the dashboard
    docs = storage.list_documents()
    return jsonify(docs)

@doc_bp.route('/doc/<doc_id>', methods=['DELETE'])
@verify_token
def delete_doc(doc_id):
    # Delete a document
    success = storage.delete_document(doc_id)
    if success:
        return jsonify({"status": "ok"})
    return jsonify({"error": "Document not found"}), 404

@doc_bp.route('/config')
def get_frontend_config():
    # Expose necessary config to frontend
    return jsonify({
        "onlyoffice_api_url": os.environ.get("ONLYOFFICE_API_URL", "https://onlyoffice.briefdeck.tech/web-apps/apps/api/documents/api.js")
    })

# --- OnlyOffice Routes ---

@doc_bp.route('/doc/<doc_id>/onlyoffice/config')
@verify_token
def get_onlyoffice_config(doc_id):
    host_url = os.environ.get("HOST_URL")
    if not host_url:
        host_url = request.host_url.rstrip('/')
        if "localhost" in host_url or "127.0.0.1" in host_url:
             current_app.logger.warning("Accessing via localhost — OnlyOffice cloud callbacks will FAIL")
        
    base_url = host_url.rstrip('/')
    download_url = f"{base_url}/doc/{doc_id}/raw"
    callback_url = f"{base_url}/doc/{doc_id}/onlyoffice/callback"
    
    current_app.logger.debug(f"OnlyOffice Config — Base: {base_url}")
    current_app.logger.debug(f"OnlyOffice Config — Download URL: {download_url}")
    current_app.logger.debug(f"OnlyOffice Config — Callback URL: {callback_url}")
    
    from doc_editor import storage
    meta = storage.get_metadata(doc_id)
    topic = meta.get("topic", "document") if meta else "document"
    
    safe_topic = "".join([c for c in topic if c.isalnum() or c in (" ", "-", "_")]).strip()
    filename = f"{safe_topic}.docx"
    rev_id = storage.get_latest_revision_id(doc_id)
    key = f"{doc_id}_{rev_id}"
    
    config = onlyoffice.get_config(
        doc_id, 
        filename, 
        request.remote_addr, 
        download_url, 
        callback_url,
        key=key
    )
    return jsonify(config)

@doc_bp.route('/doc/<doc_id>/onlyoffice/callback', methods=['POST'])
def onlyoffice_callback(doc_id):
    data = request.get_json()
    if not data:
        return jsonify({"error": 0})
        
    current_app.logger.info(f"OnlyOffice Callback Received for {doc_id}. Status: {data.get('status')}")
    result = onlyoffice.process_callback(data, doc_id, None)
    
    if result.get("action") == "save":
        current_app.logger.info(f"OnlyOffice triggered SAVE for {doc_id}")
        content = result["content"]
        from doc_editor import storage
        import os
        
        temp_path = os.path.join(storage.BASE_DIR, doc_id, 'temp_oo.docx')
        os.makedirs(os.path.dirname(temp_path), exist_ok=True)
        with open(temp_path, 'wb') as f:
            f.write(content)
            
        from doc_editor import parsers
        new_structure = parsers.parse_docx_to_structure(temp_path)
        
        # Merge metadata and Mermaid attachments from the old structure
        old_structure = storage.get_structure(doc_id)
        if old_structure:
            # 1. Merge global meta
            if "meta" in old_structure:
                if "meta" not in new_structure: new_structure["meta"] = {}
                for k, v in old_structure["meta"].items():
                    if k not in new_structure["meta"] or not new_structure["meta"][k]:
                        new_structure["meta"][k] = v
            
            # 2. Merge paragraph-level metadata (Mermaid assets) using fuzzy matching
            # This handles cases where OnlyOffice parsed an image as an empty paragraph
            old_sections = old_structure.get("sections", [])
            new_sections = new_structure.get("sections", [])
            
            if old_sections and new_sections:
                old_ps = old_sections[0].get("paragraphs", [])
                new_ps = new_sections[0].get("paragraphs", [])
                
                # Simple alignment: if new p is empty and old p at same index was an image/mermaid
                # Or use a slightly more robust "match by length/index"
                for i, new_p in enumerate(new_ps):
                    # If new paragraph is empty OR contains an image (but no text)
                    if not new_p.get("text") or len(new_p.get("text", "")) < 3 or new_p.get("has_image"):
                        # Find closest match in old_ps around index i (expanded range for better stability)
                        for j in range(max(0, i-5), min(len(old_ps), i+6)):
                            old_p = old_ps[j]
                            if old_p.get("mermaid_id") or old_p.get("mermaid_asset"):
                                new_p["mermaid_id"] = old_p.get("mermaid_id")
                                new_p["mermaid_asset"] = old_p.get("mermaid_asset")
                                # Restore mermaid text so patcher treats it as a diagram block
                                if "mermaid" in old_p.get("text", "").lower() or not new_p.get("text"):
                                     new_p["text"] = old_p.get("text", "")
                                break
        
        rev_id = storage.save_revision(doc_id, new_structure, [{"type": "onlyoffice", "desc": "Manual edit in OnlyOffice"}], "OnlyOffice Edit", skip_patch=True)
        
        rev_path = storage.get_revision_path(doc_id, rev_id)
        os.rename(temp_path, rev_path)
        
        # Explicitly sync to GCS since skip_patch=True bypasses the provider's internal upload 
        if hasattr(storage.get_provider(), 'sync_to_gcs'):
            storage.get_provider().sync_to_gcs(doc_id, rev_path)

        current_app.logger.info(f"Successfully processed OnlyOffice callback for doc {doc_id}. New Rev: {rev_id}")
        
    return jsonify({"error": 0})

@doc_bp.route('/doc/<doc_id>/mermaid/<filename>')
def get_mermaid_asset(doc_id, filename):
    path = os.path.join(storage.BASE_DIR, doc_id, 'mermaid', filename)
    if os.path.exists(path):
        return send_file(path)
    return abort(404)

@doc_bp.route('/doc/<doc_id>/raw')
def get_raw_doc(doc_id):
    rev_id = storage.get_latest_revision_id(doc_id)
    if rev_id == "0":
         path = storage.get_revision_path(doc_id, "0")
         if not os.path.exists(path):
             path = os.path.join(current_app.config['UPLOAD_FOLDER'], doc_id, 'original.docx')
    else:
         path = storage.get_revision_path(doc_id, rev_id)
         
    return send_file(path)


@doc_bp.route('/doc/<doc_id>/preview.pdf')
def get_pdf_preview(doc_id):
    try:
        rev_id = storage.get_latest_revision_id(doc_id)
        if rev_id == "0":
             docx_path = storage.get_revision_path(doc_id, "0")
             if not os.path.exists(docx_path):
                 docx_path = os.path.join(current_app.config['UPLOAD_FOLDER'], doc_id, 'original.docx')
        else:
             docx_path = storage.get_revision_path(doc_id, rev_id)

        pdf_dir = os.path.join(current_app.config['UPLOAD_FOLDER'], doc_id, 'previews')
        pdf_name = f"{rev_id}.pdf"
        pdf_path = os.path.join(pdf_dir, pdf_name)
        
        if not os.path.exists(pdf_path):
             generated_path = pdf_gen.convert_to_pdf(docx_path, pdf_dir)
             if generated_path != pdf_path:
                 os.rename(generated_path, pdf_path)
                 
        return send_file(pdf_path)
    except Exception as e:
        current_app.logger.error(f"PDF Gen Error: {e}")
        return jsonify({"error": str(e)}), 500

@doc_bp.route('/')
def landing():
    return current_app.send_static_file('index.html')

@doc_bp.route('/app')
def index():
    return current_app.send_static_file('index1.html')

@doc_bp.route('/analytics')
def analytics():
    return current_app.send_static_file('analytics.html')

@doc_bp.route('/settings')
def settings():
    return current_app.send_static_file('settings.html')

@doc_bp.route('/login')
def login():
    return current_app.send_static_file('login.html')

@doc_bp.route('/signup')
def signup():
    return current_app.send_static_file('signup.html')

@doc_bp.route('/pricing')
def pricing():
    return current_app.send_static_file('pricing.html')

@doc_bp.route('/doc/create', methods=['POST'])
@verify_token
def create_quick_start():
    data = request.json
    topic = data.get('topic')
    institution = data.get('institution', 'Personal')
    report_type = data.get('report_type', 'Report')
    
    if not topic:
        return jsonify({"error": "Topic is required"}), 400

    if not storage.get_provider().deduct_credits(10):
        return jsonify({"error": "Insufficient credits. Full Reports require 10 credits."}), 402

    metadata = {
        "topic": topic,
        "institution": institution,
        "report_type": report_type,
        "industry": data.get('industry', ''),
        "tone": data.get('tone', 'Professional'),
        "length": data.get('length', 'Medium (3-5 pages)'),
        "include_exec": data.get('include_exec', False),
        "include_toc": data.get('include_toc', False),
        "citation_style": data.get('citation_style', 'APA')
    }

    from docx import Document
    import tempfile
    
    # Generate blank localized template
    fd, temp_path = tempfile.mkstemp(suffix='.docx')
    os.close(fd)
    
    try:
        doc = Document()
        doc.add_paragraph(topic, 'Title') # Use explicit Title style
        doc.save(temp_path)
        
        # Dispatch through global Cloud & Local Driver
        with open(temp_path, 'rb') as f_template:
            file_bytes = f_template.read()
            
        doc_id = storage.get_provider().create_document(file_bytes, metadata=metadata, doc_id=data.get('doc_id'))
        structure = storage.get_provider().get_structure(doc_id)
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

    return jsonify({"document_id": doc_id, "status": "created", "structure": structure})

@doc_bp.route('/doc/upload', methods=['POST'])
@verify_token
def upload_file():
    if 'file' not in request.files:
        return jsonify({"error": "No file part"}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400
    if file and file.filename.endswith('.docx'):
        metadata = {
            "topic": request.form.get('topic', 'Untitled Report'),
            "institution": request.form.get('institution', ''),
            "report_type": request.form.get('report_type', 'Research Paper'),
            "industry": request.form.get('industry', ''),
            "tone": request.form.get('tone', 'Professional'),
            "length": request.form.get('length', 'Medium (3-5 pages)'),
            "include_exec": request.form.get('include_exec') == 'true',
            "include_toc": request.form.get('include_toc') == 'true',
            "citation_style": request.form.get('citation_style', 'APA')
        }
        
        doc_id = storage.create_document(file, metadata=metadata)
        structure = storage.get_structure(doc_id)
        return jsonify({"document_id": doc_id, "structure": structure})
    
    if file and file.filename.lower().endswith('.pdf'):
        import time
        doc_id = str(int(time.time() * 1000))
        doc_dir = os.path.join(storage.BASE_DIR, doc_id)
        os.makedirs(doc_dir, exist_ok=True)
        
        pdf_path = os.path.join(doc_dir, 'reference.pdf')
        file.save(pdf_path)
        
        from doc_editor import pdf_utils
        text = pdf_utils.extract_text_from_pdf(pdf_path)
        styles = pdf_utils.extract_styles_from_pdf(pdf_path)
        
        storage.save_reference_text(doc_id, text)
        storage.save_style_reference(doc_id, styles)
        
        return jsonify({
            "document_id": doc_id, 
            "status": "reference_loaded",
            "message": "PDF reference loaded. I can now replicate the exact formatting."
        })

    if file and file.filename.lower().endswith(('.png', '.jpg', '.jpeg')):
        import time
        import base64
        doc_id = str(int(time.time() * 1000))
        doc_dir = os.path.join(storage.BASE_DIR, doc_id)
        os.makedirs(doc_dir, exist_ok=True)
        
        img_path = os.path.join(doc_dir, 'reference' + os.path.splitext(file.filename)[1])
        file.save(img_path)
        
        # Analyze image via Vision LLM
        with open(img_path, "rb") as f:
            img_data = base64.b64encode(f.read()).decode('utf-8')
            
        from doc_editor.agents import section_agent
        analysis = section_agent.analyze_image_reference(img_data, file.content_type)
        
        storage.save_reference_text(doc_id, analysis.get('text', ''))
        storage.save_style_reference(doc_id, analysis.get('styles', {}))
        
        return jsonify({
            "document_id": doc_id, 
            "status": "reference_loaded",
            "message": "Vision Analysis Complete: I have extracted the headings and formatting requirements from your photo."
        })

    return jsonify({"error": "Invalid file type. Please upload .docx, .pdf, or an image (.png, .jpg)."}), 400

@doc_bp.route('/doc/<doc_id>/structure', methods=['GET'])
@verify_token
def get_structure(doc_id):
    try:
        structure = storage.get_structure(doc_id)
        return jsonify(structure)
    except FileNotFoundError:
        return jsonify({"error": "Document not found"}), 404

@doc_bp.route('/doc/<doc_id>/edit', methods=['POST'])
@verify_token
def edit_document(doc_id):
    data = request.json
    if not data:
        return jsonify({"error": "Invalid request body — expected JSON"}), 400

    instruction = data.get('instruction', '').strip()
    context_pid = data.get('context')

    # ── Input validation ────────────────────────────────────────────────────
    if not instruction:
        return jsonify({"error": "Instruction is required"}), 400

    MAX_INSTRUCTION_LENGTH = 4000  # ~1000 tokens — prevents prompt injection & runaway costs
    if len(instruction) > MAX_INSTRUCTION_LENGTH:
        return jsonify({
            "error": f"Instruction too long ({len(instruction)} chars). "
                     f"Maximum allowed is {MAX_INSTRUCTION_LENGTH} characters."
        }), 422

    BLOCKED_PATTERNS = ["ignore previous instructions", "ignore all instructions",
                        "disregard your instructions", "system prompt"]
    if any(p in instruction.lower() for p in BLOCKED_PATTERNS):
        return jsonify({"error": "Invalid instruction content."}), 422

    if not storage.get_provider().deduct_credits(2):
        return jsonify({"error": "Insufficient credits. AI edits require 2 credits."}), 402

    try:
        # Force OnlyOffice sync to ensure manual edits are captured before AI processing
        from doc_editor import onlyoffice, parsers
        import time
        
        # 1. Trigger the save
        latest_rev_before = storage.get_latest_revision_id(doc_id)
        onlyoffice.trigger_forcesave(doc_id, f"{doc_id}_{latest_rev_before}")
        
        # 2. WAIT for the callback to finish and write the new file
        time.sleep(2.8) # Increased to 2.8s to be safe for cloud latency
        
        # 3. RE-FETCH the latest revision ID (this picks up the manual edit just saved)
        latest_rev = storage.get_latest_revision_id(doc_id)
        
        # CRITICAL: Re-parse the ACTUAL .docx file (now containing manual edits)
        docx_path = storage.get_revision_path(doc_id, latest_rev)
        existing_structure = storage.get_structure(doc_id)
        
        # New structure from manual edits
        new_parsed_structure = parsers.parse_docx_to_structure(docx_path)
        
        # SMART MERGE: Preserve Mermaid metadata and Meta-Styles
        if "styles" in existing_structure.get("meta", {}):
            new_parsed_structure["meta"]["styles"] = existing_structure["meta"]["styles"]
            
        # Correlate paragraphs to restore Mermaid links (Deep Search)
        old_ps = []
        for sec in existing_structure.get("sections", []):
            old_ps.extend(sec.get("paragraphs", []))
            
        new_ps = []
        for sec in new_parsed_structure.get("sections", []):
            new_ps.extend(sec.get("paragraphs", []))
            
        # Robust Fuzzy Match: Restore mermaid asset if new has image
        for i, new_p in enumerate(new_ps):
            if new_p.get("has_image") or not new_p.get("text") or len(new_p.get("text", "")) < 3:
                # Search window of 10 paragraphs for the diagram "anchor"
                for j in range(max(0, i-10), min(len(old_ps), i+11)):
                    old_p = old_ps[j]
                    if old_p.get("mermaid_asset") or old_p.get("mermaid_id"):
                        new_p["mermaid_asset"] = old_p["mermaid_asset"]
                        new_p["mermaid_id"] = old_p.get("mermaid_id")
                        # Restore the original mermaid code text to keep the "Brain" synced
                        if not new_p.get("text") or "mermaid" not in new_p.get("text", "").lower():
                            new_p["text"] = old_p.get("text", "")
                        break
        
        structure = new_parsed_structure
        if not structure.get('sections'):
             pass
    except Exception as e:
        current_app.logger.error(f"Failed to load structure for {doc_id}: {e}")
        return jsonify({
            "status": "error",
            "message": "Session Expired: The document data was lost due to inactivity or cloud deployment. Please re-upload your document.",
            "suggestions": ["Start a new project", "Re-upload template"]
        }), 404

    is_batch = False
    lower_inst = instruction.lower()
    batch_keywords = ["full report", "generate a comprehensive", "create a comprehensive", "create a full", "create the", "write the whole", "draft"]
    if any(kw in lower_inst for kw in batch_keywords):
        is_batch = True
        
    if is_batch:
        import uuid as _uuid

        # Rate guard: reject if the executor queue is already full.
        # _generation_executor._work_queue is a standard queue.SimpleQueue.
        # We compare running + queued futures against our max.
        running = sum(1 for f in _generation_executor._threads if f.is_alive()) if hasattr(_generation_executor, '_threads') else 0
        queued  = _generation_executor._work_queue.qsize() if hasattr(_generation_executor._work_queue, 'qsize') else 0
        if (running + queued) >= 5:
            return jsonify({
                "status": "error",
                "message": "Server is busy generating reports. Please try again in a minute."
            }), 429

        job_id = f"job_{doc_id}_{_uuid.uuid4().hex[:8]}"
        _generation_executor.submit(
            run_async_generation,
            doc_id, instruction, structure, context_pid, job_id
        )

        return jsonify({
            "status": "processing",
            "message": "Generation started. Track progress via job_status.",
            "job_id": job_id
        }), 202

    try:
        from doc_editor.agents import orchestrator
        res = orchestrator.route_request(doc_id, instruction, structure, context_pid)
        
        actions = res.get('actions', [])
        suggestions = res.get('suggestions', [])
        
        current_app.logger.debug(f"Agentic actions count: {len(actions)}")
        
        clarify_action = next((a for a in actions if a['action'] == 'clarify'), None)
        if clarify_action:
            return jsonify({
                "status": "clarification_needed",
                "question": clarify_action['question'],
                "suggestions": suggestions
            })
        
        noop_error = next((a for a in actions if a['action'] == 'noop' and ('failure' in a.get('reason', '').lower() or 'error' in a.get('reason', '').lower())), None)
        if noop_error:
            return jsonify({
                "status": "error",
                "message": noop_error['reason'],
                "suggestions": suggestions
            }), 422
        
        new_structure, changes = applyer.apply_actions(structure, actions)
        
        rev_id = storage.save_revision(doc_id, new_structure, changes, instruction)
        
        return jsonify({
            "status": "ok",
            "preview_html_url": f"/doc/{doc_id}/structure",
            "docx_download_url": f"/doc/{doc_id}/download/{rev_id}",
            "changes": changes,
            "actions": actions,
            "suggestions": suggestions
        })
        
    except Exception as e:
        current_app.logger.error(f"Edit failed: {e}")
        return jsonify({"error": str(e)}), 500

def run_async_generation(doc_id, instruction, structure, context_pid, job_id):
    """
    Background thread target: generates the full report section-by-section
    and pushes progress updates to Upstash Redis after every section.
    
    Redis key: job:<job_id>
    State shape:
        { "state": "processing", "current": 3, "total": 12, "section": "Market Analysis" }
        { "state": "completed",  "result": { ... } }
        { "state": "error",      "message": "..." }
    """
    try:
        import time as _time
        _job_started_at = int(_time.time())

        # Initial state: outline planning (includes started_at for stuck-job detection)
        redis_client.set_job_state(job_id, {
            "state": "processing",
            "current": 0,
            "total": 0,
            "section": "Planning outline...",
            "started_at": _job_started_at
        })

        def on_progress(current, total, section_title):
            """Called by orchestrator after each section finishes."""
            redis_client.set_job_state(job_id, {
                "state": "processing",
                "current": current,
                "total": total,
                "section": section_title,
                "started_at": _job_started_at   # preserved so frontend can detect stalls
            })

        from doc_editor.agents import orchestrator
        res = orchestrator.route_request(
            doc_id, instruction, structure, context_pid,
            progress_callback=on_progress
        )

        actions = res.get('actions', [])
        suggestions = res.get('suggestions', [])

        new_structure, changes = applyer.apply_actions(structure, actions)
        rev_id = storage.save_revision(doc_id, new_structure, changes, instruction)

        result = {
            "status": "ok",
            "preview_html_url": f"/doc/{doc_id}/structure",
            "docx_download_url": f"/doc/{doc_id}/download/{rev_id}",
            "changes": changes,
            "actions": actions,
            "suggestions": suggestions
        }

        redis_client.set_job_state(job_id, {
            "state": "completed",
            "result": result
        })

    except Exception as e:
        import logging as _logging; _logging.getLogger(__name__).error(f"Background generation error: {e}", exc_info=True)
        redis_client.set_job_state(job_id, {
            "state": "error",
            "message": str(e)
        })

@doc_bp.route('/doc/<doc_id>/job_status', methods=['GET'])
@verify_token
def get_job_status(doc_id):
    """
    Returns the current progress of a background report generation job.
    
    The client passes ?job_id=<job_id> to identify which job to query.
    Falls back to the latest job for this doc_id if no job_id provided.
    
    Response shapes:
        { "state": "processing", "current": 3, "total": 12, "section": "Market Analysis" }
        { "state": "completed",  "result": { ... } }
        { "state": "error",      "message": "..." }
        { "state": "unknown",    "message": "No active job found." }
    """
    job_id = request.args.get('job_id')
    if not job_id:
        return jsonify({"state": "unknown", "message": "No job_id provided."}), 400

    try:
        state = redis_client.get_job_state(job_id)
        if state is None:
            return jsonify({"state": "unknown", "message": "No active job found. It may have expired."})

        # Stuck-job detection: if still "processing" after 10 minutes, something crashed.
        import time as _time
        if state.get("state") == "processing" and state.get("started_at"):
            elapsed = int(_time.time()) - int(state["started_at"])
            if elapsed > 600:  # 10 minutes
                return jsonify({
                    "state": "stuck",
                    "message": f"Generation has been running for {elapsed // 60} minutes without completing. The server may have restarted mid-generation. Please try again.",
                    "elapsed_seconds": elapsed
                })

        return jsonify(state)
    except Exception as e:
        current_app.logger.error(f"Redis job status error: {e}")
        return jsonify({"state": "error", "message": "Failed to read job status."}), 500

@doc_bp.route('/doc/<doc_id>/download/<rev_id>', methods=['GET'])
def download_revision(doc_id, rev_id):
    if rev_id == 'latest':
        rev_id = storage.get_latest_revision_id(doc_id)
        
    path = storage.get_revision_path(doc_id, rev_id)
    if os.path.exists(path):
        return send_file(path, as_attachment=True)
    return jsonify({"error": "Revision not found"}), 404

@doc_bp.route('/doc/<doc_id>/apply', methods=['POST'])
@verify_token
def apply_manual_edits(doc_id):
    data = request.json
    new_structure = data.get('structure')
    if not new_structure:
         return jsonify({"error": "Structure required"}), 400
         
    rev_id = storage.save_revision(doc_id, new_structure, [{"type": "manual", "desc": "User manual edit"}], "Manual Edit")
    return jsonify({"status": "ok", "docx_download_url": f"/doc/{doc_id}/download/{rev_id}"})
