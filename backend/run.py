"""Local Flask entrypoint and AWS Lambda WSGI handler."""

from __future__ import annotations

from apig_wsgi import make_lambda_handler

from app import create_app
from config import Settings

settings = Settings.from_env()
# In Lambda/DynamoDB mode, QuestionBank is pre-seeded by seed_db.py to keep cold starts fast.
app = create_app(
    settings=settings,
    seed_questions=(settings.storage_backend == "sqlite"),
)
handler = make_lambda_handler(app)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=settings.port, debug=True)
