# 7-5 검증 통과
- 고정 Git 객체 10개 및 원문 CSV 왕복 검증, 2,240쌍, 추천 762건, 발표 지표 36개 대조 통과.
- TF-IDF 직접 계산, Jaccard 집합, 한국어 NFC, 동점, 범위 오류 차단, 독립 부호 열거와 부트스트랩 검산 통과.
- 첫 실행 8/9. Fast tokenizer의 build_inputs_with_special_tokens가 토큰을 붙이지 않아 길이 검증이 중단했다. 공식 encode 결과 [0, 본문, 2]와 일치하도록 분할마다 적용하고 원문 전체의 공식 토큰열도 대조했다. 실험 조건 변경 없음.
- 재검증 9/9. 본문 한도 126, 320토큰 3구간 누락 없음. 384차원 추론 재실행 최대 차이 0, 공식 encode 대비 최대 절대차 1.024e-7 이하. CPU 4스레드. 여유 메모리 약 6.1 GiB, 저장소 약 18 GiB. 버전과 실행 기록은 environment.lock, pilot_results.json 및 execution_log.json 참조.
