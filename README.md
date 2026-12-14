# Raynode 1 진동 측정 데이터

Raspberry Pi 4와 IWR6843AOP로 수집한 진동 파형입니다. 이 저장소의 데이터는 공개됩니다.

- `data/YYYY/MM/raynode-2026-1_YYYY-MM-DD.zip`에 한국 시간 기준으로 마감한 하루의 데이터를 보관합니다.
- 첫 기동 시험에서 얻은 정상 구간 6개는 별도의 `_commissioning.zip`에 담았습니다.
- 매분 약 1초 동안 얻은 5,010개 표본을 한 구간으로 저장합니다. 기동과 정지에는 추가 시간이 걸립니다. 구간 사이의 공백을 연속 파형으로 해석하지 마세요.
- `status=ok`는 수집 품질 검사를 통과했음을 뜻합니다. 절대 변위 정확도는 기준 장비로 교정하지 않았습니다. 오류 기록은 `status=error`로 구분합니다.
- ZIP은 Git LFS로 저장합니다. 웹에서 ZIP을 다운로드하거나 Git LFS를 설치한 뒤 해당 경로만 선택해 내려받을 수 있습니다.
- 날짜별 ZIP 안의 `.rvb.gz` 한 개가 기록 하나입니다. gzip을 해제하면 `RVB1`, 메타데이터 크기(uint32, little endian), UTF-8 JSON 배열 `[record, shapes]`, Float64 파형이 이어집니다. `created_at`은 UTC 기준 수집 작업 시작 시각입니다. 센서 표본 시간은 캡처에 따로 보존됩니다.
- 파형은 `capture/displacementMm`, `capture/wrappedPhaseRad`, `capture/phaseContinuity/phaseRad` 순으로 shapes에 있는 경로만 읽습니다. 배열 형태를 깊이 우선으로 순회해 각 0을 little endian Float64 한 개로 복원합니다. 비트 패턴 `0x7ff8000000000000`은 null입니다.

Python 3 표준 라이브러리로 파일별 기록 정보와 채널 1 변위를 읽을 수 있습니다.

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
