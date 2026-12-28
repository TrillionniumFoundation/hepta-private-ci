"""One bounded observation using an existing ROG environment and frozen model files."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import traceback
import zipfile

SCIENCE_COMMIT = "fb041a61b1796128090b1babcad745d95bdfdc00"
SCIENCE_MANIFEST = "local_parameter_field_v1/actual_v1/MANIFEST.json"
SCIENCE_MANIFEST_SHA256 = "a1568e825cadb79e7324d4094e5864a430d26d24a6a25b55266cab365ca70dba"
PROFILE_SHA256 = "6bc335e57e100ab6deafb70ac9414f6a8da227dddde320aea529877abb514a76"
CORPUS_BLOB = "7dcb3a2d4cc3b48b6283dd46870bfeb78f88aac9"
CORPUS_BYTES = 1115394
TOTAL_SECONDS = 600
WORK_SECONDS = 560
ACTUAL_SECONDS = 120
LOGS = ("PREFLIGHT_STDOUT.txt", "PREFLIGHT_STDERR.txt", "SETUP_STDOUT.txt",
        "SETUP_STDERR.txt", "ACTUAL_STDOUT.txt", "ACTUAL_STDERR.txt")
FETCH = r'''import pathlib,sys,urllib.request
request=urllib.request.Request(sys.argv[1],headers={"User-Agent":"pft-frozen-local-field-rog-v1"})
with urllib.request.urlopen(request,timeout=30) as response: body=response.read((2<<20)+1)
if len(body)>2<<20: raise ValueError("frozen corpus envelope exceeds limit")
with pathlib.Path(sys.argv[2]).open("xb") as stream: stream.write(body)
'''


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--study-root", required=True, type=Path)
    parser.add_argument("--candidate-dir", required=True, type=Path)
    parser.add_argument("--model-path", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--expected-source-manifest-sha256", required=True)
    args = parser.parse_args()
    start = time.monotonic()
    deadline = start+WORK_SECONDS
    out = args.output.resolve()
    out.mkdir(exist_ok=False)
    for name in LOGS:
        (out/name).write_bytes(b"")
    (out/"FAILURE.private.txt").write_bytes(b"")
    record = {"schema": "pft.local-field.rog-actual-launcher.v1", "completed": False,
        "all_scientific_checks": False, "actual_process_launches": 0,
        "candidate_fits": 0, "package_installs": 0, "resource_limit_changes": 0,
        "automatic_retries": 0, "third_blob_download_attempts": 0,
        "third_blob_decoded": False, "scientific_source_commit": SCIENCE_COMMIT,
        "frozen_launcher_commit": args.frozen_commit,
        "total_seconds": TOTAL_SECONDS, "work_seconds": WORK_SECONDS,
        "finalization_reserve_seconds": TOTAL_SECONDS-WORK_SECONDS, "phases": []}

    def remaining():
        value = deadline-time.monotonic()
        if value <= 0:
            raise TimeoutError("shared work budget exhausted")
        return value

    def command(name, argv, cap, stdout, stderr, check=True):
        began = time.monotonic()
        row = {"name": name, "timeout_seconds": min(float(cap), remaining())}
        record["phases"].append(row)
        with (out/stdout).open("ab") as o, (out/stderr).open("ab") as e:
            try:
                result = subprocess.run(argv, stdout=o, stderr=e, cwd=out,
                    env=os.environ.copy(), timeout=row["timeout_seconds"])
                row["returncode"] = result.returncode
            except subprocess.TimeoutExpired:
                row["timed_out"] = True
                raise
            finally:
                row["wall_seconds"] = time.monotonic()-began
        if check and result.returncode != 0:
            raise RuntimeError(name+" returned nonzero; raw logs retained")
        return result.returncode

    try:
        if not re.fullmatch(r"[0-9a-f]{40}", args.frozen_commit):
            raise ValueError("published launcher commit required")
        if not re.fullmatch(r"[0-9a-f]{64}", args.expected_source_manifest_sha256):
            raise ValueError("published source manifest digest required")
        source = Path(__file__).resolve().parent
        manifest_raw = (source/"SOURCE_MANIFEST.json").read_bytes()
        if sha(manifest_raw) != args.expected_source_manifest_sha256:
            raise ValueError("launcher manifest differs")
        manifest = json.loads(manifest_raw)
        if set(manifest["source_sha256"]) != {"launcher.py", "preflight.py", "PROTOCOL_ZH.md"}:
            raise ValueError("launcher source inventory differs")
        for name, expected in manifest["source_sha256"].items():
            if sha((source/name).read_bytes()) != expected:
                raise ValueError("frozen launcher source differs: "+name)
        record["launcher_manifest_sha256"] = sha(manifest_raw)
        scientific_manifest = args.study_root/SCIENCE_MANIFEST
        if sha(scientific_manifest.read_bytes()) != SCIENCE_MANIFEST_SHA256:
            raise ValueError("scientific manifest differs")
        profile_raw = (args.study_root/"fresh64/RUNTIME_PROFILE.json").read_bytes()
        if sha(profile_raw) != PROFILE_SHA256:
            raise ValueError("runtime profile differs")
        profile = json.loads(profile_raw)
        os.environ.update(profile["environment_overrides"])
        record["environment_overrides"] = profile["environment_overrides"]
        preflight = out/"preflight"
        command("readonly_preflight", [sys.executable, "-I", "-B", str(source/"preflight.py"),
            "--study-root", str(args.study_root), "--candidate-dir", str(args.candidate_dir),
            "--model-path", str(args.model_path), "--output", str(preflight)],
            90, "PREFLIGHT_STDOUT.txt", "PREFLIGHT_STDERR.txt")
        readiness = json.loads((preflight/"PREFLIGHT.json").read_text())
        record["all_preflight_checks"] = readiness.get("all_preflight_checks") is True
        if not record["all_preflight_checks"]:
            raise ValueError("fixed environment and input readiness did not pass")
        if remaining() < 80:
            raise TimeoutError("insufficient remaining budget before third corpus")
        record["third_blob_download_attempts"] = 1
        url = "https://api.github.com/repos/karpathy/char-rnn/git/blobs/"+CORPUS_BLOB
        envelope_path = out/"corpus_blob.private.json"
        command("fetch_frozen_corpus", [sys.executable, "-I", "-B", "-c", FETCH,
            url, str(envelope_path)], 90, "SETUP_STDOUT.txt", "SETUP_STDERR.txt")
        envelope = json.loads(envelope_path.read_text())
        if envelope.get("sha") != CORPUS_BLOB or envelope.get("encoding") != "base64":
            raise ValueError("frozen corpus envelope differs")
        corpus = base64.b64decode("".join(envelope["content"].split()), validate=True)
        if len(corpus) != CORPUS_BYTES or envelope.get("size") != len(corpus):
            raise ValueError("frozen corpus byte count differs")
        if hashlib.sha1(("blob "+str(len(corpus))+"\0").encode()+corpus).hexdigest() != CORPUS_BLOB:
            raise ValueError("frozen corpus Git identity differs")
        corpus_path = out/"corpus.private.txt"
        corpus_path.write_bytes(corpus)
        record["third_blob_decoded"] = True
        record["corpus"] = {"git_blob": CORPUS_BLOB, "bytes": len(corpus), "sha256": sha(corpus)}
        actual_seconds = min(ACTUAL_SECONDS, int(remaining()-10))
        if actual_seconds < 1:
            raise TimeoutError("no actual observation budget remains")
        record["actual_seconds_requested"] = actual_seconds
        output = out/"actual_results"
        argv = [sys.executable, "-B", str(scientific_manifest.parent/"run.py"),
            "--manifest-sha256", SCIENCE_MANIFEST_SHA256,
            "--candidate-dir", str(args.candidate_dir), "--model-path", str(args.model_path),
            "--corpus", str(corpus_path), "--output", str(output), "--max-seconds", str(actual_seconds)]
        record["actual_process_launches"] = 1
        record["actual_returncode"] = command("actual_observations", argv, actual_seconds+5,
            "ACTUAL_STDOUT.txt", "ACTUAL_STDERR.txt", check=False)
        completion_path = output/"COMPLETION.json"
        if completion_path.is_file():
            completion = json.loads(completion_path.read_text())
            record["completed"] = completion.get("completed") is True
            record["all_scientific_checks"] = completion.get("all_scientific_checks") is True
        if record["actual_returncode"] != 0:
            raise RuntimeError("actual process returned nonzero; partial outputs retained")
    except BaseException as error:
        record["error_type"] = type(error).__name__
        record["error"] = str(error)
        (out/"FAILURE.private.txt").write_text(traceback.format_exc())
    finally:
        retained = [out/name for name in LOGS]+[out/"FAILURE.private.txt"]
        for directory in (out/"preflight", out/"actual_results"):
            if directory.is_dir():
                retained += sorted(p for p in directory.rglob("*") if p.is_file())
        inventory = [{"file": p.relative_to(out).as_posix(), "bytes": p.stat().st_size,
                      "sha256": sha(p.read_bytes())} for p in retained]
        save(out/"BUNDLE_FILES.json", inventory)
        with zipfile.ZipFile(out/"BUNDLE.private.zip", "x", compression=zipfile.ZIP_DEFLATED) as bundle:
            for path in retained:
                bundle.write(path, path.relative_to(out).as_posix())
            bundle.write(out/"BUNDLE_FILES.json", "BUNDLE_FILES.json")
        record["bundle"] = {"bytes": (out/"BUNDLE.private.zip").stat().st_size,
            "sha256": sha((out/"BUNDLE.private.zip").read_bytes())}
        record["logs"] = {name: {"bytes": (out/name).stat().st_size,
            "sha256": sha((out/name).read_bytes())} for name in LOGS}
        record["wrapper_wall_seconds"] = time.monotonic()-start
        record["wrapper_exceeded_work_budget"] = record["wrapper_wall_seconds"] > WORK_SECONDS
        save(out/"TASK_RECEIPT.json", record)
        print(json.dumps({key: record.get(key) for key in ("completed", "all_scientific_checks",
            "actual_process_launches", "third_blob_download_attempts", "error_type", "error",
            "wrapper_wall_seconds")}, sort_keys=True))


if __name__ == "__main__":
    main()
