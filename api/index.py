import os
import sys
from urllib.parse import parse_qs, urlencode

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app import app


class VercelPathMiddleware:
    """Restores the original request path when Vercel rewrites routes to /api/index."""

    def __init__(self, wsgi_app):
        self.wsgi_app = wsgi_app

    def __call__(self, environ, start_response):
        raw_qs = environ.get("QUERY_STRING", "")
        params = parse_qs(raw_qs, keep_blank_values=True)
        rewritten_path = params.pop("__vercel_path", [None])[0]

        if rewritten_path is not None:
            if not rewritten_path.startswith("/"):
                rewritten_path = "/" + rewritten_path
            environ["PATH_INFO"] = rewritten_path
            environ["QUERY_STRING"] = urlencode(params, doseq=True)
        elif environ.get("PATH_INFO", "") in ("/api/index", "/api/index/"):
            orig = (
                environ.get("HTTP_X_VERCEL_FORWARDED_PATH")
                or environ.get("HTTP_X_ORIGINAL_URL")
                or environ.get("HTTP_X_FORWARDED_URI")
                or "/"
            )
            environ["PATH_INFO"] = orig.split("?", 1)[0] or "/"

        return self.wsgi_app(environ, start_response)


app.wsgi_app = VercelPathMiddleware(app.wsgi_app)
