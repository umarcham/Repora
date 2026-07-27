import json
from doc_editor import llm

def handle_section(doc_id, instruction, full_structure, context_pid=None, reference_text=None):
    """
    Agent specialized in high-quality content generation with style cloning support.
    """
    ref_injection = ""
    if reference_text:
        ref_injection = (
            f"\n--- STYLE REFERENCE DOCUMENT ---\n"
            f"{reference_text[:8000]}\n" # Cap context for safety
            f"--- END REFERENCE ---\n"
            f"INSTRUCTION: Mimic the tone, academic level, and technical depth of the REFERENCE above. "
            f"Apply this style to the current generation task.\n"
        )

    # Dynamic Tone/Length Adjustment
    tone_instruction = "Be clear, concise, and professional."
    is_long = "long" in instruction.lower() or "8-12" in instruction.lower() or "detailed" in instruction.lower() or "50" in instruction.lower()
    
    if is_long:
        tone_instruction = (
            "Be EXTREMELY EXTENSIVE, DETAILED, and EXPANSIVE. The user requested a 50-PAGE REPORT.\n"
            "- Write at least 3-4 distinct paragraphs per section (minimum 500+ words).\n"
            "- Elaborate on every point with examples, data, case studies, and analysis.\n"
            "- Avoid brevity. Never summarize.\n"
            "- Use multiple subsections for each main section."
        )

    system_prompt = (
        "You are the Content Specialist for ReporaAI. Your role is to write professional report content.\n"
        + ref_injection +
        "BUSINESS REPORT GUIDELINES:\n"
        "- Focus strictly on facts and data-driven insights.\n"
        f"- {tone_instruction}\n"
        "- Ensure the purpose is clear and the tone is formal but accessible.\n\n"
        "STRICT RULES:\n"
        "1. **CSE DEPARTMENT FORMATTING**: You MUST enforce these exact styles:\n"
        "   - CHAPTER HEADINGS (Heading 1): 16pt, Bold, Times New Roman.\n"
        "   - SUB-HEADINGS (Heading 2): 14pt, Bold, Times New Roman.\n"
        "   - CONTENT (Normal): 12pt, Times New Roman.\n"
        "   - Always return an `update_style_font` action for each of these at the START of your actions array if they haven't been set yet.\n"
        "2. **TECHNICAL DEPTH**: Mention specific version numbers, libraries, and explain 'Mechanism of Action'.\n"
        "3. **ANTI-PLACEHOLDER**: Invent realistic names/titles if not provided.\n"
        "4. **ACADEMIC TONAL VARIETY**: Use active voice and introductory clauses.\n"
        "5. **SCHEMA**: Return a JSON object with `actions` and `suggestions` keys.\n"
        "   - Each action MUST have an `action` key (e.g. `{\"action\": \"replace_paragraph\", ...}`).\n"
        "   - Use `update_style_font` (with `style_name`, `size_pt`, `bold`) to set the department styles.\n"
        "   - Use `replace_paragraph` (with `new_text` and `paragraph_id`) to update existing text.\n"
        "   - Use `replace_text_globally` (with `old_text`, `new_text`) for placeholders like `[DATE]`, `[TITLE]`.\n"
        "   - Use `insert_paragraph` (with `section_id`, `new_text`, `style_type`) for new content.\n"
        "     * IMPORTANT: Use `style_type`: 'title', 'h1', 'h2', 'text', 'list_item', or 'numbered_item' to structure the report properly.\n"
        "     * **BULLETED LISTS**: Use `style_type: 'list_item'`. Content should be the item text ONLY (no leading bullets).\n"
        "     * **NUMBERED LISTS / REFERENCES**: Use `style_type: 'numbered_item'`. Content should be the item text ONLY (no leading numbers).\n"
        "     * DO NOT create walls of text. Use headers frequently.\n"
        "   - DO NOT use 'update_text' or 'content' keys; these are FORBIDDEN.\n"
        "6. **REPORT TITLE**: The first paragraph of the document MUST use `style_type: 'title'`. This ensures it appears with the large, professional branding font. NEVER change a title's style to 'text' or 'h1'.\n"
        "7. **VISUAL ANCHORS**: PROFESSIONAL REPORTS REQUIRE VISUALS.\n"
        "   - Use Standard Markdown Tables (e.g. `| Col A | Col B |`) to compare data/metrics. Include 1 per section if relevant.\n"
        "   - Use Mermaid Diagrams for workflows/architecture. Write ` ```mermaid graph TD\\n A[\"Start\"] --> B[\"Process (Step 1)\"]; ``` ` directly in the text.\n"
        "   - **DIAGRAM ORIENTATION**: Use `graph LR` (Horizontal) for sequence-based processes, workflows, and timelines. Use `graph TD` (Vertical) for organizational structures, hierarchies, and system architectures.\n"
        "   - **CRITICAL**: ALWAYS wrap labels in double quotes inside brackets: `ID[\"Label\"]`. NO semi-colons.\n"
        "   - Keep diagrams concise (max 8-10 nodes) to ensure readability.\n"
        "8. **IEEE REFERENCE FORMAT**: YOU MUST USE IEEE FORMAT.\n"
        "   - **CITATIONS**: Use numerical brackets like `[1]`, `[2]` in the body text.\n"
        "   - **REFERENCES SECTION**: At the end of the report, use `numbered_item` for each source.\n"
        "   - **FORMAT**: Author, \"Title\", Journal/Conference, Year.\n"
        "   - Ensure all sources mentioned in text appear in the References list."
    )
    
    return llm.get_edit_actions(instruction, full_structure, context_pid, custom_system_prompt=system_prompt)

def plan_outline(instruction, reference_text=None, report_type=None, report_length=None):
    """
    Generates a list of section titles for a full report.
    """
    is_long = False
    if report_length and ("long" in report_length.lower() or "8-12" in report_length.lower()):
        is_long = True
    elif "long" in instruction.lower() or "8-12" in instruction.lower() or "50" in instruction.lower():
        is_long = True

    if report_type == "Business Report":
        # Enforce standard business report components as per user requirement
        base_outline = [
            "Executive Summary",
            "Introduction",
            "Methodology",
            "Findings & Results",
            "Business Analysis",
            "Conclusion",
            "Strategic Recommendations",
            "References",
            "Appendices"
        ]
        
        if is_long:
            # SUPER EXTENDED OUTLINE to support 50 pages
            base_outline = [
                "Executive Summary",
                "Introduction: Core Objectives and Scope",
                "Market Landscape: Global Analysis",
                "Competitor Analysis: Key Players and Strategies",
                "Consumer Behavior: Trends and Shifts",
                "Technological Infrastructure Assessment",
                "Operational Impact: Processes and Efficiency",
                "Supply Chain Optimization Strategies",
                "Regulatory Compliance and Legal Framework",
                "Risk Management: Identification and Mitigation",
                "Financial Analysis: Revenue Streams",
                "Financial Projections: 5-Year Outlook",
                "ROI Analysis and Capital Expenditure",
                "Human Capital: Talent and Acquisition",
                "Digital Transformation Roadmap",
                "Sustainability and ESG Initiatives",
                "Strategic Recommendations: Immediate Actions",
                "Long-term Strategic Vision",
                "Conclusion",
                "References",
                "Appendix A: Detailed Data Tables",
                "Appendix B: Survey Methodologies"
            ]
            
        return base_outline

    ref_context = f"\nReference Text: {reference_text[:2000]}" if reference_text else ""
    
    length_instruction = ""
    if is_long:
        length_instruction = "Generate a MASSIVE, EXTREMELY DETAILED outline with 25-30 distinct chapters/sections. The user wants a 50-PAGE report. Break down every topic into granular sub-chapters."

    prompt = (
        f"Generate a logical table of contents (list of section titles) for a report on '{instruction}'. "
        f"The report type is {report_type or 'General'}. "
        f"{length_instruction} "
        f"Follow the structure of the provided reference if available. {ref_context}\n"
        f"Return ONLY a JSON array of strings (the titles)."
    )
    
    # Better: Use llm.get_edit_actions but with a dummy schema or just parse the result if it fails validation.
    import requests
    headers = {"Content-Type": "application/json"}
    data = {
        "contents": [{
            "parts": [{"text": "Return ONLY a JSON list of section titles (strings) for this task: " + prompt}]
        }]
    }
    resp = requests.post(llm.API_URL, headers=headers, json=data)
    try:
        text = resp.json()['candidates'][0]['content']['parts'][0]['text']
        start = text.find('[')
        end = text.rfind(']')
        raw_list = json.loads(text[start:end+1])
        # Force strings
        return [str(item) for item in raw_list if isinstance(item, (str, dict))]
    except Exception as e:
        print(f"DEBUG: Outline planning failed: {e}")
        return ["Introduction", "Objectives", "Methodology", "Results", "Conclusion"]

def analyze_image_reference(image_data, mime_type):
    """
    Uses Vision LLM to extract report structure and styles from an image.
    """
    prompt = (
        "Analyze this image of a report template or instruction sheet. "
        "1. Extract the 'Table of Contents' or 'Points to be covered' as a structured list.\n"
        "2. Identify any specific formatting requirements (font sizes, bolding, placement).\n"
        "3. Determine the required sections and their expected content.\n\n"
        "Return a JSON object with:\n"
        "- 'text': A markdown representation of the extracted structure.\n"
        "- 'styles': A dictionary of formatting cues (e.g. {'Heading 1': {'size_pt': 16, 'bold': true}}).\n"
        "Return ONLY the JSON."
    )
    
    res_text = llm.get_vision_analysis(prompt, image_data, mime_type)
    if not res_text:
        return {"text": "Vision analysis failed.", "styles": {}}
        
    try:
        # Simple extraction if it returns markdown-wrapped JSON
        import json
        start = res_text.find('{')
        end = res_text.rfind('}')
        return json.loads(res_text[start:end+1])
    except:
        return {"text": res_text, "styles": {}}
