import pypdf
import os
import json
from pdfminer.high_level import extract_pages
from pdfminer.layout import LTTextContainer, LTChar

def extract_text_from_pdf(pdf_path):
    """
    Extracts plain text from a PDF file using pypdf.
    """
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")
        
    try:
        reader = pypdf.PdfReader(pdf_path)
        text = ""
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
        return text.strip()
    except Exception as e:
        print(f"Error extracting PDF text: {e}")
        return ""

def extract_styles_from_pdf(pdf_path):
    """
    Analyzes font sizes and weights to build a style guide for cloning.
    """
    sizes = []
    
    try:
        # We only need a few pages to get the pattern
        pages = list(extract_pages(pdf_path, maxpages=5))
        for page_layout in pages:
            for element in page_layout:
                if isinstance(element, LTTextContainer):
                    for text_line in element:
                        for character in text_line:
                            if isinstance(character, LTChar):
                                sizes.append({
                                    "size": round(character.size, 1),
                                    "bold": "Bold" in character.fontname or "bold" in character.fontname.lower()
                                })
                                break # First char of line
                        if len(sizes) > 200: break # Sufficient sample
    except Exception as e:
        print(f"Style extraction error: {e}")
        return {}

    if not sizes:
        return {}

    # Heuristic mapping
    # 1. Normal is usually the most frequent size
    from collections import Counter
    size_counts = Counter([s["size"] for s in sizes])
    normal_size = size_counts.most_common(1)[0][0]
    
    # 2. Headings are larger than normal
    larger_sizes = sorted([s for s in size_counts.keys() if s > normal_size], reverse=True)
    
    h1_size = larger_sizes[0] if len(larger_sizes) > 0 else normal_size + 4
    h2_size = larger_sizes[1] if len(larger_sizes) > 1 else (h1_size + normal_size) / 2
    
    return {
        "Normal": {"size_pt": normal_size, "bold": False, "justification": "justified"},
        "Heading 1": {"size_pt": h1_size, "bold": True},
        "Heading 2": {"size_pt": h2_size, "bold": True},
        "Heading 3": {"size_pt": normal_size + 1, "bold": True},
        "Title": {"size_pt": h1_size + 4, "bold": True, "justification": "center"}
    }
