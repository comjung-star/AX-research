# Enterprise AX case recommendation — paper reproduction

Initial curated draft for “Enterprise AX Case Recommendation Using Sentence Embeddings and Business Function Perspective Selection.” This branch contains 112 structured AX cases (Problem/Task/Context), 84 unique source URLs, 20 synthetic questions, a four-perspective catalog and selections, frozen recommendations, 2,240 OpenAI judgments, original source code and model configuration, and frozen control results. It does **not** yet contain the additional three evaluators' original grade tables or a fully verified end-to-end environment.

## Quick start: offline replay
No API keys or paid calls are required. Python 3.11+ (standard library only):
```sh
python scripts/verify_frozen_metrics.py
```
Original control experiment (Node.js 18+, no additional packages):
```sh
node scripts/perspective_selector_ablation_20261114.mjs
```
The latter regenerates the original control results/report from frozen data. Expected OpenAI mean F1: A 31.07%, B 36.21%, C 37.26%, POOL 36.08%, SELECTED 36.28%, RANDOM 32.80%. A/B/C F1 were independently recalculated during curation; full clean-checkout execution of these commands has not yet been performed.

## Data and prompts
- Cases: docs/dense-bm25-candidates-2026-10-27/case_registry.json
- Case sources: docs/core-preserved-e-validation-2026-11-07/source_registry.json
- Questions, selections, rankings, judgments and metrics: docs/perspective-omission-validation20-20261110/
- Perspective catalog and profiles: docs/perspective-panels-full112-20261109/stage4/
- Original control experiment: docs/perspective-selector-ablation-20261114/
- Original prompt texts: prompts/; representative exact requests: docs/perspective-omission-validation20-20261110/planned-requests/
- Model configuration: config/models.json; original protocol and requirements files retained. Some original scripts reference prior-stage artifacts not yet included. Dependencies listed in original requirements are preserved, not a verified fresh-install lockfile.

## Models and scoring
BAAI/bge-m3, 1024 dimensions; OpenAI gpt-5.4 (recorded response gpt-5.4-2026-03-05), Claude claude-sonnet-5-5, Gemini gemini-3.1-pro-preview, DeepSeek deepseek-v4-pro (requested model IDs). Scores 0–3; grades >=2 are useful. Question-level macro mean over all 20 questions; empty relevant sets have recall and F1 of zero for common-denominator paper results. Live model calls can vary and cost money; never use another researcher's credentials.

## Security and outstanding items
Actual environment files, private keys, API logs and Actions workflows are excluded from the curated tree. .env.example contains only empty values. Copied text was scanned for common credential/email patterns, not a guarantee that the original repository history or Actions logs are free of credentials. No third-party full text is intentionally included; source attribution and redistribution rights require final review.
See REPRODUCTION_STATUS.json and prompts/SCAN_STATUS.json. Original Claude/Gemini/DeepSeek judgments were stored separately in encrypted artifacts; they have not been imported here. Full frozen request inventory, vectors, prior-stage dependencies and end-to-end verification are outstanding. This is an initial release, not complete reproduction.
