# 기업 AX 추천 비교실험 6-1

설계 기준은 435f50daec988b30e0aab24698d8939399d62f94의 research/external-ml-dl-20261214/experiment_design 두 파일이다. 저장소 루트에서 Linux와 Python 3.12.16으로 실행한다. 학습 자료는 final_v1의 외부 약지도만 허용한다. paper는 아래 고정 커밋의 읽기 전용 별도 경로다. Test15는 체크아웃하거나 탐색하지 않는다.

## 개발 검증

GitHub Actions의 AX phase 6-1 CPU checks는 수동 실행 전용이다. 기본 브랜치에 워크플로가 등록되어 있어야 Actions 화면에서 실행할 수 있다. 기본 브랜치 변경이나 자동 실행은 하지 않는다. 로컬에서 paper가 없으면 다음과 같이 필요한 파일만 준비한다. Git 인증은 기존 환경을 사용한다.

```bash
git clone --filter=blob:none --no-checkout --single-branch -b paper-reproduction https://github.com/comjung-star/AX-research.git paper
git -C paper sparse-checkout init --no-cone
git -C paper sparse-checkout set --no-cone '/config/embedding_model.json' '/docs/perspective-omission-validation20-20261110/fresh-questions.json' '/docs/perspective-omission-validation20-20261110/rankings.json' '/docs/dense-bm25-candidates-2026-10-27/case_registry.json' '/results/four_model_grades.csv' '/results/four_model_paper_summary.csv'
git -C paper checkout --detach f8235552509bbd4bde2801622eb1b1d453b4c616
python -m pip install -r ax61/requirements.txt
python ax61/run.py check
python -m unittest discover -s ax61 -v
```

Frozen 테스트는 원본 파일 무결성, 추천 집합과 발표 수치 검산에 한정한다. Synthetic은 가상 숫자와 임시 파일만 쓰며 결과를 연구 성능으로 보존하지 않는다. 실행 산출물 run61과 paper, 인증정보를 커밋하지 않는다.

## 6-2 이후의 명령 안내 — 개발 단계에서 실행 금지

승인된 환경에서만 진행한다. 실행 전 무료 한도, 디스크(27개 FP32 후보 및 선택본), GPU 메모리를 확인한다. CPU 단독 점검과 GPU 실험은 서로 다른 작업 디렉터리에서 시작한다. GPU 없이 DL 학습은 중지한다. 아래 명령은 모델 저장소 접근이 가능해야 한다. CPU 전용은 torch 2.9.1 CPU 빌드를 먼저 설치하고 smoke까지 --device cpu로 사용한다. GPU는 호환되는 CUDA 빌드를 먼저 설치한다. 모든 명령은 같은 환경 잠금을 유지한다. BGE는 CPU를 사용한다.

```bash
python -m pip install -r ax61/models.txt
python -m pip check
git -C paper sparse-checkout add --no-cone '/scripts/replay_frozen_rankings.py' '/src/ax_research/*.py' '/docs/perspective-omission-validation20-20261110/vectors.npz' '/docs/perspective-omission-validation20-20261110/rank-freeze.json' '/docs/perspective-omission-validation20-20261110/fresh-selections.json' '/docs/perspective-panels-full112-20261109/stage4/catalog-expanded.json' '/docs/perspective-panels-full112-20261109/stage4/profiles.json'
(cd paper && python scripts/replay_frozen_rankings.py)
python ax61/run.py download
python ax61/run.py smoke --device cuda
```

download는 BGE의 원 논문 10개 파일 해시와 GTE의 고정 revision 및 원격 객체 해시를 확인한다. BGE는 원본에 커밋 번호가 없어 조회한 revision을 기록하며 해시가 다르면 중단한다. smoke는 외부 2행의 로컬 추론만 검증한다. 소량 역전파 검증은 6-2에서 별도 임시 경로로 진행한다. 학습 프로세스에는 paper 마운트가 필요 없다. 평가 파일을 분리 보관한다.

## 6-3 전체 실행 순서

6-2 승인 이후에만 진행한다. 각 명령의 성공을 확인하고 다음 단계로 이동한다.

```bash
set -e
python ax61/run.py ml --device cuda
python ax61/run.py dl --device cuda
python ax61/run.py curves --device cuda
python ax61/run.py evaluate --device cuda
```

ml은 LR 선택, dl은 세 시드 평균 선택, curves는 설정 고정 후 중첩 학습곡선과 체크포인트 해시 생성, evaluate는 원본 재현과 전수 점수 및 평가를 수행한다. 선택과 학습곡선 단계에는 평가 등급을 읽지 않는다. 별도 점수만 필요하면 고정 후 evaluate 대신 score-ml, zero, score-ft 중 하나를 같은 옵션으로 호출한다. 이 명령은 등급을 열지 않는다. 신뢰하는 자체 생성 체크포인트만 사용한다.

run61의 environment.lock, input_hashes.json, training_config.lock.json, checkpoint_manifest.json과 모델·벡터·설정 파일을 함께 보관한다. *_lengths.csv의 truncated 합계가 절단 건수다. *_selection.csv, validation_learning_curves.csv, diagnostic.json은 약지도 검증 전용이다. scores.csv는 신규 5개 실행의 11,200행이다. recommendations.csv에서 B/C 순위는 공란이다. per_question_metrics.csv와 summary.csv에서 DL_FT는 시드별 지표의 평균이며 승패는 각 모델에서 C를 뺀 방향이다. paired_statistics.json은 C에서 비교 모델을 뺀 방향이다. execution_log.json은 경과시간, 프로세스 최대 RSS와 CUDA 할당 피크를 기록한다. 원본 재현은 세 모델 공동 시간이며 별도 프로세스 메모리는 포함되지 않는다. cache_log.json은 캐시 재사용 확인용이다. failures.json을 보존하고 동일 조건의 기술 재시도는 한 번만 허용한다. complete.json이 없으면 전체 결과로 인용하지 않는다.

설계에 명시되지 않은 구현 세부값은 선형 warmup 후 선형 감소(3 epoch 기준, warmup step 올림), 마지막 불완전 배치의 실제 표본 수로 나눔, 시드 표본 표준편차, 백분위 신뢰구간이다. 6-2에서 검토한다. 충분성 판정은 약지도 검증에 한정한다. 영문 공공 사례 중심이며 한국어 기업 대표성, 원문 AI 작성 여부, 의미·언어 간 중복, 대조 후보의 실제 무관련성은 미확정이다. 어휘 유사도 편향(설계서 검증 AUC 약 0.851)이 남는다. 기존 20문항은 이전에 사용됐고 4개 LLM 등급은 독립 인간 정답이 아니다.
