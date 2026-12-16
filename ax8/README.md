# 8-2~8-4 임베딩 비교 재현

기준 커밋 f8235552509bbd4bde2801622eb1b1d453b4c616의 원본과 이 브랜치의 ax8을 사용한다. 확정 설계는 EXPERIMENT_DESIGN.ko.md에 있다. 결과를 덮어쓰므로 별도 복제본에서 실행한다.

1. Python 3.12.16 가상환경에서 environment.lock 첫 줄을 제외한 패키지 버전을 사용한다. torch 2.8.0+cpu는 PyTorch CPU 인덱스에서 설치한다. pip check로 의존성을 확인한다.
2. model_manifest.json의 model과 revision으로 Hugging Face 스냅샷을 Git 외부에 준비한다. files의 11개 상대경로와 SHA-256을 유지한다. 출처는 research/non-llm-evaluation-20261216의 ax7/model_manifest.json이다.
3. ax8에서 아래 명령을 실행한다. Python 최적화 옵션을 사용하지 않는다.

```bash
python -m unittest -v >unit_tests.log 2>&1 && python study.py /absolute/path/to/model && python audit.py
```

입력은 study.data()의 마지막 반환값에서 ID 순서와 원문을 복원한다. input_manifest.json은 원본 재게시 없이 ID별 UTF-8 지문을 제공한다. 같은 순서의 FP32 벡터는 실행 폴더 vectors.npy로 생성한다. Git에서 제외하며 지문은 final_verification.json에 있다. CPU 및 수치 라이브러리에 따라 마지막 자릿수가 달라질 수 있다.

native_rankings는 모델별 기준 순위, 점수, 관점 후보 점수와 선택 목록을 담는다. matched_rankings의 보충 ID와 기준 순위(1부터)는 budget_by_question의 ids_ranks에 기록한다. 사전검증은 이미 동결된 BGE 결과만 판정과 대조한다. 본실험은 두 순위 파일과 추천 수를 동결한 뒤 판정을 적용한다.

per_question_metrics는 0~1 비율, summary는 20문항 매크로 백분율이다. threshold 2가 주 기준이며 3은 보조 기준이다. paired_statistics는 F1 차이와 개별 비보정 95% 구간을 %p로 기록한다. BGE-MiniLM은 같은 조건의 모델 차이, interaction은 BGE 변화량에서 MiniLM 변화량을 뺀 값이다. 주 검정은 matched 조건 B의 평가자별 모델 차이 4개에 Holm 보정을 적용한다. 나머지는 탐색 비교이다. 평가자별 결과를 합산하지 않는다. 기존 질문 재사용이며 모델 전체 계열에 일반화하지 않는다.
