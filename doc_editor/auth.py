import os
import functools
import logging
from flask import request, jsonify

logger = logging.getLogger(__name__)

# Initialize Firebase Admin SDK (Skip if LOCAL_DEV)
if os.environ.get("LOCAL_DEV") != "true":
    import firebase_admin
    from firebase_admin import auth as firebase_auth, credentials
    try:
        firebase_admin.get_app()
    except ValueError:
        firebase_admin.initialize_app()
else:
    logger.info("AUTH: Skipping Firebase initialization due to LOCAL_DEV=true")

def verify_token(f):
    @functools.wraps(f)
    def decorated_function(*args, **kwargs):
        # LOCAL_DEV Bypass
        if os.environ.get("LOCAL_DEV") == "true":
            logger.debug("AUTH: LOCAL_DEV bypass — skipping token verification")
            request.user = {"email": "local-dev@example.com", "uid": "local-dev-user"}
            return f(*args, **kwargs)

        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return jsonify({"error": "Unauthorized: Missing or invalid token"}), 401
        
        id_token = auth_header.split('Bearer ')[1]
        try:
            logger.debug("Verifying Firebase ID token...")
            # Verify the ID token
            decoded_token = firebase_auth.verify_id_token(id_token)
            request.user = decoded_token # Attach user info to request
            logger.debug("Firebase ID token verified successfully")
        except Exception as e:
            logger.error(f"Token verification failed: {e}")
            return jsonify({"error": "Unauthorized: Invalid token"}), 401
            
        return f(*args, **kwargs)
    
    return decorated_function
