# Implementation and validation notes

## Multi-skill questions
The React quiz and API accept `skill_ids` arrays. One answer updates every mapped skill. The training script splits multi-skill source rows into one skill-level row per concept. This is a pragmatic first implementation; a research-grade multi-concept KT architecture should encode the full multi-hot skill vector as one event and evaluate that event-level formulation separately.

## Online vs offline models
The interactive app currently uses BKT for immediate, per-answer state updates because BKT has a compact, interpretable state transition. The training pipeline fits and evaluates Logistic Regression, Random Forest and BKT; it trains DKT when PyTorch is installed. The app's health endpoint identifies the online model. Do not describe all four as simultaneously updating live until a model-serving/inference adapter for the other three is added and tested.

## Licensed question bank
The bundled Algebra items are original demo examples. For production, ingest institution-owned/licensed questions and map each to skill IDs, difficulty, learning objective, explanation and prerequisite metadata. Keep answer keys server-side.

## Privacy and consent
The prototype supports student data export and deletion. Before a real deployment add secure secret management, HTTPS, password reset, rate limiting, audit logs, backup/deletion lifecycle, institutional authorization, guardian/learner consent as applicable, retention policies and a privacy review. Never use identifiable student records in public GitHub repositories.

## Evaluation plan
1. Freeze the student-disjoint test set before tuning.
2. Report AUC, PR-AUC, F1, log loss, Brier score and calibration; compare to simple baselines.
3. Report per-skill metrics and confidence intervals.
4. Ask teachers/subject experts to review skill mappings and recommended sequences.
5. Run usability tests with participants who understand the prototype's research/demo status.
6. To claim improved learning, design a consented study with pre-registered outcomes and an appropriate comparison group. Offline correctness prediction is not evidence of learning gains.
