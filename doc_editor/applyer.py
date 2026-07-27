import copy

def apply_actions(structure, actions):
    """
    Main entry point. Mutates structure and returns (new_structure, changes).
    """
    new_structure = copy.deepcopy(structure)
    changes = []
    
    # Ensure at least one section exists
    if not new_structure.get('sections'):
        new_structure['sections'] = [{"id": "s1", "paragraphs": [], "tables": []}]

    for action in actions:
        act_type = action.get("action")
        
        if act_type == "noop":
            changes.append(f"No change: {action.get('reason', 'None')}")
            continue
            
        if act_type == "clarify":
            changes.append(f"Question: {action.get('question')}")
            continue
            
        if act_type == "replace_text_globally":
            old = action.get("old_text")
            new = action.get("new_text")
            if not old or new is None:
                changes.append(f"Skipped replace_text_globally: missing 'old_text' or 'new_text'")
                continue
                
            count = 0
            for sec in new_structure["sections"]:
                for p in sec["paragraphs"]:
                    if old in p["text"]:
                        p["text"] = p["text"].replace(old, new)
                        count += 1
            changes.append(f"Replaced {count} occurrences of '{old}' with '{new}'")
            
        if act_type == "replace_paragraph":
            pid = action.get("paragraph_id")
            if not pid:
                changes.append("Skipped replace_paragraph: missing 'paragraph_id'")
                continue
                
            new_text = action.get("new_text", "")
            new_style = action.get("style_type")
            found = False
            for sec in new_structure["sections"]:
                for p in sec["paragraphs"]:
                    if p["id"] == pid:
                        # PROTECT LAYOUT ANCHORS:
                        # If existing text is empty (or just whitespace), DO NOT replace it.
                        # This paragraph likely holds floating Header Shapes.
                        # Instead, convert this to an APPEND or INSERT AFTER.
                        if not p["text"].strip():
                            # It is an anchor! Leave it alone.
                            # We will skip setting 'p["text"] = new_text' here.
                            # We need to trigger an Insert logic.
                            # Let's effectively "Insert After" this paragraph.
                            new_pid = f"{pid}_overflow_{len(changes)}"
                            new_p = {"id": new_pid, "text": new_text, "type": new_style or "text"}
                            
                            # Find index
                            idx = sec["paragraphs"].index(p)
                            sec["paragraphs"].insert(idx + 1, new_p)
                            changes.append(f"Protected Anchor {pid}: Inserted new content after it instead of replacing.")
                            found = True
                            break
                        
                        p["text"] = new_text
                        if new_style:
                            p["type"] = new_style
                        found = True
                        changes.append(f"Updated paragraph {pid}")
                        break
            if not found:
                changes.append(f"Failed to find paragraph {pid}")
                
        if act_type == "delete_paragraph":
            pid = action.get("paragraph_id")
            if not pid:
                changes.append("Skipped delete_paragraph: missing 'paragraph_id'")
                continue
                
            for sec in new_structure["sections"]:
                initial_len = len(sec["paragraphs"])
                sec["paragraphs"] = [p for p in sec["paragraphs"] if p["id"] != pid]
                if len(sec["paragraphs"]) < initial_len:
                    changes.append(f"Deleted paragraph {pid}")
                    
        if act_type == "update_paragraph_style":
            pid = action.get("paragraph_id")
            new_type = action.get("style_type") or action.get("style_name") # Fallback to style_name
            
            if not pid:
                changes.append("Skipped update_paragraph_style: missing 'paragraph_id'")
                continue
            if not new_type:
                changes.append(f"Skipped update_paragraph_style for {pid}: missing 'style_type'")
                continue
                
            found = False
            for sec in new_structure["sections"]:
                for p in sec["paragraphs"]:
                    if p["id"] == pid:
                        p["type"] = new_type
                        found = True
                        changes.append(f"Changed paragraph {pid} style to {new_type}")
                        break
            if not found:
                changes.append(f"Failed to find paragraph {pid} for style update")

        if act_type == "insert_paragraph":
            sec_id = action.get("section_id")
            new_text = action.get("new_text", "")
            
            if not sec_id:
                # Try to use the first section if ID is missing (better than failing)
                if new_structure.get("sections"):
                    sec_id = new_structure["sections"][0]["id"]
                    changes.append(f"Warning: Missing section_id for insert, defaulting to {sec_id}")
                else:
                    changes.append("Skipped insert_paragraph: missing 'section_id' and no sections available")
                    continue
            
            after_pid = action.get("after_paragraph_id")
            before_pid = action.get("before_paragraph_id")
            
            # Generate new PID (simple logic)
            import time
            new_pid = f"{sec_id}_new_{int(time.time()*1000)}_{len(changes)}"
            
            new_style = action.get("style_type", "text")
            new_p = {"id": new_pid, "text": new_text, "type": new_style}
            
            # Find section
            target_sec = None
            for sec in new_structure["sections"]:
                if sec["id"] == sec_id:
                    target_sec = sec
                    break
            
            if target_sec:
                if after_pid:
                    try:
                        idx = next(i for i, p in enumerate(target_sec["paragraphs"]) if p["id"] == after_pid)
                        target_sec["paragraphs"].insert(idx + 1, new_p)
                        changes.append(f"Inserted paragraph after {after_pid}")
                    except StopIteration:
                        # Fallback append
                        target_sec["paragraphs"].append(new_p)
                        changes.append(f"Inserted paragraph (fallback append) in {sec_id}")
                elif before_pid:
                    try:
                        idx = next(i for i, p in enumerate(target_sec["paragraphs"]) if p["id"] == before_pid)
                        target_sec["paragraphs"].insert(idx, new_p)
                        changes.append(f"Inserted paragraph before {before_pid}")
                    except StopIteration:
                        target_sec["paragraphs"].insert(0, new_p)
                        changes.append(f"Inserted paragraph (fallback prepend) in {sec_id}")
                else:
                    # Append
                    target_sec["paragraphs"].append(new_p)
                    changes.append(f"Inserted paragraph in {sec_id}")
            else:
                changes.append(f"Failed to find section {sec_id} for insertion")
             
        if act_type == "update_style_font":
            style_name = action.get("style_name")
            size = action.get("size_pt")
            
            if not style_name:
                changes.append("Skipped update_style_font: missing 'style_name'")
                continue
                
            # We need to store this in structure so parser can pick it up.
            # Let's add a 'styles' dict to meta if not exists.
            if "styles" not in new_structure["meta"]:
                new_structure["meta"]["styles"] = {}
                
            new_structure["meta"]["styles"][style_name] = {
                "font_name": action.get("font_name"),
                "size_pt": size,
                "bold": action.get("bold"),
                "italic": action.get("italic"),
                "justification": action.get("justification")
            }
            changes.append(f"Updated style '{style_name}' to {size}pt")

    return new_structure, changes
