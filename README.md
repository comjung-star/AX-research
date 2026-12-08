# Enterprise AX case recommendation — paper reproduction

Initial curated draft. Contains the 112 structured cases, 20 synthetic questions, 84 source URLs, four-perspective catalog, frozen recommendations, 2,240 OpenAI judgments and original control-experiment script and results. See REPRODUCTION_STATUS.json for the outstanding work.

## Offline replay (no API keys)
Node.js 18+: `node scripts/perspective_selector_ablation_20261114.mjs` from repository root. This regenerates the control results from frozen data. Expected OpenAI mean F1: A 31.07%, B 36.21%, C 37.26%, POOL 36.08%, SELECTED 36.28%, RANDOM 32.80%. This branch checkout has not yet been executed.

## Security
Use your own API keys as environment variables. No actual .env, private keys, raw logs or workflows included. Copied text was scanned for common credential patterns; this is not a full history audit. Do not redistribute third-party full text without permission. The branch is not a complete four-model reproduction yet.
