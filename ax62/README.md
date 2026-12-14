# 6-2 사전 검증 기록 · 2026-12-15 KST

**부분 통과. 전체 실험 자원 미확보로 6-3 및 6-4 미실시.** 6-1 기준 커밋 09be8927c7903b5aba6e097b821129b85a848e6b. 기존 연구 파일은 수정하지 않았다. inputs.json은 수정 전 지정 커밋과 로컬 파일 34개의 Git 객체 대조 기록이다.

|검증|결과|근거|
|---|---|---|
|기본 단위 테스트|수정 전후 각각 32/32|tests.log, tests_after.log|
|확정 자료|학습 602쌍, 검증 102쌍, 격리 25개 제외, 평가 20×112×4|inputs.json, tests.log|
|기존 결과|고정 BGE 벡터와 원래 코드로 20문항 순위 및 각 254개 재현, 평가자별 36개 수치 반올림 일치|replay.log, baseline_recheck.csv|
|분리 및 통계|ID·정규화 문자열 일치 없음, 동결 누락·변조 차단, 실패 기록, 모의 수치로 통계 검산|audit.log, gates.log|
|환경|Python 3.12.16, torch 2.9.1+cpu, Transformers 5.18.0, pip check 통과|cpu.lock, pilot/environment.lock|
|실제 가중치|BGE 10개 SHA256, GTE 고정 revision의 5개 파일 검증과 오프라인 실행 성공|pilot/bge.json, pilot/gte.json, pilot/smoke.json|
|공통 입력|실제 2072토큰 쌍에서 질문을 보존하고 최장 공통 접두부 확인, GTE 512 및 BGE 사례 478토큰|pilot/boundary.json|
|ML|1024차원 정규화 벡터, 2049개 특징, 캐시 및 저장 전후 점수 일치|pilot/ml_pilot.json|
|DL|기본 추론과 역전파, 4행씩 4회 누적 후 마지막 2행 별도 처리, 저장 전후 최대 차이 2.38×10⁻⁷|pilot/dl_pilot.json|
|실험 자원|WORK GPU 장치 0개, 전체 가중치 공간 부족|pilot/resources.json|

## 해석 범위와 작업일지

검증용 9개 질문의 18쌍과 validation 앞 2쌍만 모델 점검에 사용했다. 학습 질문은 메모리를 고려한 고정 인덱스이고 검증용 후보 선택에 사용하지 않았다. 첫 C 0.001, 첫 학습률 0.000005, 첫 시드 42, 1 epoch로 동작만 확인했다. 한국어는 설계서 제목을 별도 추론해 유한값을 확인했으며 학습에는 사용하지 않았다. ML 19.65초, DL 26.58초는 준비 이후 해당 점검 구간이며 전체 시간 예측에 사용할 수 없다. 평가 등급은 원 논문 검산에서만 사용했다. pilot 하위의 점수는 학습 동작 확인용이며 실험 성능으로 인용하지 않는다. 모의 통계 결과도 논문에 사용하지 않는다.

실패 내역은 incidents.json에 남겼다. 최초 DL 프로세스가 종료 코드 137로 강제 종료돼 내부 로그가 완성되지 않았다. 가상환경을 메모리 디스크에서 옮기고 CPU 점검에서 AdamW의 두 FP32 상태 배열을 로컬 파일에 연결했다. 모델과 최적화 조건은 유지했다. ax61/models.py의 train_dl에 18행 이하 한 epoch만 가능한 CPU 경로를 추가했다. 기본값과 전체 학습 CLI는 계속 CUDA 전용이다. GPU 환경에서는 CPU용 파일 연결을 하지 않는다.

## 재현 방법

저장소 루트에서 ax61/README.md의 선별 경로와 고정 커밋으로 paper를 준비한다. 재현에는 src/ax_research 아래 __init__, perspective_boundary, perspective_omission, perspective_panels 네 모듈만 필요하다. Python 3.12.16 독립 환경에 torch 2.9.1+cpu를 공식 CPU 인덱스로 먼저 설치하고 python -m pip install -r ax62/cpu.lock 및 python -m pip check를 실행한다. GitHub Actions는 해당 커밋의 수동 실행 기록 0건이고 CPU 전용이다. 이 작업은 WORK에서 실행했다.

```bash
set -e
python -m unittest discover -s ax61 -v
python paper/scripts/replay_frozen_rankings.py
PYTHONPATH=ax61 python ax62/audit.py
PYTHONPATH=ax61 python ax62/gates.py
mkdir pilot-work && cd pilot-work
export PYTHONPATH=../ax61 OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 TOKENIZERS_PARALLELISM=false
python ../ax61/run.py download --paper ../paper
export HF_HUB_OFFLINE=1
python ../ax62/pilot.py ml cpu
python ../ax62/pilot.py dl cpu
python ../ax62/boundary.py
python ../ax61/run.py smoke --device cpu
python ../ax62/resources.py
```

이번 원본 모델은 Hugging Face 저장소에서 각 JSON에 기재한 revision을 직접 내려받아 BGE는 원 논문 지문, GTE는 원격 LFS SHA256 또는 Git blob으로 대조했다. 위 download 명령은 같은 검증을 위한 프로그램 경로이며 이번 실행은 별도 전송 경로를 사용했다. 재현 전 해시를 대조한다. 임시 scratch62/run61 내 pilot.joblib 및 pilot_gte는 검증용으로만 생성했다. 승인된 장기 가중치 저장소가 없어 Git에 올리지 않고 해시와 재현 명령을 보존했다. 사전 검증 디렉터리를 이후 전체 학습에서 재사용하지 않는다.

## 남은 조건

- 승인된 CUDA 환경에서 별도의 새 경로로 설치·잠금·GPU 메모리 및 CUDA 소량 검증을 완료한다. 현재 CPU 잠금을 GPU 환경에 복사하지 않는다.
- 실측 FP32 가중치 한 벌 1,223,854,764바이트 기준 후보 27벌과 선택 복제 3벌에 약 36.72GB가 든다. 원본 가중치와 캐시를 더해 최소 50GB 여유 공간을 권장한다. 현재 남은 약 14.33GB로는 부족하다. 저장 위치와 비용 승인을 확인한다.
- 위 조건이 충족되면 6-3에서 전체 학습·학습곡선·동결·평가를 진행하고 검증 후 6-4에서 분석한다. 유료 GPU, API 사용 및 신규 판정은 없었다.

## 논문 반영 범위

기존 A/B/C 재현성과 지표 일치 사실만 기술 가능하다. ML·DL 대비 우위, 학습량 충분성, 외부 학습 효과와 유의성 주장은 보류한다. 기존 20문항은 과거 사용 자료이며 4개 LLM 등급은 인간 정답이 아니다. 영문 공공 사례 중심의 약지도 데이터는 한국어와 기업 AX 대표성이 부족하다. 어휘 편향, 거짓 음성 가능성, 원천 자료의 AI 작성 여부 및 언어 간 의미 중복도 미해결이다.
