from app.api import app
from app.db import init_db

init_db()
app.run(debug=True)
