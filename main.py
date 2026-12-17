from uvicorn.middleware.wsgi import WSGIMiddleware

from app.api import app as flask_app
from app.db import init_db


init_db()
app = WSGIMiddleware(flask_app)
