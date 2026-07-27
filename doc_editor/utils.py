import os
import json

def to_json(data):
    return json.dumps(data, indent=2)

def from_json(json_str):
    return json.loads(json_str)

def get_template_path(template_name):
    # Ensure a templates directory exists under doc_editor
    base_dir = os.path.dirname(os.path.abspath(__file__))
    templates_dir = os.path.join(base_dir, 'templates')
    os.makedirs(templates_dir, exist_ok=True)
    
    path = os.path.join(templates_dir, template_name)
    if not os.path.exists(path):
        # Create a blank docx if it doesn't exist
        from docx import Document
        doc = Document()
        doc.add_heading('New Report', 0)
        doc.save(path)
    return path
