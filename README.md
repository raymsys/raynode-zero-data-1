# RAYNODE-ZERO-1

## 시험 운전

- **상태** · 정식 설치 전 시험 데이터
- **장치** · IWR6843AOP · Raspberry Pi 4 · 펌웨어 8.4-pi1
- **공개 범위** · 실측 파형, 측정 시각, 수집 품질 및 오류 기록 공개
- **수집** · 매분 정상 구간 1개 · 구간당 약 1초 · 5,010표본
- **해석** · 구간 사이 공백 유지 · 절대 변위 정확도 미교정
- **시간** · 한국 시간 기준 일별 분류 · 기록 내부 UTC 및 센서 시각 보존
- **로컬** · 당일 포함 14일 순환 보관 · 백업 실패 시에도 기간 만료분 삭제
- **GitHub** · 마감일별 ZIP을 Git LFS에 저장 · 재다운로드 후 SHA-256 및 건수 대조

## 파일

| 경로 또는 필드 | 내용 |
| --- | --- |
| [data/2026/12](data/2026/12) | 2026년 12월 시험 자료 |
| `data/YYYY/MM/RAYNODE-ZERO-1_YYYY-MM-DD.zip` | 일별 압축 파일 |
| [초기 기동 시험](data/2026/12/RAYNODE-ZERO-1_2026-12-14_commissioning.zip) | 설치 직후 및 USB 전원 재연결 후 각 3구간 |
| `.rvb.gz` | RVB1 바이너리 기록 1개 |
| `status=ok` | 수집 품질 검사 통과 |
| `status=error` | 오류 기록 · 분석 대상에서 제외 |
| `node_id` | RAYNODE-ZERO-1 · 명칭 변경 전 초기 기록은 원래 식별자 유지 |

## 브랜치 운영 계획

- **현재** · `main`에 시험 자료 적재
- **정식 설치 전** · 시험 종료 시각 확정 → 미전송 자료 검증 → 시험 브랜치에 최종 커밋 보존
- **정식 설치 후** · `main`의 데이터 목록을 정식 설치 시점부터 분리 · 과거 커밋 보존
- **전환일** · 시험 자료와 정식 자료의 날짜가 같을 경우 별도 파일로 구분

## 파형 복원

- **다운로드** · ZIP 파일 선택 후 다운로드 또는 Git LFS 사용
- **구조** · gzip 해제 → `RVB1` → 메타데이터 길이(uint32 LE) → UTF-8 JSON `[record, shapes]` → Float64 LE 파형
- **순서** · `capture/displacementMm` → `capture/wrappedPhaseRad` → `capture/phaseContinuity/phaseRad`
- **배열** · shapes에 존재하는 경로만 깊이 우선 순회 · 각 0은 표본 1개 · `0x7ff8000000000000`은 null
- **아래 예제** · Python 3 표준 라이브러리 사용 · `python3 read.py 파일명.zip`

```python
import gzip, json, struct, sys, zipfile

def restore(member):
    raw = gzip.decompress(member)
    if raw[:4] != b"RVB1":
        raise ValueError("RVB1")
    offset = 8 + struct.unpack_from("<I", raw, 4)[0]
    record, shapes = json.loads(raw[8:offset])
    def read(shape):
        nonlocal offset
        if isinstance(shape, list):
            return [read(s) for s in shape]
        word, = struct.unpack_from("<Q", raw, offset)
        offset += 8
        return None if word == 0x7ff8000000000000 else struct.unpack_from("<d", raw, offset-8)[0]
    for key in ("capture/displacementMm", "capture/wrappedPhaseRad", "capture/phaseContinuity/phaseRad"):
        if key in shapes:
            *fields, last = key.split("/")
            parent = record
            for field in fields:
                parent = parent[field]
            parent[last] = read(shapes[key])
    if offset != len(raw):
        raise ValueError("invalid length")
    return record

with zipfile.ZipFile(sys.argv[1]) as archive:
    for name in archive.namelist():
        r = restore(archive.read(name))
        c = r.get("capture") or {}
        ch1 = (c.get("displacementMm") or [[]])[0]
        print(r["created_at"], r["status"], c.get("measuredSampleRateHz"), len(ch1))
```
