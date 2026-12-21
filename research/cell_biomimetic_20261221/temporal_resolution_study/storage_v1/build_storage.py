"""Package oversized existing evidence bytes without changing scientific data."""

from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
import lzma
from pathlib import Path
import tarfile

BASE = Path(__file__).resolve().parent
STUDY = BASE.parent
PART_BYTES = 480 * 1024
GATE_BYTES = 500 * 1024
PLAN = [
    ("mechanism-inputs", "tar.xz", "evidence_v1/inputs_and_labels.npz"),
    ("mechanism-metrics", "gzip", "evidence_v1/per_seed_metrics.csv"),
    ("calibration-inputs", "tar.xz", "calibration_followup_v1/evidence_v1/inputs_and_labels.npz"),
    ("calibration-metrics", "gzip", "calibration_followup_v1/evidence_v1/per_seed_metrics.csv"),
    ("calibration-responses", "gzip", "calibration_followup_v1/evidence_v1/response_operators.npz"),
]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    if (BASE / "PACKAGE_MANIFEST.json").exists() or (BASE / "packs").exists():
        raise SystemExit("Refusing to replace an existing storage package.")
    original = {}
    planned = {name: pack_id for pack_id, _, name in PLAN}
    for path in sorted(STUDY.rglob("*")):
        if not path.is_file() or BASE in path.parents or path.name == "STORAGE_ZH.md":
            continue
        if path.is_symlink():
            raise RuntimeError("Only regular original files are supported: " + str(path))
        relative = path.relative_to(STUDY).as_posix()
        data = path.read_bytes()
        original[relative] = {"bytes": len(data), "sha256": sha(data), "storage": planned.get(relative, "direct")}
    oversized = {name for name, item in original.items() if item["bytes"] > GATE_BYTES}
    if oversized != set(planned):
        raise RuntimeError("Oversized-file inventory changed: " + repr(oversized))
    (BASE / "packs").mkdir()
    packages = []
    for pack_id, encoding, relative in PLAN:
        raw = (STUDY / relative).read_bytes()
        if sha(raw) != original[relative]["sha256"]:
            raise RuntimeError("Original changed while packaging: " + relative)
        if encoding == "gzip":
            compressed = gzip.compress(raw, compresslevel=9, mtime=0)
            if len(compressed) > PART_BYTES:
                raise RuntimeError("Gzip blob is larger than the declared package cap")
            suffix = ".csv.gz" if relative.endswith(".csv") else ".npz.gz"
            names = ["packs/" + pack_id + suffix]
            pieces = [compressed]
            archive_bytes = None
        else:
            buffer = io.BytesIO()
            with tarfile.open(fileobj=buffer, mode="w", format=tarfile.USTAR_FORMAT) as archive:
                info = tarfile.TarInfo(relative)
                info.size, info.mode, info.mtime = len(raw), 0o644, 0
                info.uid = info.gid = 0
                info.uname = info.gname = ""
                archive.addfile(info, io.BytesIO(raw))
            archive_data = buffer.getvalue()
            archive_bytes = len(archive_data)
            compressed = lzma.compress(archive_data, format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC64, preset=6)
            pieces = [compressed[offset:offset + PART_BYTES] for offset in range(0, len(compressed), PART_BYTES)]
            names = [f"packs/{pack_id}.tar.xz.part{index:02d}" for index in range(1, len(pieces) + 1)]
        parts = []
        for name, piece in zip(names, pieces):
            (BASE / name).write_bytes(piece)
            parts.append({"path": name, "bytes": len(piece), "sha256": sha(piece)})
        packages.append({
            "id": pack_id, "encoding": encoding, "members": [relative],
            "compressed_bytes": len(compressed), "compressed_sha256": sha(compressed),
            "archive_bytes": archive_bytes, "parts": parts,
        })
    manifest = {
        "schema": "hepta.temporal-study.lossless-storage.v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "blob_gate_bytes": GATE_BYTES, "part_cap_bytes": PART_BYTES,
        "scope": "Original byte streams, including NPZ ZIP metadata, preserved; no data regeneration or training",
        "original_files": original, "packages": packages,
    }
    (BASE / "PACKAGE_MANIFEST.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"original_files": len(original), "packed_raw_files": len(PLAN), "stored_blobs": sum(len(p["parts"]) for p in packages), "largest_blob_bytes": max(part["bytes"] for p in packages for part in p["parts"]), "raw_bytes": sum(original[name]["bytes"] for name in planned), "stored_bytes": sum(p["compressed_bytes"] for p in packages)}))


if __name__ == "__main__":
    main()
