# research: v0.4 검증에 쓴 스크립트

엔진(`lotto_opt/`)은 이 폴더를 쓰지 않습니다. 결과와 해석은 [docs/hit_rate_study_v04.md](../docs/hit_rate_study_v04.md)에 있습니다.
모두 저장소 맨 위 폴더에서 실행하고, `data/draws.json`(한 번이라도 `python3 cli.py run` 을 돌리면 생기는 회차 캐시)을 읽습니다.

| 스크립트 | 확인하는 것 | 걸리는 시간 |
|---|---|---|
| `predict_rules.py [모의 횟수]` | 번호 고르는 규칙 32가지가 다음 회차를 아무 번호보다 잘 맞히는가. 무작위 가짜 기록과 비교해 우연인지도 본다 | 1,000회 모의 약 2분 |
| `predict_ml.py` | 머신러닝(로지스틱 회귀, 그래디언트 부스팅)으로 다음 회차 번호를 맞힐 수 있는가 (`pip install scikit-learn` 필요) | 2~5분 |
| `shape_filter.py` | 합계·연속수·구간·AC 조건을 지킨 세트가 실제로 더 맞았는가 | 수 초 |
| `calibration.py` | 목표 분포: 직전 100회 실측(auto)과 이론값(exact) 중 어느 쪽이 다음 회차를 더 잘 맞히는가 | 약 1분 |
| `popularity.py [all.json]` | 사람들이 많이/덜 고르는 번호와 등수별 당첨자 수 (당첨금 나눠 갖기) | 수 초 |
| `compare_presets.py <세트 수> <시드들> <마지막 회차 또는 0> <out.jsonl> <설정.yaml ...>` | 설정 파일들을 같은 데이터·같은 시드로 돌려 정확한 '하나라도 5등 이상일 확률'을 비교 | 설정·시드당 약 30초 |
