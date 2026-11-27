# Adaptive AI Mock Interview & Communication Coach

A text-based interview practice platform built with **React + Vite**, **Flask + `apig-wsgi`**, **SQLite / Amazon DynamoDB**, and a unified **LLM Provider interface** (**Amazon Bedrock** primary with automatic **Groq** fallback and deterministic **Mock** mode for offline development).

---

## Architecture

```
React + Vite UI ──▶ API Gateway (HTTP API) ──▶ AWS Lambda (Flask + apig-wsgi)
                                                       │
                          ┌────────────────────────────┴────────────────────────────┐
                          ▼                                                         ▼
            DynamoDB / SQLite Store                               Unified LLM Provider Interface
     (Sessions, Answers, QuestionBank)                (Bedrock Converse -> Groq Fallback -> Mock)
```

### Key Features
- **Role & Track Setup:** Predefined roles (`Associate Software Engineer`, `Data Analyst`, `Frontend Developer`, `Backend Developer`, `Cloud & DevOps Associate`) with `technical` (topic-focused) and `behavioral` (STAR) tracks.
- **Question Bank + AI Top-Up:** Curated seed questions cached in `QuestionBank`, topped up dynamically by the LLM and cached to avoid repeat questions and reduce API cost.
- **Strict Rubric Evaluation & Communication Coaching:** Scores `technical_accuracy` (technical only), `clarity`, `completeness`, and `structure` (STAR for behavioral) on a `1–5` scale, computes deterministic `overall` averages, enforces strict JSON validation with automatic retries, and surfaces strengths, gaps, filler/clarity coaching, and a stronger sample answer.
- **Adaptive Follow-Up & Difficulty Progression:**
  - Weak answers (`overall < 3.0`) queue a targeted **probing follow-up** before moving on.
  - Strong answers (`overall >= 4.0`) escalate difficulty (`easy → medium → hard`).
- **Session Report & History Trend:** Aggregates per-dimension averages, surfaces actionable tips for the two weakest dimensions, and stores session history with a score trend chart.

---

## Run Locally (Zero-AWS Default)

### 1. Backend
```bash
cd backend
python3.11 -m venv venv
./venv/bin/pip install -r requirements.txt
cp .env.example .env

# Option A: Zero-key deterministic mock mode
LLM_PROVIDER=mock STORAGE_BACKEND=sqlite ./venv/bin/python run.py

# Option B: Bedrock primary with Groq fallback (set GROQ_API_KEY in .env)
./venv/bin/python run.py
```
Backend runs on `http://localhost:8000`.

### 2. Frontend
```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```
Open `http://localhost:5173`.

---

## Run Tests & Build Checks

```bash
# Backend unit & integration tests (includes Moto DynamoDB + Lambda handler + Bedrock->Groq fallback tests)
cd backend
./venv/bin/pytest tests -v --cov=app --cov-report=term-missing

# Frontend production bundle
cd ../frontend
npm run build
```

---

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Service status, active storage & LLM provider |
| `GET` | `/roles` | Predefined roles, suggested topics, and categories |
| `POST` | `/sessions` | Create session & return Question 1 |
| `GET` | `/sessions/<id>/next` | Get active question, probing follow-up, or next adaptive question |
| `POST` | `/sessions/<id>/answer` | Evaluate answer, save rubric feedback, update adaptive state |
| `GET` | `/sessions/<id>/report` | Aggregated scores, weakest-dimension tips, and full Q&A breakdown |
| `GET` | `/history?user_id=...` | List past sessions and score average |

---

## AWS Deployment (`ap-southeast-2`)

1. **DynamoDB Tables** (defined in `backend/template.yaml`):
   - `Sessions` (`userId` PK, `sessionId` SK, plus GSI `sessionId-index` on `sessionId`)
   - `Answers` (`sessionId` PK, `questionIndex` SK)
   - `QuestionBank` (`roleCategory` PK, `questionId` SK)
2. **Package Lambda Zip**:
   ```bash
   cd backend
   chmod +x package_lambda.sh
   ./package_lambda.sh
   ```
3. **Deploy via SAM / CloudFormation** (or `aws lambda create-function` using `run.handler` with `STORAGE_BACKEND=dynamodb`, `LLM_PROVIDER=bedrock`, `LLM_FALLBACK_PROVIDER=groq`, and `GROQ_API_KEY=<your-key>`).
4. **Seed QuestionBank in DynamoDB**:
   ```bash
   STORAGE_BACKEND=dynamodb AWS_REGION=ap-southeast-2 SESSIONS_TABLE=<...> ANSWERS_TABLE=<...> QUESTION_BANK_TABLE=<...> ./venv/bin/python seed_db.py
   ```
5. **Frontend Hosting:** Set `VITE_API_URL=<API Gateway Invoke URL>` in `frontend/.env`, run `npm run build`, and host `frontend/dist/` on AWS Amplify or S3 + CloudFront.
