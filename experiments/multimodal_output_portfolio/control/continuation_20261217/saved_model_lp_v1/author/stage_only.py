#!/usr/bin/env python3
"""ROOT-only metadata stage; copies frozen bytes, never imports candidate code."""
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import time

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-signed-kappa-lp-data-v1")
INPUT_SHA = "777d786718e6afb7d5a2f70f547d30af21d24356347c3ff178b5c73a6b2ca9f9"
SOURCE_SHA = "96376d1ccccb13bb4b0c788de8823f15c335acf6c22ea5195fe6a4062a747474"
NAMES = (
    "source/solve_saved_model.py", "inputs/INPUT.json", "inputs/FIXED_MENU.json",
    "inputs/WORK_BUDGET.json", "inputs/FINITE_PROPOSAL.json", "inputs/REPRESENTED_MODEL.json",
    "inputs/RECEPTION_RESULT.json", "inputs/PRODUCER_ARTIFACT_MANIFEST.json",
)
START = time.monotonic()
CHECKS = 0


def need(ok, label):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise ValueError(label)
    if time.monotonic() - START > 20:
        raise RuntimeError("fixed metadata wall bound")


def digest(body):
    return {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(body)).encode("ascii") + b"\0" + body).hexdigest()}


def reject(value):
    raise ValueError("nonfinite JSON")


def decode(raw):
    return json.loads(raw, parse_constant=reject)


def canonical(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))+"\n").encode("ascii")


def regular(path, size):
    need(path.is_file() and not path.is_symlink(), "regular source file")
    need(path.stat().st_size == size and size <= 2097152, "fixed byte size")
    return path.read_bytes()


def main():
    envelope_raw = sys.stdin.buffer.read(1048577)
    need(len(envelope_raw) <= 1048576, "metadata envelope <=1MiB")
    envelope = decode(envelope_raw)
    need(envelope["schema"] == "single-highs-ds-signed-kappa-data-lp.v1.stage-envelope", "stage schema")
    need(envelope["task_root"] == str(ROOT), "new fixed task root")
    need(os.getuid() == 1000 and ROOT.parent.resolve() == Path("/home/qian-qi/HeptaRuntimeTasks"),
         "original user and task parent")
    items = envelope["files"]
    need([item["relative_path"] for item in items] == list(NAMES), "all8 fixed file positions")
    need(not ROOT.exists() and not ROOT.is_symlink(), "exclusive new task root")
    prepared = []
    for item in items:
        name = item["relative_path"]
        rel = Path(name)
        need(len(rel.parts) == 2 and rel.parts[0] in ("source", "inputs")
             and rel.name not in (".", ".."), "flat fixed paths")
        if "text" in item:
            need("copy_from" not in item and isinstance(item["text"], str), "one text source")
            body = item["text"].encode("utf-8")
        else:
            need("copy_from" in item, "one original file source")
            original = Path(item["copy_from"])
            need(original.is_absolute() and original.resolve() == original, "resolved original input path")
            body = regular(original, item["bytes"])
        actual = digest(body)
        need(all(actual[k] == item[k] for k in actual), "full input identity")
        prepared.append((item, body))
    source_raw, input_raw = prepared[0][1], prepared[1][1]
    need(hashlib.sha256(source_raw).hexdigest() == SOURCE_SHA, "one fixed whole scientific source")
    need(hashlib.sha256(input_raw).hexdigest() == INPUT_SHA, "one fixed whole INPUT")
    cfg = decode(input_raw)
    need(cfg["schema"] == "single-highs-ds-signed-kappa-data-lp.v1.input", "input schema")
    need(cfg["source"]["sha256"] == SOURCE_SHA, "self source pin")
    need(cfg["runtime_root_from"] == "input_parent_parent", "portable root convention")
    fixed_roles = ("proposal", "model", "reception", "manifest")
    for role, (item, body) in zip(fixed_roles, prepared[4:]):
        pin = cfg["inputs"][role]
        need(pin["relative_path"] == item["relative_path"]
             and all(pin[k] == item[k] for k in ("bytes", "sha256", "git_blob")), "original role binding")
        need(item["copy_from"] == pin["origin_path"], "fixed observed old input path")
    need(sum(len(body) for _, body in prepared) <= 2097152, "fixed total stage bytes")
    ROOT.mkdir(mode=0o700)
    for folder in ("source", "inputs", "tmp", "work"):
        (ROOT/folder).mkdir(mode=0o700)
    written = []
    for item, body in prepared:
        path = ROOT/item["relative_path"]
        with path.open("xb") as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
        path.chmod(0o600)
        post = regular(path, len(body))
        need(post == body and digest(post)["sha256"] == item["sha256"], "full staged readback")
        written.append({"relative_path": item["relative_path"], **digest(post)})
    for item, original_body in prepared[4:]:
        again = regular(Path(item["copy_from"]), item["bytes"])
        need(again == original_body, "original data postimage")
    need(not (ROOT/"work"/"actual_one").exists(), "no science output created")
    receipt = {"schema": "single-highs-ds-signed-kappa-data-lp.v1.metadata-stage",
        "normal": True, "files": written, "file_count": 8,
        "payload_bytes": sum(item["bytes"] for item in written),
        "source_sha256": SOURCE_SHA, "input_sha256": INPUT_SHA,
        "envelope": digest(envelope_raw), "checks": CHECKS,
        "wall_seconds": time.monotonic()-START, "scientific_source_imports": 0,
        "AST_or_compile_calls": 0, "solver_model_VJP_codec_calls": 0,
        "scipy_installed_or_science_ready_claimed": False}
    raw = canonical(receipt)
    need(len(raw) <= 65536, "bounded stage receipt")
    with (ROOT/"ROOT_STAGE.json").open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    print(raw.decode("ascii"), end="", flush=True)


def alarm(signum, frame):
    raise RuntimeError("metadata stage alarm")


if __name__ == "__main__":
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, 22)
    try:
        main()
    except Exception as error:
        print(canonical({"normal": False, "error_type": type(error).__name__,
            "error": str(error), "known_checks": CHECKS, "scientific_calls": 0}).decode("ascii"),
            end="", flush=True)
        sys.exit(1)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
