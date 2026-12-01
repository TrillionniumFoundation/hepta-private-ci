"""Package frozen public sources; no imports of Torch or model operations."""
import argparse
import ast
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def exclusive(path, raw):
    with Path(path).open("xb") as stream:
        stream.write(raw)
    if Path(path).read_bytes() != raw:
        raise ValueError("local prepared bytes changed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--science", type=Path, required=True)
    parser.add_argument("--science-sha256", required=True)
    args = parser.parse_args()
    entry = Path(__file__).resolve().parent
    raw = (args.science / "SCIENTIFIC_PROTOCOL.json").read_bytes()
    science = json.loads(raw)
    if (pin(raw)["sha256"] != args.science_sha256
            or science["status"] != "FROZEN_FOR_ONE_PUBLIC_CAPITAL_REPLAY"):
        raise ValueError("frozen scientific protocol required")
    material = {"SCIENTIFIC_PROTOCOL.json": raw}
    required = dict(science["source_files"])
    for item in science["inputs"].values():
        required[item["path"]] = {k: item[k] for k in ("bytes", "sha256")}
    for key in ("controls_source", "control_log", "control_result", "control_plan"):
        item = science["qualification"][key]
        required[item["path"]] = {k: item[k] for k in ("bytes", "sha256")}
    for name, expected in sorted(required.items()):
        path = args.science / name
        if path.is_symlink() or Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("public source-relative file only")
        body = path.read_bytes()
        if pin(body) != expected:
            raise ValueError("scientific bundle input changed: " + name)
        material[name] = body
    for name in ("public_assets.py", "gpu_owner.py", "scientific_worker.py"):
        body = (entry / name).read_bytes()
        ast.parse(body, filename=name)
        material[name] = body
    worker = {
        "schema": "hepta-public-icl-worker-envelope-v1",
        "status": "FROZEN_FOR_ONE_PUBLIC_WORKER",
        "request_id": "wsp-icl-capital-observed-v2-20261201",
        "scientific_protocol": pin(raw),
        "files": {name: pin(body) for name, body in sorted(material.items())},
        "science": "one public capital_fable_s2 stored edit and two structural ablations",
        "new_model_runs_before_freeze": 0,
        "no_provider_dispatch_by_this_builder": True,
    }
    worker_raw = encoded(worker)
    material["WORKER_PROTOCOL.json"] = worker_raw
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name, body in sorted(material.items()):
            item = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            item.compress_type = zipfile.ZIP_DEFLATED
            item.external_attr = 0o100600 << 16
            z.writestr(item, body)
    bundle = archive.getvalue()
    with zipfile.ZipFile(io.BytesIO(bundle)) as z:
        if z.testzip() is not None or set(z.namelist()) != set(material):
            raise ValueError("whole source bundle CRC/schema")
        if any(z.read(name) != body for name, body in material.items()):
            raise ValueError("whole source bundle byte readback")
    template = (entry / "payload_template.py.in").read_text()
    for old, new in {
        "__BUNDLE_BASE64__": base64.b64encode(bundle).decode(),
        "__BUNDLE_SHA256__": pin(bundle)["sha256"],
        "__BUNDLE_BYTES__": str(len(bundle)),
        "__WORKER_PROTOCOL_SHA256__": pin(worker_raw)["sha256"],
    }.items():
        if template.count(old) != 1:
            raise ValueError("one explicit payload placeholder required")
        template = template.replace(old, new)
    payload = template.encode()
    if len(payload) > 2 << 20:
        raise ValueError("formal adapter source bound")
    ast.parse(payload, filename="payload.py")
    names = ("account_run.py", "kaggle_jobs.py", "kaggle_transport.py", "kaggle_create_only.py")
    sources = {name: (entry / name).read_bytes() for name in names}
    for name, body in sources.items():
        ast.parse(body, filename=name)
    protocol = {
        "schema": "hepta-public-icl-kaggle-entry-v1",
        "status": "FROZEN_FOR_ONE_PUBLIC_ICL_KAGGLE_REQUEST",
        "request_id": "wsp-icl-capital-observed-v2-20261201",
        "original_account_sha256": "0b1b3c0650b81f33cc0ddcb0ea7f232e0e2004ee87ce49672b94b0ee138f8c70",
        "source_files": {name: pin(body) for name, body in sorted(sources.items())},
        "payload": pin(payload), "worker_protocol": pin(worker_raw),
        "scientific_protocol": pin(raw), "source_bundle": pin(bundle),
        "remote": {
            "accelerator": "NvidiaTeslaT4", "internet": True,
            "kernel_type": "script", "timeout_seconds": 1020,
            "dataset_sources": [], "kernel_sources": [],
            "model_sources": [], "competition_sources": [], "is_private": True,
        },
        "gpu_image": "gcr.io/kaggle-gpu-images/python@sha256:de153e6d303881930c51286216393d56f56b26458d0661350305a1e8144eea01",
        "http_timeout_seconds": 45, "artifact_byte_limit": 16777216,
        "artifact_manifest": "EXECUTION_MANIFEST.json",
        "provider_hard_timeout_implementation_verified": False,
        "new_provider_dispatches_by_this_builder": 0,
        "new_model_calls_by_this_builder": 0,
        "retry_policy": "one original create-only request; unknown never redispatched",
        "scope": "public model inference only; no private Dataset, source recovery, live trading or training",
    }
    protocol_raw = encoded(protocol)
    for name, body in (("WORKER_PROTOCOL.json", worker_raw), ("SOURCE_BUNDLE.zip", bundle),
                       ("payload.py", payload), ("PROTOCOL.json", protocol_raw)):
        exclusive(entry / name, body)
    print(json.dumps({"protocol": pin(protocol_raw), "worker_protocol": pin(worker_raw),
                      "scientific_protocol": pin(raw), "payload": pin(payload),
                      "bundle": pin(bundle), "bundle_members": len(material),
                      "all_source_AST_parse": "PASS", "all_bundle_CRC_and_bytes": "PASS",
                      "model_calls": 0, "provider_calls": 0}, sort_keys=True))


if __name__ == "__main__":
    main()

