import os
import logging
from dotenv import load_dotenv
load_dotenv()

from flask import Flask, jsonify
from flask_cors import CORS

# Initialize Firebase (Skip if LOCAL_DEV)
if os.environ.get("LOCAL_DEV") != "true":
    import firebase_admin
    try:
        firebase_admin.initialize_app()
    except ValueError:
        pass

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

import mimetypes
mimetypes.add_type('video/mp4', '.mp4')

def create_app():
    app = Flask(__name__)
    app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev_secret")
    
    # CORS
    allowed_origin = os.environ.get("ALLOWED_ORIGIN", "*")
    CORS(app, resources={r"/*": {"origins": allowed_origin}})

    # Config
    app.config['MAX_CONTENT_LENGTH'] = 10 * 1024 * 1024  # 10MB limit
    app.config['UPLOAD_FOLDER'] = os.path.join(os.getcwd(), 'data')
    
    # Ensure data directory exists
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    # Register Blueprints
    from doc_editor.routes import doc_bp
    app.register_blueprint(doc_bp)

    @app.route('/health')
    def health():
        """
        Production health check. Returns 200 only if ALL critical services are up.
        Checks: Flask app, Upstash Redis connectivity.
        Used by Cloud Run / load balancers to decide whether to send traffic.
        """
        import time
        checks = {"status": "ok", "timestamp": int(time.time()), "services": {}}

        # ── Redis check ─────────────────────────────────────────────────────
        try:
            from doc_editor import redis_client
            r = redis_client.get_redis()
            r.set("repora:health:ping", "1")
            val = r.get("repora:health:ping")
            r.delete("repora:health:ping")
            checks["services"]["redis"] = "ok" if val else "error"
        except Exception as e:
            app.logger.error(f"Health check — Redis FAILED: {e}")
            checks["services"]["redis"] = f"error: {str(e)[:80]}"
            checks["status"] = "degraded"

        # ── Gemini API key present (not connectivity, just config) ───────────
        import os
        checks["services"]["gemini_key"] = "ok" if os.environ.get("GEMINI_API_KEY") else "missing"
        if checks["services"]["gemini_key"] == "missing":
            checks["status"] = "degraded"

        http_status = 200 if checks["status"] == "ok" else 503
        return jsonify(checks), http_status

    return app

app = create_app()

if __name__ == '__main__':
    # Run server
    # Must use 0.0.0.0 so Docker container can access via host.docker.internal
    # Port 5000 is often taken by AirPlay (AirTunes) on Mac. Using 5001 to be safe.
    port = int(os.environ.get("PORT", 5002))
    app.run(host='0.0.0.0', port=port, debug=False)
