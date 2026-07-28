import json
import logging
from doc_editor import llm
from doc_editor import storage
from doc_editor import applyer

logger = logging.getLogger(__name__)

def route_request(doc_id, instruction, full_structure, context_pid=None, progress_callback=None):
    """
    Analyzes the user instruction and decides which specialized agents to invoke.
    Supports Batch Generation for "Full Reports".
    
    Args:
        progress_callback: Optional callable(current, total, section_title) called
                           after each section is generated. Used by background
                           threads to push progress to Upstash Redis.
    """
    
    # Fetch references
    reference_text = storage.get_reference_text(doc_id)
    style_reference = storage.get_style_reference(doc_id)
    metadata = storage.get_metadata(doc_id)
    
    # Enrich instruction with metadata for context
    if metadata:
        ctx_parts = [
            f"Topic: {metadata.get('topic')}",
            f"Type: {metadata.get('report_type')}",
            f"Industry: {metadata.get('industry')}" if metadata.get('industry') else None,
            f"Tone: {metadata.get('tone')}",
            f"Length: {metadata.get('length')}",
            f"Citation Style: {metadata.get('citation_style')}" if metadata.get('citation_style') else None
        ]
        ctx_str = ", ".join([p for p in ctx_parts if p])
        ctx_prefix = f"[REPORT CONTEXT: {ctx_str}] "
        
        if ctx_prefix.lower() not in instruction.lower():
            instruction = ctx_prefix + instruction
            
    lower_inst = instruction.lower()
    
    # --- BATCH GENERATION TRIGGER ---
    batch_keywords = [
        "full report", 
        "generate all", 
        "complete report", 
        "generate a comprehensive", 
        "create a comprehensive",  # Matches app.js
        "create a full",
        "create the", 
        "write the whole", 
        "draft"
    ]
    if any(kw in lower_inst for kw in batch_keywords):
        return handle_batch_generation(
            doc_id, instruction, full_structure, reference_text,
            progress_callback=progress_callback
        )
    
    # 1. Routing logic
    # If it's a structural/formatting request
    format_keywords = ["font", "size", "heading", "style", "formatting", "compliance", "ieee", "apa", "modern", "formal"]
    if any(kw in lower_inst for kw in format_keywords):
        from doc_editor.agents.formatting_agent import handle_formatting
        return handle_formatting(doc_id, instruction, full_structure, style_reference=style_reference)
        
    if "diagram" in lower_inst or "graph" in lower_inst or "mermaid" in lower_inst or "flowchart" in lower_inst or "chart" in lower_inst:
        from doc_editor.agents.visual_agent import handle_visuals
        return handle_visuals(doc_id, instruction, full_structure)
        
    # Default: Section Agent (Content Generation)
    from doc_editor.agents.section_agent import handle_section
    return handle_section(doc_id, instruction, full_structure, context_pid, reference_text=reference_text)

def handle_batch_generation(doc_id, instruction, full_structure, reference_text, progress_callback=None):
    """
    Sequentially generates a full report section-by-section.
    
    Args:
        progress_callback: Optional callable(current, total, section_title).
                           Called after each section completes so the caller
                           can push progress updates to a persistent store (e.g. Redis).
    """
    from doc_editor.agents.section_agent import plan_outline, handle_section
    
    logger.info(f"Starting batch generation — instruction length: {len(instruction)} chars")
    
    # 1. Plan the outline
    metadata = storage.get_metadata(doc_id)
    report_type = metadata.get('report_type', 'Research Paper') if metadata else 'Research Paper'
    report_length = metadata.get('length', 'Medium') if metadata else 'Medium'
    
    outline = plan_outline(instruction, reference_text, report_type=report_type, report_length=report_length)
    logger.info(f"Planned outline: {len(outline)} sections")
    
    # Safety limit: Increased to allow for 50-page reports
    limit = 50 if "long" in instruction.lower() or "8-12" in instruction.lower() else 20
    
    active_outline = outline[:limit]
    if len(outline) > limit:
        logger.warning(f"Truncating outline from {len(outline)} to {limit} sections for stability")
    
    total_sections = len(active_outline)
    
    # Fire the initial progress callback so the frontend knows the total
    if progress_callback:
        progress_callback(0, total_sections, "Planning outline...")
    
    # 2. Initialize department styles for the batch
    all_actions = [
        {"action": "update_style_font", "style_name": "Heading 1", "size_pt": 16, "bold": True, "font_name": "Times New Roman"},
        {"action": "update_style_font", "style_name": "Heading 2", "size_pt": 14, "bold": True, "font_name": "Times New Roman"},
        {"action": "update_style_font", "style_name": "Normal", "size_pt": 12, "bold": False, "font_name": "Times New Roman"}
    ]
    all_suggestions = []
    current_structure = full_structure
    
    # 3. Iterate through planned sections
    for idx, section_title in enumerate(active_outline):
        logger.info(f"Generating section: {section_title!r}")
        
        # Notify progress BEFORE starting the section so the UI shows "Writing X..."
        if progress_callback:
            progress_callback(idx, total_sections, section_title)
        
        # Call Section Agent for this specific title
        section_instruction = f"Write the '{section_title}' section for the report on {instruction}. Use the reference style."
        res = handle_section(doc_id, section_instruction, current_structure, reference_text=reference_text)
        
        # Unpack
        actions = res.get('actions', [])
        suggestions = res.get('suggestions', [])
        
        all_actions.extend(actions)
        all_suggestions.extend(suggestions)
        
        # Update local structure so next section knows what was written
        try:
            current_structure, _ = applyer.apply_actions(current_structure, actions)
        except Exception as e:
            logger.warning(f"Local structure update failed during batch: {e}")
    
    # Filter for strings only to prevent "unhashable type: dict" error
    safe_suggestions = [s for s in all_suggestions if isinstance(s, str)]
    return {"actions": all_actions, "suggestions": list(set(safe_suggestions))[:5]}
