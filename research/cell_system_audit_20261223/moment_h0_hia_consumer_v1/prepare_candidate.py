"""Create a separate source-owned HIA installation; never edit the old export."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import time
import traceback


def main():
    here = Path(__file__).resolve().parent
    protocol = json.loads((here / "PROTOCOL.json").read_bytes())
    pins = json.loads((here / "REFERENCE_PINS.json").read_bytes())
    task = Path(protocol["task_root"])
    logs = task / "packaging"
    logs.mkdir(parents=True, exist_ok=False)
    result = {"status": "FAIL", "native_calls": 0, "scientific_qualifications": 0,
              "default_installation_changed": False, "automatic_retry": False}

    def write(path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)

    def checked(condition, message):
        if not condition:
            raise ValueError(message)

    def command(label, argv):
        write(logs / (label + ".request.json"), json.dumps(argv).encode())
        started = time.monotonic_ns()
        with (logs / (label + ".stdout.log")).open("xb") as out, (logs / (label + ".stderr.log")).open("xb") as err:
            completed = subprocess.run(argv, stdout=out, stderr=err, timeout=300, check=False)
        write(logs / (label + ".result.json"), json.dumps({"exit_code": completed.returncode,
              "wall_ns": time.monotonic_ns() - started}).encode())
        completed.check_returncode()

    try:
        checked(__debug__, "packaging rejects Python optimization")
        source = Path(protocol["candidate_source_root"])
        source.mkdir(parents=True, exist_ok=False)
        original = Path(protocol["original_compiler_export"])
        for name, expected in pins["original_compiler_files"].items():
            path = original / name
            checked(not path.is_symlink(), "old export contains a symlink")
            data = path.read_bytes()
            checked(sha256(data).hexdigest() == expected, "old compiler export changed: " + name)
            write(source / name, data)
        archive = task / "staged" / "HIA_COMPILER_RESOURCES_ef784_V1.tar.gz"
        checked(sha256(archive.read_bytes()).hexdigest() == pins["resource_archive_sha256"], "resource archive changed")
        with tarfile.open(archive) as bundle:
            members = bundle.getmembers()
            expected_names = set(pins["resource_files"]) | {"RESOURCE_MANIFEST_V1.json"}
            checked(len(members) == len(expected_names) and {m.name for m in members} == expected_names,
                    "unexpected resource members")
            for member in members:
                checked(member.isfile() and member.size <= 32 * 1024 * 1024, "invalid resource member")
                data = bundle.extractfile(member).read()
                expected = (pins["resource_manifest_sha256"] if member.name == "RESOURCE_MANIFEST_V1.json"
                            else pins["resource_files"][member.name])
                checked(sha256(data).hexdigest() == expected, "resource digest changed: " + member.name)
                write((logs if member.name == "RESOURCE_MANIFEST_V1.json" else source) / member.name, data)
        venv = Path(protocol["candidate_venv_root"])
        checked(not venv.exists(), "candidate venv already exists")
        command("01-venv", [sys.executable, "-m", "venv", "--system-site-packages", str(venv)])
        command("02-install", [str(venv / "bin/python"), "-m", "pip", "install", "--no-index", "--no-deps",
                               "--no-build-isolation", "--editable", str(source)])
        checked(all(sha256((source / name).read_bytes()).hexdigest() == expected
                    for name, expected in pins["compiler_files"].items()), "copied candidate source changed")
        result.update(status="INSTALLED_CANDIDATE_PENDING_QUALIFICATION", compiler_files=len(pins["compiler_files"]),
                      source_root=str(source), venv_root=str(venv))
    except BaseException as error:
        result.update(error_type=type(error).__name__, error=str(error))
        write(logs / "ERROR.txt", traceback.format_exc().encode())
    write(logs / "RESULT.json", (json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
    print(json.dumps(result), flush=True)
    return 0 if result["status"] != "FAIL" else 1


if __name__ == "__main__":
    raise SystemExit(main())
