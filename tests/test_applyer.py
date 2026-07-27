from doc_editor import applyer

def test_apply_replace_paragraph():
    structure = {
        "sections": [{
            "id": "s1",
            "paragraphs": [{"id": "s1_p1", "text": "Hello"}],
            "tables": []
        }]
    }
    actions = [{
        "action": "replace_paragraph",
        "section_id": "s1",
        "paragraph_id": "s1_p1",
        "new_text": "World"
    }]
    
    new_s, changes = applyer.apply_actions(structure, actions)
    assert new_s["sections"][0]["paragraphs"][0]["text"] == "World"
    assert len(changes) == 1

def test_apply_delete_paragraph():
    structure = {
        "sections": [{
            "id": "s1",
            "paragraphs": [{"id": "s1_p1", "text": "Hello"}],
            "tables": []
        }]
    }
    actions = [{
        "action": "delete_paragraph",
        "section_id": "s1",
        "paragraph_id": "s1_p1"
    }]
    
    new_s, changes = applyer.apply_actions(structure, actions)
    assert len(new_s["sections"][0]["paragraphs"]) == 0
    assert "Deleted paragraph" in changes[0]
