import json
from doc_editor import llm

def handle_visuals(doc_id, instruction, full_structure):
    """
    Agent specialized in diagrams and visuals.
    """
    system_prompt = (
        "You are the Visual Architect for ReporaAI. Your role is to enhance reports with diagrams.\n"
        "STRICT RULES:\n"
        "1. **MERMAID**: Use `graph TD`. NEVER use trailing semicolons (`;`). ALWAYS wrap labels in double quotes: `ID[\"Label\"]`.\n"
        "2. **SCHEMA**: Return ONLY a JSON array of actions."
    )
    
    return llm.get_edit_actions(instruction, full_structure, custom_system_prompt=system_prompt)
