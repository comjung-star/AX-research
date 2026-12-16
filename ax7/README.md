# AX 7-3~7-7
Python 3.12.16 Linux CPU. ax7에서 실행한다. 원본 자료는 sources.json의 Git 객체만 읽는다. 기준 저장소에 두 참조 분기 객체가 있어야 한다. Git 객체가 없다면 각 ref/path의 원본 바이트를 ../raw/ 아래 sources.json의 키 이름으로 저장한다. 모델은 ../model/에만 둔다. 결과 보존을 위해 새 작업 공간에서 재현한다.

```bash
python -m pip install torch==2.8.0+cpu --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt
python restore.py .. 
python test_eval.py -v > unit_tests.log 2>&1 && python score.py && python compare.py
```

prepare.py는 evaluation_dataset.csv를 생성한다. 입력 파일 해시는 input_manifest.json과 대조한다. score.py 재실행 시 동일 설정과 소스의 .cache7 체크섬이 일치하는 완료 평가법과 임베딩을 재사용한다. 실행 기록은 누적된다. 통합표는 integrated_results.csv, 기존 발표 수치는 llm_detail.csv, 통계는 paired_statistics.json을 참조한다. Python 최적화 모드는 사용하지 않는다.

독립 검산은 python audit.py로 실행한다. audit.json은 동일 추천 집합 문항과 통계 검산 결과다. 유형별 집계는 question_type_summary.csv, 승무패는 wins_ties_losses.csv에 있다.
