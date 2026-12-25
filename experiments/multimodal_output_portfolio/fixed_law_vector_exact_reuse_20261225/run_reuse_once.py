"""Stdlib create-only snapshots, one child and unconditional first originals."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback
import zipfile

REFERENCE_MANIFEST = "5421ac5fd780467003adc8819ec1d907538a4aff31e810c290a32e907d3eb380"


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def snapshot(source, destination, expected):
    source = Path(source).resolve()
    manifest = source / "SOURCE_MANIFEST.json"
    if identity(manifest)["sha256"] != expected:
        raise ValueError("A complete frozen source manifest failed pre-import admission")
    for name, binding in json.loads(manifest.read_bytes())["files"].items():
        original = source / name
        if (Path(name).is_absolute() or ".." in Path(name).parts or original.is_symlink()
                or not original.resolve().is_relative_to(source) or identity(original) != binding):
            raise ValueError("An exact source member differs before snapshot")
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(original.read_bytes())
        if identity(target) != binding:
            raise ValueError("Source changed while copying to its first immutable snapshot")
    shutil.copyfile(manifest, destination / "SOURCE_MANIFEST.json")


def main(plan):
    root = Path(plan["output"]).resolve()
    root.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    write(root / "ORIGINAL_PLAN.json", plan)
    receipt = {"schema": "hepta.exact-reuse.outer.v1", "status": "admitting", "child_launched": False,
               "child_limit_seconds": 90, "automatic_retries": 0}
    stdout = stderr = b""
    archive = root / "fixed_law_exact_reuse_first.original.zip"
    try:
        source = root / "source/fixed_law_vector_exact_reuse_20261225"
        snapshot(plan["source"], source, plan["source_manifest_sha256"])
        snapshot(plan["reference_source"], root / "source/fixed_law_vector_reference_20261225", REFERENCE_MANIFEST)
        argv = [sys.executable, str(source / "verify_reuse.py"),
                "--source-manifest-sha256", plan["source_manifest_sha256"], "--source-commit", plan["source_commit"],
                "--runtime-profile", plan["runtime_profile"], "--output", str(root / "science")]
        env = os.environ.copy()
        env.update({k: "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")})
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        receipt.update(child_launched=True, argv=argv)
        write(root / "PREIMPORT_ADMISSION.json", receipt)
        try:
            child = subprocess.run(argv, cwd=source, env=env, capture_output=True, timeout=90, check=False)
            stdout, stderr = child.stdout, child.stderr
            receipt.update(status="passed" if child.returncode == 0 else "child_failed",
                           exit_code=child.returncode, timeout=False)
        except subprocess.TimeoutExpired as error:
            stdout, stderr = error.stdout or b"", error.stderr or b""
            receipt.update(status="child_timeout", exit_code=None, timeout=True)
    except Exception as error:
        receipt.update(status="outer_failed", error=repr(error), traceback=traceback.format_exc())
    finally:
        (root / "stdout.original.txt").write_bytes(stdout)
        (root / "stderr.original.txt").write_bytes(stderr)
        receipt["wall_seconds_before_archive"] = time.perf_counter() - started
        write(root / "OUTER_RECEIPT.json", receipt)
        members = {str(p.relative_to(root)): identity(p) for p in sorted(root.rglob("*")) if p.is_file() and p != archive}
        write(root / "OUTER_FILE_MANIFEST.json", {"files": members})
        with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
            for name in (*members, "OUTER_FILE_MANIFEST.json"):
                bundle.write(root / name, name)
        result = {"archive": identity(archive), "science_status": receipt["status"],
                  "no_files_removed": True, "wall_seconds": time.perf_counter() - started}
        write(root / "ARCHIVE_RECEIPT.json", result)
    print(json.dumps(result, sort_keys=True))
    if receipt["status"] != "passed" or result["archive"]["bytes"] > 32*1024*1024:
        raise SystemExit(1)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("One immutable plan JSON is required")
    main(json.loads(Path(sys.argv[1]).read_bytes()))
