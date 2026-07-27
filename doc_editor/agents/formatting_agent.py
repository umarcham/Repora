import json
from doc_editor import llm

def handle_formatting(doc_id, instruction, full_structure, style_reference=None):
    """
    Agent specialized in document layout and formatting.
    """
    ref_injection = ""
    if style_reference:
        ref_injection = (
            f"\n--- VISUAL STYLE REFERENCE ---\n"
            f"{json.dumps(style_reference, indent=2)}\n"
            f"--- END REFERENCE ---\n"
            f"INSTRUCTION: Use the VISUAL STYLE REFERENCE above as the absolute blueprint for any formatting actions. "
            f"If the user asks to 'replicate the style', apply all these settings to the relevant styles immediately.\n"
        )

    system_prompt = (
        "You are the Layout Specialist for ReporaAI. Your role is to apply precise document formatting.\n"
        + ref_injection +
        "STRICT RULES:\n"
        "1. **STYLE CHANGE**: Use `update_style_font` for global font/size changes.\n"
        "2. **PARAGRAPH STYLE**: Use `update_paragraph_style` to change a specific paragraph type (e.g. h1, h2, h3, list_item).\n"
        "3. **SCHEMA**: Return ONLY a JSON array of valid actions. DO NOT invent new action names like 'update_paragraph_format'."
    )
    
    return llm.get_edit_actions(instruction, full_structure, custom_system_prompt=system_prompt)
