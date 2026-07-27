from typing import List, Optional, Union, Literal, Any

# --- Pydantic-free Models (Binary Hang Bypass) ---

class ActionBase:
    def __init__(self, action: str):
        self.action = action

class ReplaceParagraphAction(ActionBase):
    def __init__(self, section_id: str, paragraph_id: str, new_text: str, style_type: str = None):
        super().__init__("replace_paragraph")
        self.section_id = section_id
        self.paragraph_id = paragraph_id
        self.new_text = new_text
        self.style_type = style_type

class InsertParagraphAction(ActionBase):
    def __init__(self, section_id: str, new_text: str, after_paragraph_id: str = None, before_paragraph_id: str = None, style_type: str = "text"):
        super().__init__("insert_paragraph")
        self.section_id = section_id
        self.new_text = new_text
        self.after_paragraph_id = after_paragraph_id
        self.before_paragraph_id = before_paragraph_id
        self.style_type = style_type

class DeleteParagraphAction(ActionBase):
    def __init__(self, section_id: str, paragraph_id: str):
        super().__init__("delete_paragraph")
        self.section_id = section_id
        self.paragraph_id = paragraph_id

class ReplaceTextGloballyAction(ActionBase):
    def __init__(self, old_text: str, new_text: str):
        super().__init__("replace_text_globally")
        self.old_text = old_text
        self.new_text = new_text

class ClarifyAction(ActionBase):
    def __init__(self, question: str):
        super().__init__("clarify")
        self.question = question

class NoopAction(ActionBase):
    def __init__(self, reason: str = None):
        super().__init__("noop")
        self.reason = reason

# Logic is now handled by dictionaries in llm.py
