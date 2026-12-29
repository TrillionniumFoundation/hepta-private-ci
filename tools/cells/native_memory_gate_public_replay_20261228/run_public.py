"""Restore and review public files; never load an ELF or train a model."""
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time
from restore import doc, load_lock, need, pin, verify_restored


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--published", type=Path, required=True)
    ap.add_argument("--restored", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    started = time.perf_counter()
    source = Path(os.path.relpath(Path(__file__).resolve().parent))
    lock_path = source/"SOURCE_LOCK.json"
    lock = load_lock(lock_path)
    need(not args.output.exists(), "new run directory")
    args.output.mkdir(parents=True)
    frozen = {p.name: pin(p) for p in sorted(source.iterdir()) if p.is_file()}
    freeze = {"schema": "hepta.native-memory-gate-public-replay.preexecution-freeze.v1",
              "source_pins": frozen, "input_scope": "Only the 102 fixed published Git files in SOURCE_LOCK.",
              "native_calls_allowed": 0, "training_steps_allowed": 0}
    (args.output/"PREEXECUTION_FREEZE.json").write_text(json.dumps(freeze, indent=2, sort_keys=True)+"\n")
    commands = []

    def child(name, script, argv, expected_exit=0):
        # runpy executes unchanged source; no function or pin substitution.
        wrapper = ("import json,runpy,sys;from pathlib import Path;sys.argv="+repr([str(script), *map(str, argv)])+"\n"
                   "sys.path.insert(0,str(Path(sys.argv[0]).parent))\n"
                   "try: runpy.run_path(sys.argv[0],run_name='__main__')\n"
                   "except Exception as exc:\n"
                   " print(json.dumps({'exception_type':type(exc).__name__,'message':str(exc)}),file=sys.stderr);sys.exit(1)\n")
        before = time.perf_counter()
        completed = subprocess.run([sys.executable, "-B", "-c", wrapper], capture_output=True)
        (args.output/(name+".stdout")).write_bytes(completed.stdout)
        (args.output/(name+".stderr")).write_bytes(completed.stderr)
        record = {"stage": name, "script": str(script), "argv": list(map(str, argv)),
                  "returncode": completed.returncode, "expected_returncode": expected_exit,
                  "wall_seconds": time.perf_counter()-before,
                  "stdout": pin(args.output/(name+".stdout")), "stderr": pin(args.output/(name+".stderr"))}
        commands.append(record)
        (args.output/"COMMANDS.json").write_text(json.dumps(commands, indent=2, sort_keys=True)+"\n")
        need(completed.returncode == expected_exit, name+" process return")
        return completed

    receipt = args.output/"RESTORE_RECEIPT.json"
    child("restore", source/"restore.py", ["--published", args.published, "--output", args.restored,
          "--receipt", receipt, "--source-lock", lock_path])
    legacy = child("legacy_v1_expected_failure", args.published/lock["legacy_reviewer_path"],
                   ["--repository", args.restored, "--output", args.output/"LEGACY_UNEXPECTED_RESULT.json"], 1)
    need(json.loads(legacy.stderr) == {"exception_type": "ValueError", "message": "build binding"},
         "legacy exact public projection failure")
    need(not (args.output/"LEGACY_UNEXPECTED_RESULT.json").exists(), "legacy did not emit success")
    child("review_public", source/"review_public.py", ["--repository", args.restored,
          "--output", args.output/"REVIEW_RESULT.json", "--source-lock", lock_path,
          "--restore-receipt", receipt])
    review = doc(args.output/"REVIEW_RESULT.json")
    need(review["total_saved_native_calls_replayed"] == 100329
         and review["new_native_calls"] == review["new_training_steps"] == 0, "complete saved replay")
    negatives = []
    for name, relative, operation, expected in (
        ("alter_public_build_receipt", lock["stage_prefix"]+"/build_attempts/stage1/build/BUILD_RECEIPT.json",
         "append_space", "restored public pin: "),
        ("relabel_original_metadata_identity", lock["manifest_path"],
         "alter_original_reference", "Git file pin: ")):
        target = args.output/name
        shutil.copytree(args.restored, target)
        path = target/relative
        before = pin(path)
        if operation == "append_space":
            path.write_bytes(path.read_bytes()+b" ")
        else:
            changed = doc(path)
            row = next(r for r in changed["files"] if r["redactions"])
            row["original"]["sha256"] = "0"*64
            path.write_text(json.dumps(changed, indent=2, sort_keys=True)+"\n")
        try:
            verify_restored(target, lock)
        except ValueError as exc:
            need(str(exc).startswith(expected), "expected negative rejection")
            negatives.append({"case": name, "target": relative, "before": before, "after": pin(path),
                              "rejected": True, "exception_type": type(exc).__name__, "message": str(exc)})
        else:
            raise ValueError("negative control accepted")
    (args.output/"NEGATIVE_CONTROLS.json").write_text(json.dumps(negatives, indent=2, sort_keys=True)+"\n")
    need({p.name: pin(p) for p in sorted(source.iterdir()) if p.is_file()} == frozen,
         "review source unchanged")
    verified = verify_restored(args.restored, lock)
    result = {"schema": "hepta.native-memory-gate-public-replay.run.v1", "passed": True,
              "source_freeze": pin(args.output/"PREEXECUTION_FREEZE.json"),
              "review_result": pin(args.output/"REVIEW_RESULT.json"), "restore_receipt": pin(receipt),
              "legacy_expected_failure": "build binding", "legacy_source_and_result_unchanged": True,
              "negative_controls_rejected": len(negatives), "public_inputs": verified,
              "total_saved_native_calls_replayed": 100329, "new_native_calls": 0,
              "new_training_steps": 0, "new_evaluation_population": False,
              "python": platform.python_version(), "platform": platform.system()+" "+platform.machine(),
              "wall_seconds": time.perf_counter()-started}
    (args.output/"RESULT.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    print(json.dumps({"passed": True, "saved_calls_replayed": 100329, "negative_controls": len(negatives),
                      "new_native_calls": 0, "new_training_steps": 0, "wall_seconds": result["wall_seconds"]}))


if __name__ == "__main__":
    main()
