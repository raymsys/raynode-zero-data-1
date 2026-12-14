"""RAYNODE-ZERO-1 · Python 3.10+ · RVB1 단일 기록 또는 일별 ZIP 읽기."""
import argparse
import csv
import gzip
import io
import json
from pathlib import Path
import struct
import zipfile

FIELDS = ("capture/displacementMm", "capture/wrappedPhaseRad",
          "capture/phaseContinuity/phaseRad")
LIMIT = 64 * 1024 * 1024


def decode(member):
    """gzip 바이트 → 메타데이터와 Float64 파형을 복원한 dict."""
    with gzip.GzipFile(fileobj=io.BytesIO(member)) as stream:
        raw = stream.read(LIMIT + 1)
    if not 8 <= len(raw) <= LIMIT or raw[:4] != b"RVB1":
        raise ValueError("RVB1 헤더 또는 크기 오류")
    offset = 8 + struct.unpack_from("<I", raw, 4)[0]
    if offset > len(raw):
        raise ValueError("메타데이터 길이 오류")
    record, shapes = json.loads(raw[8:offset].decode("utf-8"))

    def read(shape):
        nonlocal offset
        if isinstance(shape, list):
            return [read(s) for s in shape]
        if type(shape) is not int or shape != 0 or offset + 8 > len(raw):
            raise ValueError("파형 길이 또는 구조 오류")
        word, = struct.unpack_from("<Q", raw, offset)
        offset += 8
        if word == 0x7ff8000000000000:
            return None
        return struct.unpack_from("<d", raw, offset - 8)[0]

    for key in FIELDS:
        if key in shapes:
            *fields, name = key.split("/")
            parent = record
            for field in fields:
                parent = parent[field]
            if name in parent:
                raise ValueError("중복 파형 필드")
            parent[name] = read(shapes.pop(key))
    if shapes or offset != len(raw):
        raise ValueError("해석하지 못한 파형 또는 남은 바이트")
    return record


def records(path):
    """한 번에 한 구간씩 복원. 디스크에 압축 해제하지 않음."""
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            for item in sorted(archive.infolist(), key=lambda x: x.filename):
                if item.filename.endswith(".rvb.gz"):
                    if item.file_size > LIMIT:
                        raise ValueError("기록 크기 초과")
                    yield decode(archive.read(item))
    else:
        if Path(path).stat().st_size > LIMIT:
            raise ValueError("기록 크기 초과")
        yield decode(Path(path).read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--csv", type=Path, help="채널 1 상대 변위를 새 CSV 파일로 저장")
    args = parser.parse_args()
    out = args.csv.open("x", newline="", encoding="utf-8") if args.csv else None
    try:
        if out:
            writer = csv.writer(out)
            writer.writerow(["record_id", "created_at_utc", "sample", "t_s", "ch1_mm"])
        for r in records(args.input):
            c = r.get("capture") or {}
            hz = c.get("measuredSampleRateHz")
            ch1 = (c.get("displacementMm") or [[]])[0]
            print(r["record_id"], r["created_at"], r["status"], hz, len(ch1))
            if out and r["status"] == "ok" and hz and hz > 0:
                for i, value in enumerate(ch1):
                    writer.writerow([r["record_id"], r["created_at"], i, i / hz, value])
    finally:
        if out:
            out.close()


if __name__ == "__main__":
    main()
