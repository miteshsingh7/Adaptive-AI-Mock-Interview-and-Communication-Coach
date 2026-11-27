#!/usr/bin/env bash
set -euo pipefail

# Package the Flask + apig-wsgi backend into function.zip for AWS Lambda (Python 3.11 x86_64)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

rm -rf package function.zip
mkdir -p package

./venv/bin/pip install \
  flask \
  flask-cors \
  python-dotenv \
  apig-wsgi \
  --platform manylinux2014_x86_64 \
  --implementation cp \
  --python-version 3.11 \
  --only-binary=:all: \
  --target package \
  --quiet

cp -r app prompts config.py run.py seed_db.py package/
cd package && zip -r ../function.zip . -q
cd "$SCRIPT_DIR"
rm -rf package

echo "Created $(pwd)/function.zip ($(du -h function.zip | cut -f1))"
