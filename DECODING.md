# RAYNODE-ZERO-1 · RVB1 디코딩 규칙

## 빠른 실행

- **준비물** · [example.py](example.py)와 [실측 ZIP](data/2026/12/RAYNODE-ZERO-1_2026-12-14_commissioning.zip)을 같은 폴더에 저장
- **환경** · Python 3.10 이상 · 외부 패키지 불필요
- **다운로드** · GitHub의 ZIP 파일에서 Download raw file 선택 · Git 복제 시 Git LFS 필요
- **실측 ZIP 검증값** · 697,039바이트 · SHA-256 `02a5ce8a89c67a17cf8f2be2a49192e0e1aa65a2cab5a06f4a3ba56882401838`
- **주의** · 파일 첫 줄이 `version https://git-lfs.github.com/spec/v1`이면 LFS 포인터 · 실제 ZIP 다운로드 필요

```bash
python3 example.py RAYNODE-ZERO-1_2026-12-14_commissioning.zip
python3 example.py RAYNODE-ZERO-1_2026-12-14_commissioning.zip --csv ch1.csv
```

- **출력 순서** · 기록 ID, UTC 시각, 상태, 실측 표본율(S/s), 채널 1 표본 수
- **기대 결과** · 정상 6구간 × 5,010표본 · CSV 헤더 제외 30,060행
- **단일 파일** · 압축을 푼 경우 `python3 example.py 202612142310-seed3.rvb.gz`
- **CSV** · 기존 파일 덮어쓰기 방지 · 오류 구간 제외 · 결측값은 빈칸

## 파일 구조

- **바깥 ZIP** · 한국 시간 기준 일별 기록 묶음 · 파일명 끝의 `_commissioning`은 초기 기동 시험
- **내부 파일** · `<record_id>.rvb.gz` 한 개당 한 구간 · gzip 해제 후 아래 순서로 해석

| 시작 위치 | 바이트 수 | 형식 | 내용 |
| --- | ---: | --- | --- |
| 0 | 4 | ASCII | `RVB1` |
| 4 | 4 | uint32 LE | 메타데이터의 UTF-8 바이트 수 N |
| 8 | N | UTF-8 JSON | 배열 `[record, shapes]` |
| 8 + N | 표본 슬롯 수 × 8 | IEEE 754 Float64 LE | 파형 표본 |

## 파형 복원 순서

1. `capture/displacementMm` · 상대 변위 · mm
2. `capture/wrappedPhaseRad` · 래핑된 위상 · rad
3. `capture/phaseContinuity/phaseRad` · 연속 위상 · rad

- **경로 선택** · `shapes`에 있는 경로만 위 순서대로 처리 · JSON 키 순서와 무관
- **형태 복원** · 중첩 배열의 왼쪽부터 깊이 우선 순회 · 정수 0 하나당 8바이트 소비
- **결측값** · uint64 LE 비트 패턴 `0x7ff8000000000000` → JSON null → Python None
- **0과 결측 구분** · 결측을 0으로 치환하거나 삭제하지 않고 배열 위치 유지
- **원래 JSON 필드** · `shapes`에 없는 파형은 원래 필드 그대로 보존 · 별도 바이트 소비 없음
- **종료 조건** · 미처리 경로 없음 · 마지막 표본 직후 파일 끝 도달

## 측정 해석

| 필드 | 의미 |
| --- | --- |
| `node_id`, `record_id` | 노드와 구간 식별자 · 초기 시험의 구 명칭 보존 |
| `created_at` | UTC 기준 호스트 기록 시각 · 예약 수집 시작 또는 초기 시험 로그 시각 |
| `evidence.received_at` | 자동 수집 시 호스트의 정상 구간 수신 완료 시각 |
| `status`, `error` | 정상 또는 오류 · 오류 시 capture가 null일 수 있음 |
| `capture.measuredSampleRateHz` | 센서 시각으로 계산한 구간별 실측 표본율 |
| `capture.blockTimestampsNs` | 블록별 표본 인덱스와 센서 시각(ns) · UTC와 구분 |
| `capture.displacementMm[0]` | 채널 1 상대 변위 배열 · 절대 정확도 미교정 |

- **시간축** · 예제의 `t_s = sample / measuredSampleRateHz` · 구간별 0초에서 시작하는 근사 상대 시각
- **분석** · 매분 약 1초 구간만 수집 · 구간 사이 미측정 시간을 이어 붙인 FFT 금지

## 코드에서 한 구간 읽기

```python
from example import records

for record in records("RAYNODE-ZERO-1_2026-12-14_commissioning.zip"):
    if record["status"] == "ok":
        capture = record["capture"]
        print(capture["measuredSampleRateHz"], capture["displacementMm"][0][:5])
        break
```
