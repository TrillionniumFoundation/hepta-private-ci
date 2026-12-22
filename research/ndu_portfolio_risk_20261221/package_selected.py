"""Freeze reviewed selected-path sources and the retained pilot inputs."""

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile

from materialize_reproduction import bundled_source, checked_manifest


BASE_RUNNER_SHA256 = "876ddfae5deb74de53b654dfa72af900595c5c752d78c36893151bd2eeb828fa"
REFERENCE_COMMIT = "0a4fd6a33f0fdcb7301765851fd79b1c40e3ea75"


def freeze(output, modules, command):
    if output.exists():
        raise ValueError("Frozen runner already exists")
    here = Path(__file__).parent
    runner = (here / "repro" / "cloud_pilot_v2.py").read_bytes()
    if hashlib.sha256(runner).hexdigest() != BASE_RUNNER_SHA256:
        raise ValueError("Retained parent runner identity changed")
    parent = bundled_source(runner)
    checked_manifest(parent, "INPUT_MANIFEST.json")
    files = {name: parent[name] for name in ("data.npz", "generator.npz", "actor.npz", "model.py", "INPUT_MANIFEST.json")}
    for name in modules:
        if Path(name).name != name or name in files:
            raise ValueError("Module name collision or path escape")
        files[name] = (here / name).read_bytes()
    reference = here.parent / "ndu_completion_20261219" / "selected_trajectory_training_20261221"
    for name in ("path_math.py", "selected_paths.py"):
        files[name] = (reference / name).read_bytes()
    manifest = dict(schema="hepta.ndu.selected-risk-source.v1", reference_commit=REFERENCE_COMMIT,
                    parent_runner_sha256=BASE_RUNNER_SHA256, command=command,
                    files={name: dict(bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())
                           for name, payload in files.items()})
    files["SELECTED_SOURCE_MANIFEST.json"] = json.dumps(manifest, indent=2, sort_keys=True).encode() + b"\n"
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for name, payload in sorted(files.items()):
            entry = zipfile.ZipInfo(name, (2026, 12, 21, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o600 << 16
            bundle.writestr(entry, payload)
    payload = archive.getvalue()
    source = RUNNER.replace("BUNDLE_PAYLOAD", base64.b64encode(payload).decode())
    source = source.replace("BUNDLE_DIGEST", hashlib.sha256(payload).hexdigest())
    source = source.replace("COMMAND_JSON", repr(command))
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as stream:
        stream.write(source)
    output.chmod(0o600)
    receipt = dict(path=str(output), bytes=output.stat().st_size,
                   sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
                   bundle_sha256=hashlib.sha256(payload).hexdigest(), manifest=manifest)
    with output.with_suffix(".manifest.json").open("x") as stream:
        json.dump(receipt, stream, indent=2)
        stream.write("\n")
    print(json.dumps({key: value for key, value in receipt.items() if key != "manifest"}))


RUNNER = '''import base64
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import zipfile

payload = base64.b64decode("BUNDLE_PAYLOAD", validate=True)
if hashlib.sha256(payload).hexdigest() != "BUNDLE_DIGEST":
    raise ValueError("Source archive identity mismatch")
root = Path(sys.argv[1])
root.mkdir(exist_ok=False)
source = root / "source"
source.mkdir()
captured = {}
with zipfile.ZipFile(io.BytesIO(payload)) as archive:
    for entry in archive.infolist():
        if Path(entry.filename).name != entry.filename or entry.filename in captured:
            raise ValueError("Unsafe source member")
        captured[entry.filename] = archive.read(entry)
manifest = json.loads(captured["SELECTED_SOURCE_MANIFEST.json"])
for name, expected in manifest["files"].items():
    value = captured[name]
    if len(value) != expected["bytes"] or hashlib.sha256(value).hexdigest() != expected["sha256"]:
        raise ValueError("Source member mismatch")
for name, value in captured.items():
    with (source / name).open("xb") as stream:
        stream.write(value)
environment = dict(os.environ)
environment.pop("PYTHONPATH", None)
environment.pop("PYTHONHOME", None)
environment.update(PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", CUDA_VISIBLE_DEVICES="",
                   OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")
command = COMMAND_JSON
with (root / "stdout.log").open("xb") as stdout, (root / "stderr.log").open("xb") as stderr:
    completed = subprocess.run([sys.executable, "-B", *command], cwd=source,
                               env=environment, stdout=stdout, stderr=stderr, check=False)
result = dict(schema="hepta.ndu.selected-risk-execution.v1", source_bundle_sha256="BUNDLE_DIGEST",
              command=command, child_exit_code=completed.returncode, child_waited=True,
              stdout_sha256=hashlib.sha256((root / "stdout.log").read_bytes()).hexdigest(),
              stderr_sha256=hashlib.sha256((root / "stderr.log").read_bytes()).hexdigest())
for name, expected in manifest["files"].items():
    if hashlib.sha256((source / name).read_bytes()).hexdigest() != expected["sha256"]:
        raise ValueError("Frozen input/source changed during execution")
result["sources_unchanged"] = True
(root / "EXECUTION.json").write_text(json.dumps(result, indent=2) + "\\n")
archive_path = root.with_name(root.name + ".tar.gz")
with tarfile.open(archive_path, "x:gz") as archive:
    archive.add(root, arcname=root.name)
result["archive"] = dict(path=str(archive_path), bytes=archive_path.stat().st_size,
                         sha256=hashlib.sha256(archive_path.read_bytes()).hexdigest())
print(json.dumps(result), flush=True)
print((root / "stdout.log").read_text(), flush=True)
print((root / "stderr.log").read_text(), file=sys.stderr, flush=True)
raise SystemExit(completed.returncode)
'''


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--modules", nargs="+", required=True)
    parser.add_argument("--command", nargs=argparse.REMAINDER, required=True)
    arguments = parser.parse_args()
    freeze(arguments.output, arguments.modules, arguments.command)
