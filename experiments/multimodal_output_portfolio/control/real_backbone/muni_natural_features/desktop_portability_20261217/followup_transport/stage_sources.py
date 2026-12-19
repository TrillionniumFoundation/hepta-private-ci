"""Create-only exact 42-file source staging. No staged Python is imported."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys
import time
import traceback
import types

START = time.monotonic()
DEADLINE = START + 30
COMMON_SHA = "b8584781a91e088e9f882a6a57f2368afb590d3dfcae205d79699b8fcd80bc5c"
BUNDLE_SHA = "cdc11c7b1f4ce20079bfa623b5601c346a4e8caf2c31414d8b30ed0f713f56c3"
MANIFEST_SHA = "f7ca905a8426dfb62a4c67bd3c53350f7204048815bade98263ffa2d0075b00d"


def main(a):
    common = (Path(__file__).resolve().parent / "preparation_runtime.py").read_bytes()
    if len(common) > 32768 or hashlib.sha256(common).hexdigest() != COMMON_SHA:
        raise ValueError("Exact preparation runtime")
    R = types.ModuleType("preparation_runtime")
    exec(compile(common, "preparation_runtime.py", "exec"), R.__dict__)
    own = R.read(__file__)
    R.directory(R.ROOT.parent)
    R.directory(R.ROOT, create=True)
    output = R.ROOT / "source_stage.json"
    if output.exists() or output.is_symlink():
        raise FileExistsError("Never replace an original source-stage receipt")
    report = {"schema": "muni-desktop-exact-source-stage-v1", "complete": False,
              "source": R.identity(own), "runtime": R.identity(common), "files": [],
              "scientific_code_imports": 0, "model_forwards": 0, "errors": []}
    try:
        if not sys.flags.isolated or sys.flags.optimize or sys.platform != "linux":
            raise RuntimeError("Ordinary Linux Python -I, optimize0")
        report["host"] = R.host(512 * R.MIB)
        bundle_raw = R.read(a.bundle, BUNDLE_SHA, cap=R.MIB)
        manifest_raw = R.read(a.manifest, MANIFEST_SHA, cap=R.MIB)
        bundle, manifest = json.loads(bundle_raw), json.loads(manifest_raw)
        expected_rows = manifest["files"] + [manifest["immutable_loader"]]
        expected = {row["path"]: row for row in expected_rows}
        files = {row["path"]: row for row in bundle["files"]}
        if len(expected_rows) != 42 or len(expected) != 42 or len(bundle["files"]) != 42 or set(files) != set(expected):
            raise ValueError("Exact 41 files plus the unchanged loader")
        admitted = []
        for name in sorted(expected):
            parts = PurePosixPath(name).parts
            if not parts or name.startswith("/") or "\\" in name or any(x in ("", ".", "..") for x in parts):
                raise ValueError("Canonical relative source path")
            row = files[name]
            raw = row["content"].encode("utf-8")
            ident = R.identity(raw)
            if row["encoding"] != "utf-8" or any(ident[k] != expected[name][k] or ident[k] != row[k]
                                                for k in ("bytes", "sha256", "git_blob")):
                raise ValueError("Exact source bytes: " + name)
            path = R.ROOT.joinpath(*parts)
            if path.exists() or path.is_symlink():
                raise FileExistsError("Create-only source exists: " + name)
            admitted.append((name, path, raw, ident))
        if sum(len(x[2]) for x in admitted) != 597103:
            raise ValueError("Fixed total source bytes")
        for name, path, raw, ident in admitted:
            if time.monotonic() >= DEADLINE:
                raise TimeoutError("Source stage deadline")
            parent = R.ROOT
            for part in PurePosixPath(name).parts[:-1]:
                parent = R.directory(parent / part, create=True)
            R.new_bytes(path, raw, cap=R.MIB)
            report["files"].append({"path": name, **ident})
        for name, path, raw, ident in admitted:
            if R.read(path, ident["sha256"], cap=R.MIB) != raw:
                raise ValueError("Post-write source identity: " + name)
        if R.read(__file__) != own or R.read(a.bundle, BUNDLE_SHA, cap=R.MIB) != bundle_raw:
            raise ValueError("Preparation input changed")
        report.update(complete=True, file_count=42, scientific19_unchanged=True,
                      decoded_source_bytes=597103, bundle=R.identity(bundle_raw),
                      portable_manifest=R.identity(manifest_raw),
                      original_scientific_closure_git_blob="e88cda304471862ef4fbf70d0c6b12cf3df0b7bc")
    except BaseException:
        report["errors"].append(traceback.format_exc())
    report["elapsed_before_receipt_seconds"] = time.monotonic() - START
    report["complete"] = report["complete"] and time.monotonic() <= DEADLINE
    raw = R.json_bytes(report)
    R.new_bytes(output, raw, cap=512 * 1024)
    print(json.dumps({"complete": report["complete"], "source_stage": str(output),
                      "identity": R.identity(raw)}), flush=True)
    if time.monotonic() > DEADLINE:
        report.update(complete=False, late_publication=True)
        raw = R.json_bytes(report)
        if len(raw) > 512 * 1024:
            raise RuntimeError("Failure receipt cap")
        output.write_bytes(raw)
    return 0 if report["complete"] else 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--manifest", required=True)
    raise SystemExit(main(parser.parse_args()))
