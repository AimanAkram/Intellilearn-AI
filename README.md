# IntelliLearn AI — Adaptive Knowledge Tracing

A runnable hackathon prototype that tracks a learner's evolving, skill-level knowledge estimates from quiz interactions.

## Included
- Four models: Bayesian Knowledge Tracing (BKT), Logistic Regression, Random Forest, and Deep Knowledge Tracing (LSTM).
- Multi-skill question mapping: one question can assess multiple skills. Skill-level updates are applied to each mapped skill.
- Student and teacher accounts with role-based access.
- Quiz delivery, answer/event storage, per-answer model prediction and BKT state updates.
- Skill mastery dashboard, learning recommendations, teacher class overview.
- Student feedback, data export and account deletion endpoints.
- React + Vite browser UI.

## Important scientific limits
- Mastery is a model estimate, not a direct measurement of understanding.
- The bundled question bank is **demo content written for this prototype**, not a licensed commercial question bank. Replace it with content you own or are licensed to use.
- ASSISTments is a historical, domain-specific dataset. Validate external generalization before real deployment.
- Offline prediction metrics do not prove learning gains. A learning study requires consent, expert review, an approved protocol and appropriate safeguards.
- The four models are compared as predictive models; BKT and DKT are the knowledge-tracing approaches. The two classical models are baselines.
- For a hackathon demo, the app works without trained artifacts using a transparent BKT fallback. Train the models on the official dataset to enable the other model predictions.

## Quick start

### 1) Backend
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
API docs: http://127.0.0.1:8000/docs

Demo accounts are created on first start:
- Student: `student@intellilearn.demo` / `Student123!`
- Teacher: `teacher@intellilearn.demo` / `Teacher123!`

Change these credentials before sharing/deploying. This prototype uses a local SQLite database and is not production-hardened.

### 2) React browser UI
Open another terminal:
```bash
cd frontend
npm install
npm run dev
```
Open the Vite URL (usually http://localhost:5173). The UI expects the API at http://127.0.0.1:8000.

Optional: create `frontend/.env`:
```
VITE_API_URL=http://127.0.0.1:8000
```

### 3) Train four models
Put the official CSV at:
`backend/data/skill_builder_data_corrected_collapsed.csv`

Then:
```bash
cd backend
python train_models.py
```
This writes model artifacts and evaluation metrics under `backend/artifacts/`. Install CPU PyTorch from the official PyTorch instructions if the default dependency installation does not select the right wheel.

## Dataset schema and multi-skill note
The trainer expects `user_id`, `order_id`, `skill_id`, and `correct`. `skill_id` values such as `12_19` are expanded into multiple skill labels during training rather than silently discarded. Student-disjoint train/validation/test splitting is used. Rows are evaluated as response events, with multi-skill event targets represented by the mean predicted probability over mapped skills. For a production research-grade multi-concept KT model, use a multi-label event representation and validate it separately.

## Privacy controls
- Student data is scoped to the authenticated student.
- Teachers can see demo class members and their aggregate progress.
- Students can export their event history or request account deletion.
- This demo does not include FERPA/GDPR compliance certification, encryption-at-rest key management, audit-grade access logs, or institutional consent workflows. Add these before real student deployment.

## Recommendation quality
The recommendation endpoint selects the lowest estimated mastery skill for which demo questions are available, with a simple difficulty progression. It does not claim to know the best pedagogical sequence. Replace the heuristic with expert-reviewed learning objectives and evaluate recommendations with educators and a consented study.

## Project structure
- `backend/app/`: FastAPI API, database, authentication, knowledge tracing and question bank
- `backend/train_models.py`: four-model training/evaluation pipeline
- `frontend/`: React + Vite dashboard
- `docs/`: implementation and evaluation notes
