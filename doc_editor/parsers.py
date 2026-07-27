import docx
from docx.shared import Pt, Inches
import os
import io

def parse_docx_to_structure(path):
    from docx.oxml.table import CT_Tbl
    from docx.oxml.text.paragraph import CT_P
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    doc = docx.Document(path)
    structure = {
        "sections": [],
        "meta": {
            "paragraph_count": 0,
            "table_count": len(doc.tables),
            "created_at": None
        }
    }
    
    current_section = {
        "id": "s1",
        "title": "Document Start",
        "paragraphs": [] # Unified list in order
    }
    
    def table_to_md(table):
        md = ""
        for i, row in enumerate(table.rows):
            # Clean text to prevent Markdown breakage
            cells = [cell.text.replace('\n', '<br>').replace('|', '\\|') for cell in row.cells]
            md += "| " + " | ".join(cells) + " |\n"
            if i == 0:
                md += "| " + " | ".join(["---"] * len(cells)) + " |\n"
        return md.strip()

    p_counter = 1
    s_counter = 1
    
    # Iterate through ALL elements in the document body in their actual order
    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            p = Paragraph(child, doc)
            txt = p.text.strip()
            style_name = p.style.name.lower()
            p_type = "text"
            if "heading" in style_name:
                p_type = "heading"
                if "1" in style_name: p_type = "h1"
                elif "2" in style_name: p_type = "h2"
                elif "3" in style_name: p_type = "h3"
                else: p_type = "h1"        
            elif "list" in style_name or "bullet" in style_name:
                p_type = "list_item"
            elif "title" in style_name or "heading 0" in style_name:
                p_type = "title"
                
            pid = f"s{s_counter}_p{p_counter}"
            
            # Detect if this paragraph contains an image (InlineShape/Drawing)
            has_image = False
            if child.xpath('.//w:drawing') or child.xpath('.//w:pict'):
                has_image = True

            current_section["paragraphs"].append({
                "id": pid,
                "text": p.text,
                "type": p_type,
                "has_image": has_image
            })
            p_counter += 1
        elif isinstance(child, CT_Tbl):
            table = Table(child, doc)
            md_table = table_to_md(table)
            tid = f"s{s_counter}_p{p_counter}"
            current_section["paragraphs"].append({
                "id": tid,
                "text": md_table,
                "type": "text"
            })
            p_counter += 1

    structure["sections"].append(current_section)
    structure["meta"]["paragraph_count"] = p_counter - 1
    return structure

def apply_markdown_to_paragraph(p, text):
    clean_text = text.strip()
    if clean_text.startswith("# "):
        try: p.style = 'Heading 1'
        except: pass
        clean_text = clean_text[2:]
    elif clean_text.startswith("## "):
        try: p.style = 'Heading 2'
        except: pass
        clean_text = clean_text[3:]
    elif clean_text.startswith("### "):
        try: p.style = 'Heading 3'
        except: pass
        clean_text = clean_text[4:]
    elif clean_text.startswith("* ") or clean_text.startswith("- "):
        try: p.style = 'List Bullet'
        except:
            try: p.style = 'List Paragraph'
            except: pass
        clean_text = clean_text[2:]
    elif clean_text.startswith("1. "):
        try: p.style = 'List Number'
        except:
            try: p.style = 'List Paragraph'
            except: pass
        clean_text = clean_text[3:]
        
    p.clear()
    
    import re
    parts = re.split(r'(\*\*.*?\*\*|`.*?`)', clean_text)
    
    for part in parts:
        if part.startswith('**') and part.endswith('**'):
            run = p.add_run(part[2:-2])
            run.bold = True
        elif part.startswith('`') and part.endswith('`'):
            run = p.add_run(part[1:-1])
            run.font.name = 'Courier New'
            run.font.size = Pt(9)
        else:
            p.add_run(part)

def extract_blocks(text):
    lines = text.strip().split('\n')
    blocks = []
    current_lines = []
    current_type = 'text' 
    
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        
        if stripped.lower().startswith("```"):
             if current_lines:
                  blocks.append({'type': current_type, 'content': '\n'.join(current_lines)})
                  current_lines = []
             
             is_mermaid = stripped.lower().startswith("```mermaid")
             
             code_lines = []
             i += 1 
             while i < len(lines):
                 if lines[i].strip().startswith("```"):
                     break
                 code_lines.append(lines[i])
                 i += 1
             
             if is_mermaid:
                 blocks.append({'type': 'mermaid', 'content': '\n'.join(code_lines)})
             else:
                 blocks.append({'type': 'code', 'content': '\n'.join(code_lines)})
                 
             current_type = 'text' 
             i += 1
             continue
             
        is_table_row = stripped.startswith('|')
        
        if is_table_row:
            if current_type == 'text':
                if current_lines:
                     blocks.append({'type': 'text', 'content': '\n'.join(current_lines)})
                current_lines = [line]
                current_type = 'table'
            else:
                current_lines.append(line)
        else:
            if current_type == 'table':
                if current_lines:
                     blocks.append({'type': 'table', 'content': '\n'.join(current_lines)})
                current_lines = [line]
                current_type = 'text'
            else:
                current_lines.append(line)
        i += 1
                
    if current_lines:
        blocks.append({'type': current_type, 'content': '\n'.join(current_lines)})

    refined_blocks = []
    for b in blocks:
        content_lower = b['content'].lower()
        if b['type'] == 'text':
            keywords = ['graph ', 'flowchart ', 'mindmap', 'sequenceDiagram', 'gantt', 'classDiagram', 'stateDiagram', 'erDiagram', 'pie']
            if any(k in content_lower for k in keywords) and ('-->' in content_lower or '--|' in content_lower):
                b['type'] = 'mermaid'
        
        if refined_blocks and refined_blocks[-1]['type'] == 'mermaid' and b['type'] == 'mermaid':
            refined_blocks[-1]['content'] += "\n" + b['content']
        else:
            refined_blocks.append(b)
        
    return refined_blocks

def create_table_from_markdown(doc, text, insert_after_element=None):
    lines = text.strip().split('\n')
    raw_rows = [l for l in lines if l.strip()]
    if not raw_rows: return None

    rows = []
    for r in raw_rows:
        stripped = r.strip()
        if set(stripped) <= {'|', '-', ' ', ':'} and '-' in stripped:
            continue
        rows.append(r)
    
    if not rows: return None
    
    header_parts = [c.strip() for c in rows[0].strip().split('|') if c.strip()]
    col_count = len(header_parts)
    
    table = doc.add_table(rows=len(rows), cols=col_count)
    try:
        table.style = 'Table Grid'
    except KeyError:
        pass
    
    for r_idx, line in enumerate(rows):
        cells = [c.strip() for c in line.strip().split('|') if c.strip()]
        row_cells = table.rows[r_idx].cells
        for c_idx, cell_text in enumerate(cells):
            if c_idx < len(row_cells):
                apply_markdown_to_paragraph(row_cells[c_idx].paragraphs[0], cell_text)
                 
    if insert_after_element:
        parent = insert_after_element.getparent()
        t_element = table._element
        
        try:
            p_idx = parent.index(insert_after_element)
            parent.insert(p_idx + 1, t_element)
        except Exception as e:
            print(f"Table move failed: {e}")
            
    return table

def patch_docx_from_structure(input_path, structure, output_path, doc_id=None):
    doc = docx.Document(input_path)
    
    if "meta" in structure and "styles" in structure["meta"]:
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        style_defs = structure["meta"]["styles"]
        for s_name, props in style_defs.items():
            style = None
            if s_name in doc.styles:
                style = doc.styles[s_name]
            else:
                 for s in doc.styles:
                     if s.name.lower() == s_name.lower():
                         style = s
                         break
            if not style: continue

            try:
                if props.get("font_name"): style.font.name = props["font_name"]
                if props.get("size_pt"): style.font.size = Pt(props["size_pt"])
                if props.get("bold") is not None: style.font.bold = props["bold"]
                if props.get("italic") is not None: style.font.italic = props["italic"]
                if props.get("justification"):
                    if props["justification"] == "center": style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    elif props["justification"] == "right": style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    elif props["justification"] == "justified": style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                    elif props["justification"] == "left": style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
            except: pass

    # Safely clear the document body elements to avoid lxml insertion errors later
    for paragraph in doc.paragraphs:
        try:
            p_element = paragraph._element
            p_element.getparent().remove(p_element)
        except: pass
        
    for table in doc.tables:
        try:
            t_element = table._element
            t_element.getparent().remove(t_element)
        except: pass

    if not structure.get("sections"):
        doc.save(output_path)
        return

    sec = structure["sections"][0]
    
    for p_struct in sec["paragraphs"]:
        text = p_struct["text"]
        style_type = p_struct.get("type", "text")
        
        blocks = extract_blocks(text)
        
        if len(blocks) == 1 and blocks[0]['type'] == 'text':
             new_p = doc.add_paragraph() 
             apply_markdown_to_paragraph(new_p, text)
             try:
                 if style_type == 'h1': new_p.style = 'Heading 1'
                 elif style_type == 'h2': new_p.style = 'Heading 2'
                 elif style_type == 'h3': new_p.style = 'Heading 3'
                 elif style_type == 'title': new_p.style = 'Title'
                 elif style_type == 'list_item': new_p.style = 'List Bullet'
                 elif style_type == 'numbered_item': new_p.style = 'List Number'
             except: pass
             continue

        for block in blocks:
            if block['type'] == 'table':
                create_table_from_markdown(doc, block['content'])
            elif block['type'] == 'code':
                from docx.oxml.ns import qn
                from docx.oxml import OxmlElement
                code_p = doc.add_paragraph()
                p_obj = code_p._p
                p_pr = p_obj.get_or_add_pPr()
                shd = OxmlElement('w:shd')
                shd.set(qn('w:val'), 'clear')
                shd.set(qn('w:color'), 'auto')
                shd.set(qn('w:fill'), 'F2F2F2')
                p_pr.append(shd)
                run = code_p.add_run(block['content'])
                run.font.name = 'Courier New'
                run.font.size = Pt(9)
            elif block['type'] == 'mermaid':
                img_bytes = None
                from doc_editor import mermaid_utils
                m_id, rel_path, err = mermaid_utils.validate_and_render(doc_id, block['content'], os.path.join(os.getcwd(), 'data'))
                
                if not err and rel_path:
                    asset_path = os.path.join(os.getcwd(), 'data', doc_id, rel_path)
                    if os.path.exists(asset_path):
                        with open(asset_path, 'rb') as f:
                            img_bytes = f.read()
                
                if img_bytes:
                    from docx.enum.text import WD_ALIGN_PARAGRAPH
                    img_p = doc.add_paragraph()
                    img_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    run = img_p.add_run()
                    img_stream = io.BytesIO(img_bytes)
                    run.add_picture(img_stream, width=Inches(6.25))
                else:
                    try:
                        import re
                        nodes = re.findall(r'\["(.*?)"\]', block['content'])
                        if not nodes: nodes = re.findall(r'\[(.*?)\]', block['content'])
                        if nodes and len(nodes) > 1:
                            table_md = "| Seq | Workflow Step |\n| :--- | :--- |\n"
                            for idx, node in enumerate(nodes): table_md += f"| {idx+1} | {node} |\n"
                            create_table_from_markdown(doc, table_md)
                        else:
                            err_p = doc.add_paragraph(f"[Workflow: {block['content'][:150]}...]")
                    except: pass
            else:
                new_p = doc.add_paragraph()
                apply_markdown_to_paragraph(new_p, block['content'])

    doc.save(output_path)
