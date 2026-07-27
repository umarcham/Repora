import pytest
import os
import docx
from doc_editor import parsers

@pytest.fixture
def sample_docx(tmp_path):
    d = docx.Document()
    d.add_paragraph("First paragraph.")
    d.add_paragraph("Second paragraph.")
    t = d.add_table(rows=1, cols=2)
    t.cell(0,0).text = "C1"
    t.cell(0,1).text = "C2"
    path = tmp_path / "test.docx"
    d.save(path)
    return str(path)

def test_parse_structure(sample_docx):
    structure = parsers.parse_docx_to_structure(sample_docx)
    assert len(structure["sections"]) == 1
    assert len(structure["sections"][0]["paragraphs"]) == 2
    assert structure["sections"][0]["paragraphs"][0]["text"] == "First paragraph."
    assert len(structure["sections"][0]["tables"]) == 1
    assert structure["sections"][0]["tables"][0]["rows"][0][0] == "C1"

def test_patch_docx(sample_docx, tmp_path):
    structure = parsers.parse_docx_to_structure(sample_docx)
    # Modify structure
    structure["sections"][0]["paragraphs"][0]["text"] = "Modified First."
    
    out_path = tmp_path / "out.docx"
    parsers.patch_docx_from_structure(sample_docx, structure, str(out_path))
    
    # Verify
    new_doc = docx.Document(out_path)
    assert new_doc.paragraphs[0].text == "Modified First."
