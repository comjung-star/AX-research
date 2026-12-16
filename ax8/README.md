# Additional embedding-model comparison (paper Section 4.6)

This directory contains the original completed comparison code and frozen outputs. It is supplemental to, not a replacement for, the original 254-pair BGE-M3 main experiment. The 20 synthetic questions, 112 cases, four perspectives, case links and perspective assignments are fixed. The same original 8,960 relevance judgments are reused; no new API calls, training or translation.

- BGE-M3: frozen 1,024-dimensional vectors.
- Comparison: sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2, revision e8f8c211226b894fcb81acc59f3b34ba3efd5f42, 384 dimensions, mean pooling, normalized FP32 CPU vectors. Model file fingerprints are in model_manifest.json. This is a multilingual Sentence-BERT-family checkpoint, not the original 2019 checkpoint.
- 436 distinct texts; original run checked all token lengths (maximum 128, no overflow).
- Native: original retrieval algorithm. Matched: each question's larger native recommendation budget across the two embeddings; fill from the respective baseline ranking while preserving original results and Base5. The matched total is 260 pairs per model and condition. Native and matched metrics are reported separately.
- Macro precision, recall and F1 use all 20 questions; relevance >=2 is primary and >=3 is sensitivity analysis. The primary four comparisons are matched BGE B minus MiniLM B, paired by question, exact two-sided sign-flip tests with Holm correction. Paired 20,000-draw percentile bootstrap CIs (seed 20261217) are individual and unadjusted. Other comparisons are exploratory.
- The primary comparison did not establish a significant embedding-model difference; both models showed positive mean B−A differences in all four evaluators at the primary threshold. No claim of equivalence, superiority of a model family, independent new test set, human assessment, or isolated selector effect follows.

See summary.csv, paired_statistics.json, native_rankings.json, matched_rankings.json, per_question_metrics.csv, budget_by_question.csv and final_verification.json for the full results. Code and environment lock are preserved; the model weights are not distributed.

## Reproduction

From the repository root, use a separate CPU Python environment matching ax8/environment.lock. Obtain the MiniLM checkpoint at the recorded revision, verify all required local files using model_manifest.json, and follow the CLI in study.py. No paid API is required. Existing BGE vectors and original grades are in the root reproduction dataset. To inspect CLI and independently check saved artifacts, read study.py and audit.py before running. Original saved outputs should be preserved; run regeneration in a working copy. New numerical environments can differ in floating-point details.

References: https://doi.org/10.18653/v1/2024.findings-acl.137 ; https://doi.org/10.18653/v1/2020.emnlp-main.365 ; https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 .

The files were copied from the completed experiment into this curated branch without model weights, internal review memos or API credentials. This is a selective data-and-code release, not a complete historical credential audit.
