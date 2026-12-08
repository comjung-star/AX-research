# Enterprise AX case recommendation — paper reproduction

Reproduction materials for “Enterprise AX Case Recommendation Using Sentence Embeddings and Business Function Perspective Selection.”

## Quick start — frozen evaluation, no API keys required

Python 3.11+ (standard library only). From this branch's root:

```sh
python scripts/verify_frozen_metrics.py
python scripts/verify_four_model_metrics.py
```

The first command checks the six OpenAI conditions. The second recomputes precision, recall and F1 for all six conditions and four evaluator models, paired-question bootstrap contrasts, binary agreement and Cohen's kappa. The CSV contains the original 8,960 grades across 2,240 question–case pairs. All four models' metrics and binary agreement were independently recomputed from the published frozen data during packaging. The Python scripts have not been executed in a fresh checkout in the current environment.

Original control experiment (Node.js 18+, no additional packages):

```sh
node scripts/perspective_selector_ablation_20261114.mjs
```

This regenerates the original OpenAI control results from the frozen input JSON.

## Files

- 112 structured cases: docs/dense-bm25-candidates-2026-10-27/case_registry.json
- 84 source URLs: docs/core-preserved-e-validation-2026-11-07/source_registry.json
- 20 synthetic questions, original rankings, selections, OpenAI grades and evaluation protocol: docs/perspective-omission-validation20-20261110/
- Four perspectives and case associations: docs/perspective-panels-full112-20261109/stage4/
- Original control experiment: docs/perspective-selector-ablation-20261114/
- **Four-model original grades:** results/four_model_grades.csv
- Recomputed results: results/four_model_paper_summary.csv and results/four_model_verification.json
- Actual prompt texts and representative frozen requests: prompts/ and docs/perspective-omission-validation20-20261110/planned-requests/
- Model settings: config/models.json
- Original source implementations: scripts/, src/
- Verification scope and limitations: REPRODUCTION_STATUS.json

## Evaluation

Embedding model BAAI/bge-m3 (1024 dimensions). Requested evaluator IDs: gpt-5.4 (recorded response gpt-5.4-2026-03-05), claude-sonnet-5-5, gemini-3.1-pro-preview, deepseek-v4-pro. Relevance grades 0–3; grade >=2 is useful. Macro scores include all 20 questions, including zero-relevance queries (recall/F1 zero). Fresh model requests may differ from archived grades. The three additional judges' grades were recovered from 242 archived encrypted ZIPs; 240 valid batches were verified and two failed attempts excluded. No substitute grades were generated.

## Full pipeline and security

This branch supports frozen-result recalculation. Full fresh embedding/selection/API evaluation has **not** been verified from a clean checkout. Representative exact request files are included (four question authoring, one selection and one judging); other original request files, embedding vectors and earlier dependencies are preserved in the already-public original research commit `b44aa11569da8b1c11b11532d8a2db69c59f76d7`. Some original scripts refer to those prior-stage inputs. Do not treat the original requirements as a verified clean-install environment. Live API reruns may incur costs; use your own keys through environment variables. Only blank .env.example is included. No actual keys, private decryption key, raw API logs or Actions workflows are included in the curated tree. A pattern scan is not a complete repository history or Actions-log audit. Confirm third-party redistribution rights and anonymous-review requirements before formal submission.

Original source tree: https://github.com/comjung-star/AX-research/tree/b44aa11569da8b1c11b11532d8a2db69c59f76d7
