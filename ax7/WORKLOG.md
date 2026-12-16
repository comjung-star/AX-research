# 작업일지 · 2026-12-16 KST
- 7-3 완료. paper-reproduction 고정 f8235552509bbd4bde2801622eb1b1d453b4c616에서 새 분기. 기존 경로 불변. Git 직접 연결 오류 후 GitHub API로 지정 파일만 받아 Git 객체 ID 및 SHA256 확인. 분할 전송은 공백 제거 후 일괄 디코딩으로 재시도. 원문 중복 게시 방지를 위해 evaluation_dataset.csv는 생성 코드와 해시로 관리.
- 관련 사례가 없는 경우의 검산 오류를 ax61/evaluation.py 기준으로 수정해 recall=0 적용. 발표값 36개 일치. B/C source_position은 파일 내 위치이며 순위 의미 없음. 단계 커밋은 git log -- ax7 참조.
- 7-4 완료. 이전 커밋 7f9033d70cd295d62262e55155eb9825ac738d26. 코드와 설정 고정. 공식 revision의 가중치와 LFS SHA256 일치. 유료 자원 미사용.
- 7-5 완료. 이전 커밋 ccdc2b0bc96cf6f63e99cdd56728ef2435082b2d. 최초 특수 토큰 처리 오류와 수정은 validation_report.md 참조. 설정 해시 유지, 9/9 통과.
- 7-6 완료. 사전검증 커밋 35d4272912a4ae7358e84cc980ee88b2a14965a5. 6,720점 모두 유한, 중복과 누락 0. 132개 입력 분할 필요 0건. 6.359초, RSS 최대 895116 KiB. TF-IDF와 Jaccard 공동 계산 시간은 첫 단계 로그에 포함.
- 7-7 완료. 7-6 커밋 09188549d79da1ef01dc45f6854c6e13db7d99d3. 7개 평가법 통합, 9개 대비와 유형별 보조 지표 저장. 6-3은 ax62 기록상 미실시, run61/recommendations.csv 및 ax63/README.md 조회 결과 404. ML·DL 재학습 및 연계표 생성 생략.
- 독립 검산 환경에 statsmodels가 없어 모든 부분집합에 대한 Bonferroni 폐쇄검정으로 Holm을 검산했다. audit.py로 180행 및 부호 조합 비트 열거 검산 통과. 7-8 해석과 7-9 확정은 수행하지 않았다.
