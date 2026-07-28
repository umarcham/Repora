import os
import logging
import requests
import json
import time
from typing import List

# --- CONFIG ---
logger = logging.getLogger(__name__)

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
MODEL_NAME = "gemini-3-flash-preview"
API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL_NAME}:generateContent?key={GEMINI_API_KEY}"
DEBUG_LOG = os.environ.get("LLM_DEBUG", "false").lower() == "true"  # opt-in via env var

# Robust parsing for JSON object with { "actions": [...], "suggestions": [...] }
def extract_json(text):
    import re
    import json
    
    # 1. Clean up extreme artifacts
    text = text.strip()
    text = re.sub(r'^```json\s*', '', text, flags=re.MULTILINE)
    text = re.sub(r'```$', '', text, flags=re.MULTILINE)
    text = text.strip()

    # 2. Strategy A: Find all candidate JSON blocks using regex
    candidates = []
    
    stack = []
    start = -1
    for i, char in enumerate(text):
        if char == '{':
            if not stack: start = i
            stack.append('{')
        elif char == '}':
            if stack:
                stack.pop()
                if not stack:
                    candidates.append(text[start : i + 1])
    
    stack = []
    start = -1
    for i, char in enumerate(text):
        if char == '[':
            if not stack: start = i
            stack.append('[')
        elif char == ']':
            if stack:
                stack.pop()
                if not stack:
                    candidates.append(text[start : i + 1])

    candidates.sort(key=len, reverse=True)

    errors = []
    for cand in candidates:
        try:
            data = json.loads(cand)
            if isinstance(data, (dict, list)):
                if isinstance(data, list):
                    return {"actions": data, "suggestions": []}
                if 'actions' in data or 'action' in data:
                    return data
        except json.JSONDecodeError as e:
            errors.append(str(e))
            continue

    s_idx = text.find('{')
    e_idx = text.rfind('}')
    if s_idx != -1 and e_idx != -1 and e_idx > s_idx:
        try:
            return json.loads(text[s_idx:e_idx+1])
        except json.JSONDecodeError: pass

    s_idx = text.find('[')
    e_idx = text.rfind(']')
    if s_idx != -1 and e_idx != -1 and e_idx > s_idx:
        try:
            return {"actions": json.loads(text[s_idx:e_idx+1]), "suggestions": []}
        except json.JSONDecodeError: pass
    
    segments = re.findall(r'\{[^{}]*\}', text)
    if segments:
         brute_actions = []
         for seg in segments:
              try:
                   obj = json.loads(seg)
                   if isinstance(obj, dict) and ('action' in obj or 'new_text' in obj):
                        brute_actions.append(obj)
              except: pass
         if brute_actions:
              return {"actions": brute_actions, "suggestions": ["Repaired via Brute Force"]}

    raise ValueError(f"No valid JSON structure found. Parsed {len(candidates)} candidates. segments: {len(segments)}")

def find_nested_key(d, target_key):
    if not isinstance(d, dict): return None
    if target_key in d: return d[target_key]
    for v in d.values():
        found = find_nested_key(v, target_key)
        if found: return found
    return None

def repair_and_validate(action_dict, adapter=None):
    if not isinstance(action_dict, dict): return None
    
    for p_key in ['parameters', 'params', 'data', 'section', 'args', 'fields']:
        if p_key in action_dict and isinstance(action_dict[p_key], dict):
            params = action_dict.pop(p_key)
            for k, v in params.items():
                if k not in action_dict: action_dict[k] = v

    act = str(action_dict.get('action', '')).lower()
    if not act:
        if 'new_text' in action_dict or 'text' in action_dict or 'content' in action_dict:
            if 'old_text' in action_dict or 'search' in action_dict: act = 'replace_text_globally'
            elif 'paragraph_id' in action_dict or 'pid' in action_dict: act = 'replace_paragraph'
            else: act = 'insert_paragraph'
        action_dict['action'] = act

    if act in ['insert_content_at_end', 'append_content', 'add_text', 'insert', 'insert_text', 'add', 'add_paragraph', 'add_content_to_end', 'append_to_doc', 'new_paragraph']:
        action_dict['action'] = act = 'insert_paragraph'
        if 'after_paragraph_id' not in action_dict and 'before_paragraph_id' not in action_dict:
            action_dict['after_paragraph_id'] = 'end'
    elif act in ['replace_text', 'search_and_replace', 'replace_globally', 'text_replace', 'replace']:
        action_dict['action'] = act = 'replace_text_globally'
    elif act in ['change_style', 'set_style', 'update_style', 'styling', 'style', 'update_paragraph_style']:
        action_dict['action'] = act = 'update_paragraph_style'
    elif act in ['add_section', 'insert_section', 'new_section']:
        action_dict['action'] = act = 'insert_paragraph'
        if 'title' in action_dict:
            action_dict['new_text'] = action_dict.pop('title')
            action_dict['style_type'] = 'h2'
        if 'after_paragraph_id' not in action_dict:
            action_dict['after_paragraph_id'] = 'end'
    
    mapping = {
        'style': 'style_type', 'type': 'style_type', 'paragraph_type': 'style_type',
        'text': 'new_text', 'content': 'new_text', 'body': 'new_text', 'paragraph': 'new_text', 'new_content': 'new_text', 'replacement_text': 'new_text', 'replace_text': 'new_text',
        'after_id': 'after_paragraph_id', 'before_id': 'before_paragraph_id', 'search': 'old_text'
    }
    for k_from, k_to in mapping.items():
        if k_from in action_dict:
            val = action_dict.pop(k_from)
            if k_to not in action_dict: action_dict[k_to] = val

    if 'style_type' in action_dict:
        s_val = str(action_dict['style_type']).lower()
        if s_val in ['p', 'normal', 'paragraph', 'body', 'plain', 'text']: s_val = 'text'
        if s_val in ['h1', 'h2', 'h3', 'text', 'list_item', 'title']: action_dict['style_type'] = s_val
        else: action_dict['style_type'] = 'text'

    if 'old_text' not in action_dict:
        for k in ['search_text', 'find_text', 'target_text', 'old_content']:
            if k in action_dict:
                action_dict['old_text'] = action_dict.pop(k)
                break

    sec_required = ['replace_paragraph', 'insert_paragraph', 'delete_paragraph', 'update_paragraph_style', 'rewrite_section']
    
    if act in sec_required:
        if 'section_id' not in action_dict:
            found_sid = find_nested_key(action_dict, 'section_id') or find_nested_key(action_dict, 'sid')
            action_dict['section_id'] = found_sid if found_sid else 's1'
        sid = action_dict.get('section_id', 's1')
        for id_key in ['paragraph_id', 'after_paragraph_id', 'before_paragraph_id']:
            if id_key in action_dict:
                val = str(action_dict[id_key])
                if val.startswith('p') and '_' not in val:
                    action_dict[id_key] = f"{sid}_{val}"
    else:
        action_dict.pop('section_id', None)
        action_dict.pop('sid', None)

    if act == "update_style_font":
        if 'style_name' not in action_dict: action_dict['style_name'] = 'Normal'
        if 'size_pt' not in action_dict:
            for k in ['font_size', 'size', 'fontsize']:
                if k in action_dict: 
                    val_str = str(action_dict.pop(k))
                    import re
                    digits = re.findall(r'\d+', val_str)
                    if digits:
                        action_dict['size_pt'] = int(digits[0])
                    break
            if 'size_pt' not in action_dict: action_dict['size_pt'] = 11

    for k in ['after_section_id', 'before_section_id', 'path', 'index']:
        action_dict.pop(k, None)

    if act == 'insert_paragraph' and action_dict.get('new_text'):
         return {
             "action": "insert_paragraph",
             "section_id": action_dict.get('section_id', 's1'),
             "new_text": str(action_dict['new_text']),
             "style_type": action_dict.get('style_type', 'text'),
             "after_paragraph_id": action_dict.get('after_paragraph_id', 'end')
         }
    elif act == 'replace_text_globally' and action_dict.get('new_text') and action_dict.get('old_text'):
        return {
            "action": "replace_text_globally",
            "old_text": str(action_dict['old_text']),
            "new_text": str(action_dict['new_text'])
        }
    elif act == 'replace_paragraph' and action_dict.get('paragraph_id') and action_dict.get('new_text'):
        return {
            "action": "replace_paragraph",
            "section_id": action_dict.get('section_id', 's1'),
            "paragraph_id": str(action_dict['paragraph_id']),
            "new_text": str(action_dict['new_text']),
            "style_type": action_dict.get('style_type', 'text')
        }
    elif act == 'update_paragraph_style' and action_dict.get('paragraph_id'):
        return {
            "action": "update_paragraph_style",
            "section_id": action_dict.get('section_id', 's1'),
            "paragraph_id": str(action_dict['paragraph_id']),
            "style_type": action_dict.get('style_type', 'text')
        }
    elif act == 'update_style_font':
        return {
            "action": "update_style_font",
            "style_name": action_dict.get('style_name', 'Normal'),
            "size_pt": action_dict.get('size_pt', 11),
            "bold": action_dict.get('bold'),
            "italic": action_dict.get('italic'),
            "justification": action_dict.get('justification')
        }
    elif act == 'noop':
        return {"action": "noop", "reason": str(action_dict.get('reason', 'Forced Noop'))}
        
    return None

def get_edit_actions(instruction, full_structure, context_pid=None, custom_system_prompt=None):
    doc_context = full_structure
    focus_msg = ""
    if context_pid:
        target_content = ""
        for sec in full_structure.get('sections', []):
            for p in sec.get('paragraphs', []):
                if p.get('id') == context_pid:
                    target_content = p.get('text', '')
                    break
        if target_content:
            focus_msg = f"\n\n[TARGET FOCUS]: Selection: \"{target_content}\" (ID: {context_pid})."
        
    system_prompt = custom_system_prompt if custom_system_prompt else (
        "System: You are DocEdit Assistant. Return `{\"actions\": [...], \"suggestions\": [...]}`\n"
        "RULES:\n"
        "1. KEYS: Use `new_text`, `old_text`, `action`. NEVER `text` or `content`.\n"
        "2. STYLES: `h1`, `h2`, `h3`, `text`, `list_item`, `title`.\n"
        "3. SECTIONS: Use `section_id`: 's1'.\n"
        "4. ANTI-PLACEHOLDER: Write REAL content. NO brackets [Title].\n"
        "5. FULL REPORTS: If asked for a 'Full Report', provide ALL sections (Intro, Methodology, Analysis, Conclusion) as a sequence of `insert_paragraph` actions along with `replace_text_globally` to fill placeholders in the template.\n"
        "6. FONT SIZE: To change font sizes natively (e.g. 12pt), use action: 'update_style_font', style_name: 'Normal' (or 'Heading 1'), size_pt: 12."
    )
    
    prompt = f"User Instruction: {instruction}{focus_msg}\n\nDocument Extract: {json.dumps(doc_context)}"
    
    if not GEMINI_API_KEY or GEMINI_API_KEY == "your_api_key_here":
         return {"actions": [{"action": "noop", "reason": "API Key missing"}], "suggestions": []}

    max_retries = 3
    last_error = "Unknown Error"
    BASE_BACKOFF = 2  # seconds — doubles each retry: 2, 4, 8

    for attempt in range(max_retries):
        # Exponential backoff: wait before every attempt (including first, to respect rate limits)
        backoff = BASE_BACKOFF ** (attempt + 1)
        logger.debug(f"Gemini attempt {attempt + 1}/{max_retries} — waiting {backoff}s")
        time.sleep(backoff)

        current_temp = 0.4 + (attempt * 0.4) 
        headers = {"Content-Type": "application/json"}
        data = {
            "contents": [{"parts": [{"text": system_prompt + "\n\n" + prompt}]}],
            "generationConfig": {"temperature": current_temp, "maxOutputTokens": 8192}
        }
        
        try:
            response = requests.post(API_URL, headers=headers, json=data, timeout=90)
            
            if response.status_code == 429:
                logger.warning("Gemini 429 Too Many Requests — backing off 15s")
                time.sleep(15)
                continue
                
            if response.status_code != 200:
                raise Exception(f"Gemini API Error (HTTP {response.status_code})")
                
            result = response.json()
            text = result['candidates'][0]['content']['parts'][0]['text']
            
            logger.debug(f"Gemini raw response (attempt {attempt+1}): {text[:500]}...")
            
            try:
                data_raw = extract_json(text)
                final_actions = []
                
                actions_raw = data_raw.get('actions', [])
                if isinstance(actions_raw, dict): actions_raw = [actions_raw]
                elif not isinstance(actions_raw, list): actions_raw = []
                
                for raw_action in actions_raw:
                    if not isinstance(raw_action, dict): continue
                    
                    if raw_action.get('action') == 'insert_section':
                        sec_data = raw_action.get('section', raw_action)
                        sid = raw_action.get('section_id') or raw_action.get('sid') or 's1'
                        ps = sec_data.get('paragraphs', [])
                        title = sec_data.get('title')
                        if title: ps.insert(0, {"text": title, "style": "h2"})
                        for p_item in ps:
                            if isinstance(p_item, str): p_item = {"text": p_item}
                            item_to_rep = {
                                "action": "insert_paragraph",
                                "section_id": sid,
                                "new_text": p_item.get('text') or p_item.get('new_text'),
                                "style_type": p_item.get('style') or p_item.get('type') or 'text'
                            }
                            repaired = repair_and_validate(item_to_rep)
                            if repaired: final_actions.append(repaired)
                        continue

                    if DEBUG_LOG:
                        logger.debug(f"Processing raw_action: {str(raw_action)[:100]}...")

                    repaired = repair_and_validate(raw_action)
                    
                    if DEBUG_LOG:
                        logger.debug(f"Repaired action result: {repaired}")

                    if repaired: final_actions.append(repaired)

                if final_actions:
                    return {"actions": final_actions, "suggestions": data_raw.get('suggestions', ["Make it more formal"])}
                
                last_error = "Zero valid actions after repair."
            except Exception as pe:
                last_error = f"Processing failed: {pe}"
                
        except Exception as e:
            last_error = str(e)
            if attempt == max_retries - 1:
                return {"actions": [{"action": "noop", "reason": f"AI Parsing error after {max_retries} attempts: {last_error}"}], "suggestions": []}
            import time
            time.sleep(0.5)

    return {"actions": [{"action": "noop", "reason": f"Final Failure: {last_error}"}], "suggestions": []}
def get_vision_analysis(prompt, image_data, mime_type):
    """
    Sends an image + prompt to Gemini Vision.
    """
    headers = {"Content-Type": "application/json"}
    data = {
        "contents": [{
            "parts": [
                {"text": prompt},
                {
                    "inlineData": {
                        "mimeType": mime_type,
                        "data": image_data
                    }
                }
            ]
        }],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 2048}
    }
    
    try:
        response = requests.post(API_URL, headers=headers, json=data, timeout=90)
        if response.status_code != 200:
            logger.error(f"Vision API Error: {response.status_code} — {response.text[:200]}")
            return None
            
        result = response.json()
        return result['candidates'][0]['content']['parts'][0]['text']
    except Exception as e:
        logger.error(f"Vision request failed: {e}")
        return None
