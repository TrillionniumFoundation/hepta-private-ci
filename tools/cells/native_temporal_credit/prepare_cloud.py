"""Package owned immutable inputs for a bounded HeptaRuntime Colab request."""
from __future__ import annotations
import argparse
import base64
import hashlib
import io
import json
import zipfile
from pathlib import Path

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    directory = Path(__file__).parent
    files = {name: (directory / name).read_bytes() for name in ("native_runner.py", "run_campaign.py", "cell_v9_frozen_tasks.json")}
    files["temporal_credit_q16.so"] = args.artifact.read_bytes()
    manifest = {name: {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)} for name, data in files.items()}
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(name, (2026, 12, 27, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    bundle = packed.getvalue()
    source = '''# Self-contained owned-input HIA scientific request; no network calls.
import base64,gzip,hashlib,io,json,sys,tempfile,zipfile
from pathlib import Path
BUNDLE = %r
MANIFEST = %r
BUNDLE_SHA256 = %r
raw = base64.b64decode(BUNDLE, validate=True)
assert hashlib.sha256(raw).hexdigest() == BUNDLE_SHA256
with tempfile.TemporaryDirectory(prefix="hepta-cell-v9-") as directory:
    work = Path(directory)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        assert sorted(archive.namelist()) == sorted(MANIFEST)
        for name, expected in MANIFEST.items():
            assert Path(name).name == name
            content = archive.read(name)
            assert len(content) == expected["size"]
            assert hashlib.sha256(content).hexdigest() == expected["sha256"]
            (work/name).write_bytes(content)
    sys.path.insert(0,str(work))
    from run_campaign import campaign
    result = campaign(work/"temporal_credit_q16.so",work/"cell_v9_frozen_tasks.json")
    result["cloud_input_manifest"] = MANIFEST
    result["cloud_bundle_sha256"] = BUNDLE_SHA256
    output = json.dumps(result,sort_keys=True,separators=(",",":")).encode()
    Path("cell_v9_campaign.json.gz").write_bytes(gzip.compress(output,mtime=0))
    print(json.dumps({"schema":result["schema"],"native_call_count":result["native_call_count"],"artifact_sha256":result["artifact_sha256"],"result_sha256":hashlib.sha256(output).hexdigest(),"result_bytes":len(output)}))
''' % (base64.b64encode(bundle).decode(), manifest, hashlib.sha256(bundle).hexdigest())
    args.source.parent.mkdir(parents=True, exist_ok=True)
    args.source.write_text(source, encoding="utf-8")
    record = {"files": manifest, "bundle_sha256": hashlib.sha256(bundle).hexdigest(),
              "source_sha256": hashlib.sha256(source.encode()).hexdigest(), "source_bytes": len(source.encode()),
              "artifact_name": "cell_v9_campaign.json.gz", "network_required": False,
              "scientific_protocol_frozen_before_native_campaign": True}
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")
    print(json.dumps(record))

if __name__ == "__main__":
    main()
