# 기업 AX 사례 추천 ML·DL 비교실험 최종 설계서 v1.0
작성일: 2026-12-14 | 상태: 설계 확정, 구현·사전 검증·실행 대기

## 1. 목적과 연구 질문
기존 논문(문장 임베딩과 업무 기능 관점 선택을 활용한 기업 AX 전환 사례 추천 방법 연구)의 심사 보완을 위해, 업무 관점 선택을 적용한 제안 방법과 외부 데이터로 학습한 순위화 모델을 동일 추천 수와 관련도 기준에서 비교한다. 질문: 기존 C가 외부 약지도 학습 ML 및 DL과 비교해 더 유용한 사례를 추천하는가? 결과 방향은 사전 가정하지 않는다. 통계 모델 단독 비교는 이전 결정에 따라 보류한다(로지스틱 회귀는 여기서 학습형 분류기 역할).

## 2. 자료 고정
- 외부 학습 v1.0: 커밋 faa7323561aed54812016d5b367baa2c1259a566, EU PSTW 352 사례, 학습 602쌍(301/301), 검증 102쌍(51/51). KDATA 25건 격리, 사용 금지. 약지도 1은 동일 원천의 분리 문장, 0은 분류가 다른 어휘 유사도 맞춤 대조쌍으로 실제 무관련 정답이 아니다. 영문 공공기관 중심, 한국어·기업 도메인 부족, 원문 작성에 LLM 사용 여부 및 의미/언어 간 중복 미확정. 새로운 번역·LLM 학습문장·LLM 라벨 없음. 기존 v0 pilot은 별도 민감도 실험만 허용.
- 기존 평가: paper-reproduction 커밋 f8235552509bbd4bde2801622eb1b1d453b4c616. VQ001~020, P/T/C 112개, 2,240쌍, 4개 평가자 등급 총 8,960개. OpenAI 주평가, Claude/Gemini/DeepSeek 별도 민감도. 기존 데이터와 결과 변경 없음. 질문 유형 12/4/4. 기존 20문항은 원래 방법의 검증에 사용된 자료이며 신규 미접촉 최종시험이 아님. Test15는 접근 금지.
- A/B/C 세트와 U를 고정: A=기준 PTC top-U, B=기본5+MAIN 관점+필요시 기본순위 보충, C=기본5+MAIN+ADDITIONAL 합집합, U는 C의 고유 사례 수. 검증 결과 20문항, 사례112, 2240 등급 행, 4평가자, 세 조건별 동일 U, 총 254개 추천(평균12.7) 일치. 문항별 U: {"VQ001":18,"VQ002":18,"VQ003":13,"VQ004":12,"VQ005":11,"VQ006":11,"VQ007":12,"VQ008":13,"VQ009":12,"VQ010":13,"VQ011":14,"VQ012":16,"VQ013":19,"VQ014":16,"VQ015":18,"VQ016":18,"VQ017":5,"VQ018":5,"VQ019":5,"VQ020":5}.

## 3. 비교 모델 확정
| 조건 | 방법 | 학습 |
|---|---|---|
| A | 기존 PTC 임베딩 기반 검색 | 기존 결과 재현 |
| B | 기존 직접 관련 관점 결합 | 기존 결과 재현 |
| C | 기존 탐색적 관점 포함 제안 모델 | 기존 결과 재현 |
| ML-LR | BGE-M3 고정 문장 벡터 + L2 Logistic Regression | 외부 602쌍 |
| DL-ZERO | GTE multilingual reranker 사전학습 그대로 | 추가학습 없음 |
| DL-FT | 동일 GTE cross-encoder 추가학습 | 외부 602쌍 |

ML-LR 선정 이유: 소량 약지도 데이터에서 정규화된 단순 학습형 기준을 제공하며, 기존 임베딩을 공유해 분류기 효과를 비교할 수 있다. BGE-M3는 딥러닝 기반 사전학습 인코더이나 가중치 고정, 학습되는 부분은 전통적 ML 분류기임을 명시한다. DL은 질의와 사례를 함께 입력하여 직접 관련도 점수를 생성하는 다국어 cross-encoder. GTE는 공개 가중치/Apache-2.0/다국어(모델 카드 75개 언어), 한국어 평가에 번역이 필요하지 않다. DL-ZERO 추가 이유: 외부 약지도 파인튜닝 자체가 도움이 되는지, 기존 사전학습 성능을 훼손하는지 분리 확인. 서로 다른 사전학습 모델이므로 ML과 DL 차이를 순수 아키텍처 효과라고 주장하지 않는다.

## 4. 입력과 학습
원문 그대로: 질의=원문, 학습 사례=분리된 원천 case_text, 평가 사례=기존 Problem + Task + Context를 줄바꿈 연결. 사례 ID, 출처, 관점, 정답은 특징으로 넣지 않는다. NFC와 줄바꿈만 정규화. 두 모델에 동일한 텍스트 제공: 모델별 tokenizer 특수토큰 포함 512 토큰 한도에 맞는 공통 사례 prefix를 사용하고 질문 보존. 초과/절단 건수 및 길이를 기록한다. 기존 A/B/C 입력은 수정하지 않으므로 새로운 모델 간 동일 입력과 기존 방법의 원형 유지가 구분된다.
ML: BGE-M3 원래 모델 fingerprint 확인(config/embedding_model.json), 1024차원 정규화. 특징 [cos, |q-d|, q*d] 2049차원. StandardScaler는 학습 subset에서만 fit. L2 LR C=0.001/0.01/0.1/1, lbfgs, max_iter=2000. sklearn 1.6.1. 
DL: Alibaba-NLP/gte-multilingual-reranker-base revision 9ba3cad4568fc0c9299265c963d1eb11df23840d, native Transformers 5.18.0, trust_remote_code=False, safetensors; 1 logit, BCEWithLogitsLoss, AdamW, lr {5e-6,1e-5,2e-5}, 1~3 epoch checkpoints, weight decay .01, warmup 10%, grad clip1, microbatch4 x accum4 (effective16), seeds42/43/44. GPU 우선, FP32 기준. 실행 전 실제 라이브러리/모델 로드, 해시/환경 lock 및 짧은 스모크 테스트. 실패 시 모델을 몰래 교체하거나 돈을 지출하지 말고 중지 및 기록.
선정: 전체 train 602로 학습, validation 102에서 각 질의의 양성 점수가 대조 음성보다 높은 비율(동점 0.5) 최대. LR 동률은 작은 C, DL은 3 seed 평균으로 설정 비교 후 동률은 적은 epoch, 작은 LR. 기존 평가 등급 및 성능은 학습·설정 선택 코드에 제공 금지. DL seed 3개 모두 평가하고 평균 및 각 seed 결과를 보고. 최종 설정/체크포인트 해시 고정 후 평가만 수행.

## 5. 학습량 적정성 검토(5-2)
현재 602쌍으로 충분하다는 결론은 내릴 수 없다. query_group 기준 25%,50%,75%,100% 중첩 부분집합, seed42/43/44, 동일 validation으로 학습곡선 작성. 실제 사용 질의·사례·쌍 수 기록. 각 질의 두 쌍 유지; 음성 대상은 원래 train 그룹 안에서만 허용. 설정은 전체 학습 검증에서 선정한 값으로 고정, 크기별 재튜닝 금지. pair accuracy, ROC-AUC, BCE, train-validation gap과 seed 표준편차 보고. 75→100% 검증 향상이 5%p 초과, seed SD 5%p 초과, 또는 full pair accuracy <=0.5이면 부족/불안정 표시; 그 외에도 약지도 검증에 한정된 안정성, 실제 기업 데이터 대표성을 입증하지 않음. 어휘 지름길 진단: 최종 v1 validation 단어 유사도 AUC가 약 0.851이므로 남은 편향 명시. 이전 704쌍은 동일 설정으로 별도 민감도 실험 가능(주결과와 분리, 결과 보고 후 선택 금지).

## 6. 평가 공정성(5-6)
새 ML/DL 모델은 각 질문에 112개 전체 점수를 생성(후보 제한 없음). 점수 내림차순, 동점 case_id 오름차순, 고정 U만 선택. 질문·사례·정답·U·평가 계산 공통. A/B/C는 재현 코드로 기존 세트 일치 검증. C의 관점 합집합은 기존 방식 그대로 유지, 통합 순위가 없으므로 임의 정렬하지 않는다. 계산량/시간은 환경·배치·캐시 구분해 별도 기록; 동등 계산예산이라고 주장하지 않음. 주평가는 추천 세트의 유용성 비교이며 모델 구조만의 통제 실험이 아니다.

## 7. 지표 및 해석(5-7)
등급 0~3, 2 이상 관련. 각 질문 P=적중/U, R=적중/전체 관련, F1=2*적중/(U+전체 관련). 20질문 macro 평균, 관련사례 없는 질문 포함 0 처리 및 별도 수량 보고. 주지표 OpenAI macro F1; 보조 P/R, 유형별, 문항별 승/무/패, 적중 수 변화. 순위 지표 nDCG@U는 순위가 있는 A 및 ML/DL만(등급 gain=2^grade-1, IDCG=0이면 0), B/C 비교 표에 N/A. Claude/Gemini/DeepSeek는 각자 별도 계산, 단순 4종 합의가 독립 인간 정답은 아님.
주대조 C-ML-LR, C-DL-FT (DL 3 seed 문항별 F1 평균 사용). 질문 단위 paired bootstrap 20,000회, seed20261214, 95% CI. 두 대조 paired sign-flip 양측 검정(2^20 부호 조합, 절대 평균차 이상 비율) Holm 보정. 95% CI 하한>0 및 보정 p<.05일 때 해당 비교에서만 긍정적인 근거, 아니면 우수성 주장 금지. 나머지는 기술적 분석. 원래 20질문이 이미 사용됐고 현재 학습 도메인이 다르므로 일반화/인과 과장 금지. 양/음/무차이 결과 모두 보고.

## 8. 실행 순서와 중단 기준
1. WORK: 저장된 설계와 JSON 설정을 그대로 구현. 데이터 로더, ML/DL 학습·추론, 결과 평가 프로그램과 단위 테스트 작성. 평가 입력/등급 접근 단계 분리. GitHub 별도 실험 브랜치/코드로 관리; 기존 연구 브랜치와 공개 재현 브랜치 수정 금지.
2. WORK/GitHub Actions: 입력 blob/수량·U·분리 검증, 기존 재현 명령, GTE native load 및 BGE fingerprint, 샘플 추론·학습, 점수 정렬과 평가 수식 단위 검증. 환경 lock, 비용 확인. CPU Actions는 ML/검증 우선, DL 학습 GPU 실행 환경 확인 후 진행; GPU 미확보 시 DL 실행 대기(유료 GPU 자동 결제 금지).
3. GitHub Actions 또는 승인된 GPU 실행 환경: 외부 train/validation으로 학습량 평가·설정 고정·체크포인트 기록. 이후 읽기 전용 기존 20x112 입력으로 전수 추론. 결과와 실패 모두 기록. 동일 설정 기술적 재시도 1회 허용; 무응답/누락/NaN/ID 오류 시 완결된 결과로 보고하지 않음. 테스트를 보고 재학습 금지.
4. CHAT: 기존 논문 결과와 같은 표 양식으로 비교 결과, 신뢰구간, 실패 사례 및 학습량 한계 분석.
5. CHAT/WORK: 논문·심사 답변서 반영(결과 확인 후, 수정 전후 기록).

## 9. 산출물 및 완료 조건
experiment_config.json, 환경 lock, 입력/모델 해시, 선택 기록, 학습곡선, 체크포인트 manifest, 2240쌍별 점수(모델 및 seed 별), top-U 추천, 문항별/평가자별 지표, 요약 표, CI/p값, 실패 기록과 실행 로그. 기존 결과 검산 및 모든 수량 검증 후에만 실험 완료. 본 설계 완료는 학습·실험 완료나 기업 대표성 확정을 뜻하지 않는다. 독립 관련성/의미 중복 검증 미해결 및 한국어 기업 데이터 부족은 연구 범위 제한으로 유지한다. 추가 데이터가 확보되면 기존 v1을 덮어쓰지 말고 별도 새 프로토콜로 비교한다.

## 10. 참고 근거
- 기존 재현 브랜치 README, protocol.json, scripts/replay_frozen_rankings.py, scripts/verify_four_model_metrics.py, results/four_model_paper_summary.csv (커밋 f8235552509bbd4bde2801622eb1b1d453b4c616).
- Zhang et al. (2024), mGTE: Generalized Long-Context Text Representation and Reranking Models for Multilingual Text Retrieval, EMNLP Industry Track, https://arxiv.org/abs/2407.19669 .
- GTE model card https://huggingface.co/Alibaba-NLP/gte-multilingual-reranker-base ; native revision https://huggingface.co/Alibaba-NLP/gte-multilingual-reranker-base/commit/9ba3cad4568fc0c9299265c963d1eb11df23840d .
- scikit-learn LogisticRegression https://scikit-learn.org/1.6/modules/generated/sklearn.linear_model.LogisticRegression.html ; cross-encoder BCE https://sbert.net/docs/package_reference/cross_encoder/losses.html .
