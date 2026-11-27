"""Seed the QuestionBank table in local SQLite or AWS DynamoDB."""

from __future__ import annotations

from app import create_app
from config import Settings


def main() -> None:
    settings = Settings.from_env()
    app = create_app(settings=settings, seed_questions=False)
    qb = app.config["QUESTION_BANK"]
    count = qb.seed_defaults()
    print(f"Seeded {count} questions into {settings.storage_backend} QuestionBank.")


if __name__ == "__main__":
    main()
