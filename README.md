# Enterprise AX case recommendation — paper reproduction

Reproduction materials for “Enterprise AX Case Recommendation Using Sentence Embeddings and Business Function Perspective Selection.”

## Quick start — reproduce frozen research results (no API key)

Python 3.11+, Node.js 18+. From this branch's root:

```sh
python -m pip install -r requirements-reproduction.txt
python scripts/run_frozen_request.py
python scripts/replay_frozen_rankings.py
python scripts/verify_frozen_metrics.py
python scripts/verify_four_model_metrics.py
node scripts/perspective_selector_ablation_20261114.mjs
```

A clean GitHub Actions checkout passed every command: [offline reproduction run](https://github.com/comjung-star/AX-research/actions/runs/48093153142). This includes all 104 original request files and 2,240 judge input positions; original BGE-M3 vectors and ranking code for all 20 questions; the A/B/C recommendations, six evaluation conditions across four models, binary agreement and Cohen's kappa; and the original control experiment. No paid API call is required. The new replay scripts are wrappers around the original frozen inputs and original ranking implementation, not new experimental results.

## Research materials

| Material | Path |
|---|---|
| 112 P/T/C cases | docs/dense-bm25-candidates-2026-10-27/case_registry.json |
| 84 unique source URLs | docs/core-preserved-e-validation-2026-11-07/source_registry.json |
| 20 questions, selections, rankings, vectors, OpenAI judgments | docs/perspective-omission-validation20-20261110/ |
| Four perspectives and case associations | docs/perspective-panels-full112-20261109/stage4/ |
| 104 original API requests: 4 author, 20 selector, 80 judge | docs/perspective-omission-validation20-20261110/planned-requests/ |
| Prompt examples, complete request manifest | prompts/ |
| Model IDs and settings | config/models.json |
| Original 8,960 relevance grades | results/four_model_grades.csv |
| Recomputed scores and agreement | results/four_model_paper_summary.csv; results/four_model_verification.json |
| Original control code and results | scripts/perspective_selector_ablation_20261114.mjs; docs/perspective-selector-ablation-20261114/ |
| Offline replay and optional single-request API runner | scripts/replay_frozen_rankings.py; scripts/run_frozen_request.py |
| Verification scope | REPRODUCTION_STATUS.json |

## Model settings and fresh requests

BAAI/bge-m3 (1024 dimensions). Requested evaluator IDs: gpt-5.4 (recorded response gpt-5.4-2026-03-05), claude-sonnet-5-5, gemini-3.1-pro-preview, deepseek-v4-pro. Relevance grades 0–3; grade >=2 is useful. Macro scores include all 20 questions, including zero-relevance queries (recall/F1 zero). The three additional judges' grades were recovered from the original encrypted archives, not regenerated.

The optional runner reproduces the recorded API request body using your own environment credentials, one request at a time. This is an explicitly paid action, not part of the offline test. For example, after configuring your own OPENAI_API_KEY, choose an output path outside the repository:

```sh
python scripts/run_frozen_request.py --execute --provider openai --request judge_VQ001_b00.json --output ../judge_example.json
```

For Claude, Gemini, or DeepSeek use the appropriate provider option and corresponding environment variable. Question authoring and perspective selection used OpenAI. Original request files preserve prompts, schemas, and settings; model availability and provider defaults can change. New API responses and new embeddings are not expected to be bit-identical and have not been generated in this release. For optional fresh embedding generation, obtain the original BGE-M3 model files and install the original embedding dependencies in a separate environment (see requirements-v25-dev.txt). The original file SHA-256 fingerprints and encoding settings are in config/embedding_model.json. Run `python scripts/regenerate_embeddings.py --model-dir /path/to/model --output ../new_vectors.npz`. The script verifies the local model files before running and compares its output with frozen vectors; this optional path has not been executed in CI. The stage4 directory also includes the two original mapping-review records, the 448-pair decision records and source-audit data; these are assistant-assisted mapping records, not independent human ground truth. The historical research code is retained as reference; earlier-stage dependencies are in the original research commit b44aa11569da8b1c11b11532d8a2db69c59f76d7. The independent frozen replay needs only the above minimal dependencies. The bootstrap wrapper uses a documented fixed seed and may differ from original interval quantile implementation; the original saved statistics remain authoritative.

## Security and release scope

Only blank .env.example is provided. No actual API keys, private decryption key, raw API response logs, or old API-running workflows are copied into the curated tree. The offline CI workflow uses read-only repository permission and no user API keys. Historical heuristic scan is separate and does not print secret matches. It is not a guarantee of absence of credentials (compressed nested archives, unreachable history and historical Actions logs are outside scope). Source URLs are for attribution; confirm rights and anonymous review requirements before formal publication.

### Final verification record

The `verify` job passed again in [the final data-and-code checkout](https://github.com/comjung-star/AX-research/actions/runs/48094053470). The separate historical security job flagged candidate credential patterns in existing repository history; none matched in the curated HEAD tree. The overall combined run is marked failed because of these historical candidates. No candidate value or location is published. Refer to REPRODUCTION_STATUS.json for scope and limitations. This is not a complete secret audit.

## Additional embedding-model comparison (Section 4.6)

See [ax8/README.md](ax8/README.md) for the separate BGE-M3 / multilingual MiniLM experiment, frozen results, implementation and verification. The original main experiment and offline replay above remain unchanged. The new comparison uses the original 8,960 judgments, matched recommendation counts and separately reported native counts. No new paid API evaluation was performed. The additional files were screened heuristically for credential patterns; historical security limitations above still apply.
