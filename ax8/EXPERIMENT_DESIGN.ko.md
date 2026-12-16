# 8-1 임베딩 모델 비교실험 — 사전 확정 설계
- 날짜: 2026-12-17 (KST)
- 대상: 심사위원 1-Q1 및 책임님 메모 "임베딩 모델 추가와 현재 임베딩이 왜 더좋은지 제시 필요".
- 기준: paper-reproduction 고정 commit f8235552509bbd4bde2801622eb1b1d453b4c616. 이 브랜치 이외 기존 연구 파일/브랜치 수정 금지.
- 상태: 설계 확정. 모델 다운로드, 토큰 길이 실측, 신규 검색 및 평가는 아직 수행하지 않음.

## 1. 모델 선택 및 해석 범위
기존 BAAI/bge-m3 (1024차원, 원본 동결 벡터, 원래 max_seq_length 4096)를 다국어 Sentence-BERT 계열 sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 (384차원, mean pooling, 공식 max_seq_length 128)와 비교한다. MiniLM은 7단계 비LLM 평가에서 사용한 모델로, 고정 revision e8f8c211226b894fcb81acc59f3b34ba3efd5f42와 파일 해시를 재사용한다. 2019 원 논문 체크포인트 자체가 아닌 후속 다국어 모델이다. E5는 이번 범위에서 제외한다. 모델 선택은 선행연구 연계 및 재현성/CPU 자원 조건에 따른 결정이며, 두 모델의 규모와 학습 목적이 다르므로 BGE 계열이나 SBERT 계열 전체의 우열, 선행 검색 알고리즘 전체의 우위를 입증하지 않는다.
- Reimers & Gurevych (2019): https://aclanthology.org/D19-1410/
- Reimers & Gurevych (2020): https://aclanthology.org/2020.emnlp-main.365/
- 공식 모델: https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
- BGE: https://huggingface.co/BAAI/bge-m3
- 기존 모델 지문: research/non-llm-evaluation-20261216:ax7/model_manifest.json, model.safetensors SHA256 eaa086f0ffee582aeb45b36e34cdd1fe2d6de2bef61f8a559a1bbc9bd955917b. 해당 브랜치의 manifest 원본을 읽고 모든 필수 파일 지문 대조. BGE는 config/embedding_model.json 및 rank-freeze.json 확인.

## 2. 데이터와 통제
원본 질문 20, 사례 112, PTC 336개 필드, 원문 질의 20, 관점 정의 결합 질의 80 (입력 총 436개; 중복 여부 실측), 네 관점, 49개 고유 연결 사례/53 연결, 동결된 관점 선택 결과 및 2240쌍 4종 LLM 기존 관련도 점수(8960개)를 사용한다. 신규 생성, 번역, 외부 학습, 유료 API, 재채점, 새 모델 탐색 금지. 평가 등급은 검색과 예산 확정 후 읽는다. 모든 입력의 문자열, ID, 원본 해시, 모델 revision, 의존성, 코드 버전, seed와 실행 환경을 기록한다.
기준 자료: docs/dense-bm25-candidates-2026-10-27/case_registry.json; docs/perspective-omission-validation20-20261110/{fresh-questions.json,fresh-selections.json,rankings.json,vectors.npz,rank-freeze.json}; docs/perspective-panels-full112-20261109/stage4/{catalog-expanded.json,profiles.json}; results/four_model_grades.csv; results/four_model_verification.json; scripts/replay_frozen_rankings.py, scripts/verify_four_model_metrics.py; src/ax_research/perspective_{omission,panels}.py.
7단계의 유사도 점수는 원문 질문-연결된 PTC 전체 비교였으므로 신규 검색 결과로 재사용하지 않는다.

## 3. 인코딩/검색
BGE 원본 벡터를 재사용하고 원본 리플레이로 20문항의 전체 순위, base5, 관점별 분기와 A/B/C 세트, 예산 및 4종 발표지표를 재현한다. MiniLM은 같은 원문 텍스트를 공식 mean pooling, no prefix, FP32, L2 normalization, eval/no_grad, CPU 우선으로 신규 인코딩한다. seed 20261217, CPU threads 4, batch 8(자원 부족 시 1/2/4로 변경하고 기록). 모델 파일은 작업환경 외부 캐시에만 저장; 원본·가중치·비밀정보를 새로 Git에 올리지 않는다.
128 토큰 제한은 특수 토큰 포함, truncation=False로 전수 실측하고 최대/분포/초과 ID를 보존. 모든 입력이 수용되어야 표준 인코딩 수행. 초과하면 자동 절단, 요약, 분할 또는 모델 교체 금지; 8-3을 BLOCKED로 종료하고 설계 변경을 별도 사전 승인받는다. 기존 7단계의 분할 프로토콜은 입력 구성이 달라 자동 적용하지 않는다.
기준 점수는 cos(q,problem), cos(q,task), cos(q,context)의 산술평균. 관점 점수는 기존 query_text(q,card)와 case.task의 cosine. 같은 연결 후보, 상위 5개 기준 및 관점별 상위 최대 5개, 중복 제거, 사례 ID 동점 정렬, 기존 build_variants 그대로 사용. MAIN/ADDITIONAL/NONE 고정. 원본 BGE와 신규 모델의 native A/B/C를 먼저 산출한다.

## 4. 동일 추천 수 및 보조 실험
원본 구조의 C 고유합집합 수 U_m(q)는 모델별로 달라질 수 있다. 보조 실험(native)은 각 모델의 U_m으로 원래 A/B/C를 유지한다. 주 실험(matched)은 평가 점수 접근 전 질문별 U*=max(U_BGE,U_MiniLM)을 고정한다. 각 모델의 native A/B/C에서 부족한 수만 해당 모델의 기준 검색 순위에서 미포함 사례를 채워 U*개로 만든다. 관점 사례나 base5를 제거하지 않으며, 새로운 관점 선택을 하지 않는다. 모든 조건의 질문별 동일 추천 수, 중복 없음, base5 및 관점 후보 보존을 단언한다. matched는 원 논문 그대로의 검색 규칙이 아닌 비교용 통제이며 native 원본 BGE 수치와 구분한다. 두 결과 모두 공개. 두 모델 U 및 U*, 보충 사례 및 개수, ID와 순위를 저장하고 결과에 따라 규칙 변경 금지.

## 5. 평가 및 통계
기존 평가자별 0~3점의 동결 판정을 독립적으로 적용; threshold >=2 주 분석, >=3 보조 분석. 전 20문항 macro P/R/F1 (유용 사례 없는 경우 recall/F1=0, precision은 해당 규칙대로 0), 추천 ID와 점수 대조. 모델별 A/B/C와 B-A, C-A, C-B; 모델 간 A/B/C 차이(BGE-MiniLM); 모델 간 B-A 차이의 차이(모델 의존성 탐색)와 질문별 승/패/동률 보고. 평균 계산은 반올림 전 원값, 결과는 % 및 %p 구분.
주 비교: matched BGE B minus MiniLM B, 4 평가자 각각. 질문 단위 paired bootstrap 20000회, seed 20261217, 양측 percentile 95% CI. 질문 차이 20개에 대한 양측 정확 부호반전 검정(2^20, abs sum, tolerance 1e-12), 주 비교 4개 p값에 Holm 보정(alpha .05). 95% CI는 개별 비보정임을 표시. 다른 비교는 보조 탐색으로 표기; 평가자 점수 통합 금지. 4종은 동일 데이터의 별도 판정이며 독립 표본 아님. 불확실성, 상충 결과, 음수 및 동률, 전체 결과를 보존. 결과가 유사하거나 통계적으로 차이가 확인되지 않았다고 동등성 입증이라 표현하지 않는다. 기존 20질문 재사용으로 신규 독립 시험/인간 평가 아님. 결과에 따른 모델 선택, 임계값·프롬프트·데이터·실험 기준 수정 또는 재실험 금지(기술 오류의 동일 조건 복구만 기록하여 허용).
 
## 6. 단계별 게이트 및 산출물
8-2: 별도 ax8/ 신규 코드, 환경 잠금, 단위 테스트(PTC, 정규화, 동점, 동일 U, 보존, metric, 통계, 데이터 변조 차단), 고정 입력 manifest. 기존 파일 무변경.
8-3: 원본 리플레이와 4종 지표 대조, 모델 파일 지문, 모든 토큰 길이, CPU/RAM/disk 실제 확인; 소량 추론 finite/shape/norm, 반복 추론 및 공식 encode 일치 허용오차 1e-6, mock 평가 수동 검산. 모두 PASS해야 진행. 실패시 원인과 로그 보존, 해소 불가시 BLOCKED; 무료 로컬 CPU 외 비용 발생 실행 금지.
8-4: 436개 입력 임베딩 전체 생성/검증, native 및 matched 추천 결과 산출·동결 후 평가, 전체 2240쌍 평가 라벨 검증, paired 통계, 원본 대조, 실행/검증 로그 및 결과 해시 저장. 신규 API 없음. 완료 후 별도 브랜치에 코드 및 텍스트/CSV/JSON 결과만 커밋. 8-5 해석 및 8-6 논문 수정은 수행하지 않는다.
필수 산출물: ax8/README.md, input_manifest.json, model_manifest.json, environment.lock, token_length_audit.csv, pilot_validation.json, native_rankings.json, matched_rankings.json, budget_by_question.csv, per_question_metrics.csv, summary.csv, paired_statistics.json, final_verification.json, WORKLOG.md, unit_tests.log, execution_log.json. 파일명 변경 시 매핑 기록. 벡터는 재현 가능한 해시와 보존 위치를 기록하고 Git에 대용량 가중치/개인정보/비밀정보를 올리지 않는다.
