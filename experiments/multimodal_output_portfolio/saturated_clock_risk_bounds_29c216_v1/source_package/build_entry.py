"""Metadata-only source packer; does not import or call mathematical modules."""
import base64
import hashlib
import json
from pathlib import Path
import zlib


def main():
    root = Path(__file__).resolve().parent
    mf_raw = (root / "SOURCE_MANIFEST.json").read_bytes()
    mf_sha = hashlib.sha256(mf_raw).hexdigest()
    mf = json.loads(mf_raw)
    rows = []
    for row in mf["members"]:
        raw = (root / row["name"]).read_bytes()
        if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("Frozen member differs before source packing")
        rows.append(dict(row, base64=base64.b64encode(raw).decode("ascii")))
    rows.append({"name": "SOURCE_MANIFEST.json", "bytes": len(mf_raw), "sha256": mf_sha,
                 "base64": base64.b64encode(mf_raw).decode("ascii")})
    total = sum(r["bytes"] for r in rows)
    if total > 524288:
        raise ValueError("Bounded single-file package")
    payload = (json.dumps({"manifest_sha256": mf_sha, "members": rows}, sort_keys=True,
                          separators=(",", ":")) + "\n").encode()
    if len(payload) > 1048576:
        raise ValueError("Bounded source JSON")
    template = (root / "ENTRY_TEMPLATE.py").read_text()
    packed = base64.b64encode(zlib.compress(payload, 9)).decode("ascii")
    entry = template.replace("@MANIFEST_SHA256@", mf_sha).replace("@PAYLOAD_SHA256@", hashlib.sha256(payload).hexdigest()).replace("@PAYLOAD_B64@", packed).encode()
    if len(entry) > 262144:
        raise ValueError("Single file source cap")
    with (root / "single_file_entry.py").open("xb") as f:
        f.write(entry)
    meta = {"schema": "ndu.saturated-clock-risk.single-file-build.v1", "source_only": True,
            "entry": {"name": "single_file_entry.py", "bytes": len(entry), "sha256": hashlib.sha256(entry).hexdigest()},
            "manifest": {"name": "SOURCE_MANIFEST.json", "bytes": len(mf_raw), "sha256": mf_sha},
            "payload": {"uncompressed_json_bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest(),
                        "original_source_member_bytes": total, "members": len(rows)},
            "mathematical_module_imports": 0, "mathematical_calls": 0,
            "entry_not_executed": True}
    with (root / "SINGLE_FILE_BUILD.json").open("xb") as f:
        f.write((json.dumps(meta, ensure_ascii=False, indent=2) + "\n").encode())
    print(json.dumps(meta, sort_keys=True))


if __name__ == "__main__":
    main()
