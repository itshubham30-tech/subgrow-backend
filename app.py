import os

from dotenv import load_dotenv

# Load .env before importing config so GOOGLE_CLIENT_ID etc. are available
load_dotenv()

from flask import Flask, jsonify, request
from flask_cors import CORS
from werkzeug.middleware.proxy_fix import ProxyFix

from config import config
from routes.auth_routes import auth_bp
from routes.daily_reward_routes import daily_reward_bp
from routes.task_routes import task_bp
from routes.user_routes import user_bp
from routes.wallet_routes import wallet_bp
from routes.youtube_routes import youtube_bp
from routes.admin_routes import admin_bp
from routes.support_routes import support_bp
from utils.error_handler import register_error_handlers
from utils.logger import setup_logger
from utils.rate_limiter import limiter
from email_service import send_support_email


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["JSON_SORT_KEYS"] = False
    app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5MB max file size

    if not config.DEBUG and config.JWT_SECRET == "change_me":
        raise RuntimeError("JWT_SECRET must be set in production")

    # Proxy headers (X-Forwarded-For / X-Forwarded-Proto)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

    # CORS (lock down origins in production via env if needed)
    CORS(app, resources={r"/api/*": {"origins": "*"}})
    # Also allow CORS for uploads
    CORS(app, resources={r"/uploads/*": {"origins": "*"}})
    
    # Serve uploaded files
    from flask import send_from_directory
    from pathlib import Path
    import mimetypes
    
    uploads_path = Path("uploads")
    uploads_path.mkdir(exist_ok=True)
    
    @app.route("/uploads/<path:filename>")
    def uploaded_file(filename):
        file_path = uploads_path / filename
        if not file_path.exists():
            return jsonify({"error": "File not found"}), 404
        
        # Determine content type
        mimetype, _ = mimetypes.guess_type(str(file_path))
        if not mimetype:
            mimetype = 'application/octet-stream'
        
        # For images, set proper content type
        if filename.lower().endswith(('.jpg', '.jpeg')):
            mimetype = 'image/jpeg'
        elif filename.lower().endswith('.png'):
            mimetype = 'image/png'
        elif filename.lower().endswith('.gif'):
            mimetype = 'image/gif'
        
        return send_from_directory(
            str(uploads_path), 
            filename,
            mimetype=mimetype
        )

    # Logging
    app.logger_obj = setup_logger(config.APP_NAME, config.LOG_DIR, config.LOG_LEVEL)

    # Rate limiting
    limiter.init_app(app)

    # Error handling
    register_error_handlers(app)

    # Routes
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(daily_reward_bp, url_prefix="/api/daily-reward")
    app.register_blueprint(task_bp, url_prefix="/api/tasks")
    app.register_blueprint(user_bp, url_prefix="/api/users")
    app.register_blueprint(wallet_bp, url_prefix="/api/wallet")
    app.register_blueprint(youtube_bp, url_prefix="/api/youtube")
    app.register_blueprint(admin_bp, url_prefix="/api/admin")
    app.register_blueprint(support_bp, url_prefix="/api/support")

    @app.get("/api/health")
    def health():
        return jsonify({"status": True, "message": "OK", "data": {"env": config.FLASK_ENV}})

    @app.before_request
    def enforce_https():
        if config.REQUIRE_HTTPS and not config.DEBUG:
            proto = request.headers.get("X-Forwarded-Proto") or request.scheme
            if proto != "https":
                return jsonify({"status": False, "message": "HTTPS required", "data": {}}), 403

    @app.after_request
    def add_security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        if config.REQUIRE_HTTPS and not config.DEBUG:
            resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return resp

    @app.post("/contact-support")
    def contact_support():
        data = request.get_json() or {}
        user_email = data.get("email", "Not Provided")
        message = data.get("message", "No Message")

        subject = "SubGrow Support Request"

        body = f"""
Support Request Received

User Email: {user_email}

Message:
{message}
"""

        success = send_support_email(subject, body)

        if success:
            return jsonify({"status": "Email sent successfully"}), 200
        else:
            return jsonify({"error": "Email sending failed"}), 500

    @app.post("/report-problem")
    def report_problem():
        data = request.get_json() or {}
        user_email = data.get("email", "Not Provided")
        description = data.get("description", "No Description")
        app_version = data.get("app_version", "Unknown")

        subject = "SubGrow Problem Report"

        body = f"""
Problem Report

User Email: {user_email}
App Version: {app_version}

Description:
{description}
"""

        success = send_support_email(subject, body)

        if success:
            return jsonify({"status": "Problem report sent"}), 200
        else:
            return jsonify({"error": "Email sending failed"}), 500

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=config.DEBUG)
