#!/usr/bin/env python3
"""Exercise source-byte restoration and refusal controls; no scientific program is run."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
COMMON = "tools/hcsn/qvi_sensitivity_20261221/training_common.rs"
PROTOCOL = "tools/hcsn/reachable_inverse_20261221/PROTOCOL.json"
def sha(data):
    return hashlib.sha256(data).hexdigest()
def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
def check(condition, message):
    if not condition:
        raise RuntimeError(message)
def tree_identity(root):
    return {p.relative_to(root).as_posix(): sha(p.read_bytes()) for p in root.rglob("*") if p.is_file()}
def main():
    if not __debug__:
        raise RuntimeError("optimized Python not allowed")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workdir", required=True, type=Path)
    work = parser.parse_args().workdir
    check(work.is_absolute(), "workdir must be absolute")
    work.mkdir(exist_ok=False)
    runs = []
    def run(name, command):
        process = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        (work / (name + ".stdout")).write_bytes(process.stdout)
        (work / (name + ".stderr")).write_bytes(process.stderr)
        row = {
            "name": name, "command": command, "exit_code": process.returncode,
            "stdout_sha256": sha(process.stdout), "stderr_sha256": sha(process.stderr),
        }
        runs.append(row)
        return process
    destination = work / "restored"
    first = run("restore_success", [sys.executable, str(ROOT/"restore_frozen_sources.py"), "--output", str(destination)])
    check(first.returncode == 0, "valid original source restoration failed")
    receipt = json.loads(first.stdout)
    check(receipt["prewrite_pins_checked"] == receipt["postwrite_pins_checked"] == 12, "incomplete pin qualification")
    check(receipt["source_files"] == 12 and receipt["source_bytes_identical"], "incomplete source copy")
    before = tree_identity(destination)
    second = run("existing_output_refused", [sys.executable, str(ROOT/"restore_frozen_sources.py"), "--output", str(destination)])
    check(second.returncode == 2 and b"output already exists" in second.stderr, "existing output was not refused")
    check(tree_identity(destination) == before, "existing output mutated")
    def altered_bundle(name, path):
        altered = work / name
        altered.mkdir()
        shutil.copy2(ROOT/"restore_frozen_sources.py", altered/"restore_frozen_sources.py")
        shutil.copytree(ROOT/"payload", altered/"payload")
        manifest = json.loads((ROOT/"SOURCE_CLOSURE_MANIFEST.json").read_bytes())
        target = altered/"payload"/path
        target.write_bytes(target.read_bytes()+b"\n")
        data = target.read_bytes()
        row = next(x for x in manifest["files"] if x["path"] == path)
        # Update the non-authoritative manifest too: the actual frozen pin must reject.
        row.update(bytes=len(data), sha256=sha(data), git_blob=blob(data))
        (altered/"SOURCE_CLOSURE_MANIFEST.json").write_text(json.dumps(manifest,indent=2)+"\n")
        return altered
    common = altered_bundle("tampered_common_bundle", COMMON)
    absent_common = work/"tampered_common_output"
    third = run("tampered_common_pin_refused", [sys.executable, str(common/"restore_frozen_sources.py"), "--output", str(absent_common)])
    check(third.returncode == 2 and b"sealed source identity mismatch" in third.stderr, "tampered source plus updated manifest escaped protocol pin")
    check(not absent_common.exists(), "source pin failure wrote an output directory")
    protocol = altered_bundle("tampered_protocol_bundle", PROTOCOL)
    absent_protocol = work/"tampered_protocol_output"
    fourth = run("tampered_protocol_refused", [sys.executable, str(protocol/"restore_frozen_sources.py"), "--output", str(absent_protocol)])
    check(fourth.returncode == 2 and b"frozen protocol identity mismatch" in fourth.stderr, "modified protocol was accepted")
    check(not absent_protocol.exists(), "protocol failure wrote an output directory")
    optimized = work/"optimized_output"
    fifth = run("optimized_mode_refused", [sys.executable, "-O", str(ROOT/"restore_frozen_sources.py"), "--output", str(optimized)])
    check(fifth.returncode == 2 and b"optimized Python" in fifth.stderr, "optimized mode was accepted")
    check(not optimized.exists(), "optimized mode created output")
    # The original historical source payload must remain equal to the copied success tree.
    for path in json.loads((ROOT/"SOURCE_CLOSURE_MANIFEST.json").read_bytes())["files"]:
        name = path["path"]
        check((ROOT/"payload"/name).read_bytes() == (destination/name).read_bytes(), "controls modified original payload")
    record = {
        "schema": "hepta.hcsn.source-restore.byte-qualification.v1", "passed": True,
        "workdir": str(work), "source_files": 12, "source_pins_prewrite": 12,
        "source_pins_postwrite": 12, "successful_materializations": 1,
        "refusal_controls": 4, "cases": runs,
        "all_payload_bytes_preserved": True, "model_solver_compiler_runs": 0,
        "new_native_or_quality_claim": False,
        "restore_program_sha256": sha((ROOT/"restore_frozen_sources.py").read_bytes()),
        "qualification_program_sha256": sha(Path(__file__).read_bytes()),
        "restore_receipt": receipt,
    }
    (work/"QUALIFICATION.json").write_text(json.dumps(record,indent=2)+"\n")
    print(json.dumps(record,indent=2))
if __name__ == "__main__":
    main()
