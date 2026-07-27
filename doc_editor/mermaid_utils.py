import os
import subprocess
import hashlib
import re

def sanitize_mermaid_code(code):
    """
    Strips markdown fences and applies aggressive cleanup for compatibility.
    """
    code = code.replace('```mermaid', '').replace('```', '').strip()
    lines = [l.strip().rstrip(';') for l in code.split('\n')]
    clean_lines = []
    
    for line in lines:
        if not line: continue
        if any(x in line for x in ['[DIAGRAM GENERATION', '//', '%%']): continue
            
        processed_line = line
        # IDs with Brackets: A["Label"], B(Label), C{Label}
        for start_b, end_b in [('\\[', '\\]'), ('\\(', '\\)'), ('\\{', '\\}')]:
            pattern = rf'(\w+){start_b}(.*?){end_b}'
            def scrub_label(m):
                nid, lbl = m.group(1), m.group(2)
                # Keep Alphanumeric, Space, Dash, and Dots
                safe_lbl = re.sub(r'[^a-zA-Z0-9 \-\.]', '', lbl).strip()
                return f'{nid}["{safe_lbl}"]'
            processed_line = re.sub(pattern, scrub_label, processed_line)
        
        edge_pattern = r'(--+|==+)>?\|(.*?)\|'
        def scrub_edge(m):
            arrow, lbl = m.group(1), m.group(2)
            safe_lbl = re.sub(r'[^a-zA-Z0-9 \-]', '', lbl).strip()
            return f'{arrow}|"{safe_lbl}"|'
            
        processed_line = re.sub(edge_pattern, scrub_edge, processed_line)
        clean_lines.append(processed_line)
    
    if not clean_lines: 
        return "graph TD\nStart[\"Start\"]"
    
    if not any(k in clean_lines[0].lower() for k in ['graph', 'flowchart', 'mindmap', 'pie', 'sequencediagram', 'gantt', 'classdiagram', 'statediagram', 'erdiagram']):
        clean_lines.insert(0, "graph TD")
        
    return '\n'.join(clean_lines)

def get_mermaid_hash(code):
    """Generates a stable hash for the mermaid code."""
    return hashlib.md5(code.encode('utf-8')).hexdigest()

def validate_and_render(doc_id, code, base_dir):
    """
    NEVER-FAIL FLOW:
    1. Sanitize (Step 1)
    2. Save source .mmd (Step 4)
    3. Try Local Render via mmdc (Step 3)
    4. Fallback to Cloud Render via mermaid.ink if needed (Step 3 Fallback)
    5. Save binary snapshot (Step 4)
    Returns (mermaid_id, image_rel_path, error)
    """
    import requests
    import base64
    import json
    
    clean_code = sanitize_mermaid_code(code)
    m_id = get_mermaid_hash(clean_code)
    
    mermaid_dir = os.path.join(base_dir, doc_id, 'mermaid')
    os.makedirs(mermaid_dir, exist_ok=True)
    
    mmd_path = os.path.join(mermaid_dir, f"{m_id}.mmd")
    png_path = os.path.join(mermaid_dir, f"{m_id}.png")
    
    # Save source (Step 1 & 4)
    with open(mmd_path, 'w') as f:
        f.write(clean_code)
        
    # Check if already rendered
    if os.path.exists(png_path):
        return m_id, f"mermaid/{m_id}.png", None
        
    # Step 3: Local Render First (mmdc)
    try:
        cmd = [
            "npx", "-y", "@mermaid-js/mermaid-cli",
            "-i", mmd_path,
            "-o", png_path,
            "-t", "default",
            "-b", "transparent"
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode == 0 and os.path.exists(png_path):
            return m_id, f"mermaid/{m_id}.png", None
        print(f"DEBUG: Local Mermaid failed, falling back to cloud. Error: {result.stderr}")
    except Exception as e:
        print(f"DEBUG: Local Mermaid error: {e}")

    # Step 3 Fallback: Cloud Render (mermaid.ink)
    try:
        payload = {"code": clean_code, "mermaid": {"theme": "default"}}
        base64_string = base64.b64encode(json.dumps(payload).encode('utf-8')).decode('ascii')
        url = "https://mermaid.ink/img/" + base64_string
        
        resp = requests.get(url, timeout=10)
        if resp.status_code == 200:
            with open(png_path, 'wb') as f:
                f.write(resp.content)
            return m_id, f"mermaid/{m_id}.png", None
            
        return m_id, None, f"Cloud Render Failed (Status {resp.status_code})"
    except Exception as e:
        return m_id, None, f"Cloud Render Exception: {str(e)}"
