import os, sys
# Add current dir to path
sys.path.append(os.getcwd())

from doc_editor import storage, llm, parsers, applyer
from doc_editor.routes import generation_job

# Mock doc_id
doc_id = "test_doc_123"
doc_dir = os.path.join(storage.BASE_DIR, doc_id)
os.makedirs(doc_dir, exist_ok=True)

print("Starting generation_job simulation...")
try:
    generation_job(doc_id, "Artificial Intelligence in Medicine", "None")
    print("Simulation finished (unexpected success or status written)")
except Exception as e:
    print(f"FAILED with exception: {e}")
    import traceback
    traceback.print_exc()
finally:
    status_path = os.path.join(doc_dir, 'status.json')
    if os.path.exists(status_path):
        import json
        with open(status_path, 'r') as f:
            print(f"Status file content: {json.load(f)}")
    else:
        print("Status file NOT CREATED.")
