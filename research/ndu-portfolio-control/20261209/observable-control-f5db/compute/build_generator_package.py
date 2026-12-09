"""Package all frozen generator dependencies and retain every execution output."""

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import tarfile


SCIENTIFIC_FILES = (
    "generator_owner.py", "evidence.py", "run.py", "GENERATOR_SOURCES.json",
    "GRADIENT_NUMERICAL_SITES.json", "COMMON_SOURCE.json",
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pinned_files(root, pins):
    result = {}
    for name, expected in pins.items():
        assert Path(name).name == name
        path = root / name
        assert path.is_file() and not path.is_symlink()
        raw = path.read_bytes()
        assert sha(raw) == expected, name
        result[name] = raw
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True)
    parser.add_argument("--common", type=Path, required=True)
    parser.add_argument("--backend", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--request-id", required=True)
    args = parser.parse_args()
    plan_raw = (args.study / "PLAN.json").read_bytes()
    plan = json.loads(plan_raw)
    assert set(plan["new_execution_files"]) == set(SCIENTIFIC_FILES)
    assert plan["status"] == "source_frozen_before_first_scientific_execution"
    files = pinned_files(args.study, plan["new_execution_files"])
    common = pinned_files(args.common, json.loads(files["COMMON_SOURCE.json"])["files"])
    backend = pinned_files(args.backend, json.loads(files["GENERATOR_SOURCES.json"])["files"])
    assert len(common) == 2 and len(backend) == 12
    files.update({"common/" + name: data for name, data in common.items()})
    files.update({"frozen_backend/" + name: data for name, data in backend.items()})
    assert plan["common_public_sources"] == json.loads(files["COMMON_SOURCE.json"])
    assert plan["original_sources"] == json.loads(files["GENERATOR_SOURCES.json"])
    files["PLAN.json"] = plan_raw
    manifest = {"schema": "hepta.ndu.f5db.generator-source-only-package.v1",
                "scientific_source_unmodified": True, "private_checkpoints": 0,
                "pre_registered_plan_sha256": sha(plan_raw),
                "files": {name: {"bytes": len(data), "sha256": sha(data)}
                          for name, data in sorted(files.items())}}
    manifest_raw = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    files["SOURCE_MANIFEST.json"] = manifest_raw
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w:xz", preset=6) as archive:
        for name, raw in sorted(files.items()):
            member = tarfile.TarInfo(name)
            member.mode, member.mtime, member.size = 0o600, 0, len(raw)
            archive.addfile(member, io.BytesIO(raw))
    payload = stream.getvalue()
    prefix = '''"""Execute one frozen generator qualification, retain complete failure prefixes."""
import base64, hashlib, io, json, os, pathlib, platform, subprocess, sys, tarfile, tempfile, time
'''
    prefix += "PAYLOAD = base64.b85decode(" + repr(base64.b85encode(payload).decode()) + ")\n"
    prefix += "PAYLOAD_SHA = " + repr(sha(payload)) + "\n"
    prefix += "MANIFEST_SHA = " + repr(sha(manifest_raw)) + "\n"
    prefix += "REQUEST_ID = " + repr(args.request_id) + "\n"
    body = '''ROOT = pathlib.Path.cwd()
WORK = pathlib.Path(tempfile.mkdtemp(prefix='hepta-f5db-generator-', dir='/tmp'))
SOURCE, RESULT = WORK / 'source', WORK / 'result'
SOURCE.mkdir()
RESULT.mkdir()
assert hashlib.sha256(PAYLOAD).hexdigest() == PAYLOAD_SHA
with tarfile.open(fileobj=io.BytesIO(PAYLOAD), mode='r:xz') as archive:
    names = set()
    for member in archive.getmembers():
        name = pathlib.PurePosixPath(member.name)
        assert member.isfile() and not name.is_absolute() and '..' not in name.parts and member.name not in names
        names.add(member.name)
        path = SOURCE / member.name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as handle:
            handle.write(archive.extractfile(member).read())
manifest_raw = (SOURCE / 'SOURCE_MANIFEST.json').read_bytes()
assert hashlib.sha256(manifest_raw).hexdigest() == MANIFEST_SHA
manifest = json.loads(manifest_raw)
assert names == set(manifest['files']) | {'SOURCE_MANIFEST.json'}
for name, expected in manifest['files'].items():
    data = (SOURCE / name).read_bytes()
    assert {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()} == expected
env = dict(os.environ)
env.update(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', CUDA_VISIBLE_DEVICES='', PYTHONDONTWRITEBYTECODE='1')
command = [sys.executable, '-B', str(SOURCE / 'run.py'), '--source', str(SOURCE / 'frozen_backend'),
           '--common', str(SOURCE / 'common'), '--output', str(RESULT / 'RESULT.json')]
started = time.time()
exit_code, wrapper_error = None, None
with (RESULT / 'stdout.log').open('xb') as out, (RESULT / 'stderr.log').open('xb') as err:
    try:
        child = subprocess.run(command, cwd=SOURCE, env=env, stdout=out, stderr=err, check=False, timeout=1200)
        exit_code = child.returncode
    except subprocess.TimeoutExpired:
        exit_code = 124
        wrapper_error = {'class': 'TimeoutExpired', 'message': 'Frozen child exceeded 1200 seconds; original prefix retained.'}
    except Exception as exc:
        exit_code = 125
        wrapper_error = {'class': type(exc).__name__, 'message': str(exc)}
all_paths = sorted(RESULT.rglob('*'))
assert not any(path.is_symlink() for path in all_paths)
files = [path for path in all_paths if path.is_file()]
inventory = {path.relative_to(RESULT).as_posix(): {'bytes': path.stat().st_size,
             'sha256': hashlib.sha256(path.read_bytes()).hexdigest()} for path in files}
# Every original result and log is archived, including any failed prefix.
with tarfile.open(ROOT / 'RAW_OUTPUT.tar.xz', 'w:xz', preset=6) as archive:
    for path in files:
        archive.add(path, arcname=path.relative_to(RESULT).as_posix(), recursive=False)
archive_bytes = (ROOT / 'RAW_OUTPUT.tar.xz').read_bytes()
receipt = {'schema': 'hepta.ndu.f5db.generator-cloud-execution.v1',
           'request_id': REQUEST_ID, 'source_manifest_sha256': MANIFEST_SHA, 'payload_sha256': PAYLOAD_SHA,
           'pre_registered_plan_sha256': manifest['pre_registered_plan_sha256'],
           'python': platform.python_version(), 'platform': platform.platform(),
           'source_only': True, 'private_checkpoints': 0, 'optimizer_updates_requested': 0,
           'exit_code': exit_code, 'wrapper_error': wrapper_error, 'elapsed_seconds': time.time() - started,
           'scientific_complete': exit_code == 0 and (RESULT / 'RESULT.json').is_file(),
           'original_result_and_failure_prefix_retained': True,
           'source_and_child_outputs_outside_working_export_directory': True,
           'all_original_files_archived_without_selection': True, 'files': inventory,
           'total_original_output_bytes': sum(row['bytes'] for row in inventory.values()),
           'raw_archive': {'bytes': len(archive_bytes), 'sha256': hashlib.sha256(archive_bytes).hexdigest()}}
with (ROOT / 'CLOUD_EXECUTION.json').open('x') as handle:
    json.dump(receipt, handle, indent=2, sort_keys=True, allow_nan=False)
    handle.write('\\n')
print(json.dumps(receipt, sort_keys=True))
if exit_code:
    raise SystemExit(exit_code)
'''
    entry = (prefix + body).encode()
    # Compile only the wrapper: no scientific imports or samples are executed here.
    compile(entry, "ENTRY.py", "exec")
    package = {"schema": "hepta.ndu.f5db.generator-cloud-package.v1",
               "request_id": args.request_id, "entry_bytes": len(entry), "entry_sha256": sha(entry),
               "source_manifest_sha256": sha(manifest_raw),
               "pre_registered_plan_sha256": sha(plan_raw),
               "source_payload_bytes": len(payload), "source_payload_sha256": sha(payload),
               "source_files": len(files), "optimizer_updates_requested": 0,
               "declared_artifacts": ["CLOUD_EXECUTION.json", "RAW_OUTPUT.tar.xz"],
               "temporary_execution_source_preserved_in_local_frozen_source_archive": True,
               "all_original_execution_outputs_archived_including_failure_prefix": True}
    args.output.mkdir(parents=True, exist_ok=False)
    for name, data in {"FROZEN_SOURCE.tar.xz": payload, "SOURCE_MANIFEST.json": manifest_raw,
                       "ENTRY.py": entry,
                       "PACKAGE.json": (json.dumps(package, indent=2, sort_keys=True) + "\n").encode()}.items():
        with (args.output / name).open("xb") as handle:
            handle.write(data)
    print(json.dumps(package, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
