"""Bind each next data stage to reproducible decisions on earlier dates only.

No network operations occur here. A freeze must identify the actual published
ridge fit, complete earlier data receipts, and the pinned native experiment.
An arbitrary collection of hashed files cannot authorize another stage.
"""

import argparse
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

import input_guard

if not __debug__:
    raise RuntimeError("the frozen comparison requires Python assertions")

HERE = Path(__file__).resolve().parent
STAGES = (list(input_guard.FIT_DAYS), [15, 16, 19, 20], [21, 22, 23, 26, 27, 28, 29, 30])
SCHEMA = "hepta.wsp.r21.october.freeze.v1"
RUNTIME_LOCK_SHA256 = "86edc10becb946d9c20bd5a2a6793b5c208ee5813815b61cbef8ce13b6ad432c"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def publish_new(path, body):
    """Publish one complete byte string atomically without replacing a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".wsp-stage-", delete=False) as f:
            temporary = Path(f.name)
            f.write(body)
            f.flush()
            os.fsync(f.fileno())
        os.link(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def frozen_artifacts(document, stage, root):
    roles = {"stage0_receipt", "ci_fit", "runtime_fit"}
    if stage == 2:
        roles.update(("stage1_receipt", "ci_choice", "runtime_veto"))
    require(document.get("schema") == SCHEMA and document.get("next_stage") == stage,
            "freeze schema or stage differs")
    require(isinstance(document.get("artifacts"), dict) and set(document["artifacts"]) == roles,
            "freeze requires exact named decision and data artifacts")
    result = {}
    for role in sorted(roles):
        item = document["artifacts"][role]
        require(set(item) == {"path", "sha256"}, "invalid artifact binding")
        path = Path(item["path"])
        require(path.is_absolute() and path.is_file(), "frozen artifact is not an absolute file")
        if role.startswith("stage"):
            require(path.resolve() == (root / (role[:6] + ".json")).resolve(),
                    "prior receipt belongs to another data directory")
        body = path.read_bytes()
        require(sha(body) == item["sha256"], "frozen study artifact changed")
        result[role] = (path, body)
    require(sha(result["ci_fit"][1]) == input_guard.PINNED["october/fit.json"],
            "ridge fit is not the published eight-date fit")
    return result


def verify_receipt(root, stage, decoder, exposure=None):
    """Rebuild a complete earlier stage from actual hourly bytes and NPZ."""
    path = root / f"stage{stage}.json"
    body = path.read_bytes()
    record = json.loads(body)
    require(record.get("stage") == stage and record.get("complete") is True,
            "prior stage is not complete")
    require(record.get("decoder") == input_guard.PINNED["chronology/bi5_r13.py"],
            "prior decoder differs")
    require([row["day"] for row in record["days"]] == STAGES[stage], "prior stage date inventory")
    data = {}
    for row in record["days"]:
        day = row["day"]
        names = [f"2026/09/{day:02}/{hour:02}h_ticks.bi5" for hour in range(5, 16)]
        require([hour["path"] for hour in row["hours"]] == names, "prior hour inventory")
        for hour in row["hours"]:
            raw = (root / hour["path"]).read_bytes()
            require(hour.get("complete") is True and sha(raw) == hour["sha256"]
                    and len(raw) == hour["bytes"], "prior raw hour changed")
        panels, audit = decoder.build(root / f"2026/09/{day:02}", f"2026-10-{day:02}")
        require(not audit["missing_hours"] and len(audit["hours"]) == 11, "incomplete prior decoded day")
        for hour in row["hours"]:
            decoded = audit["hours"][str(int(hour["path"].split("/")[-1][:2]))]
            require(decoded["sha256"] == hour["sha256"] and decoded["bytes"] == hour["bytes"],
                    "prior hourly receipt and decoded bytes differ")
        require(canonical(audit) == canonical(row["audit"]), "prior decoded audit differs")
        npz = (root / f"{day:02}.npz").read_bytes()
        require(sha(npz) == row["npz_sha256"], "prior NPZ changed")
        expected = {clock + "_" + field for clock in panels for field in panels[clock]}
        with np.load(io.BytesIO(npz), allow_pickle=False) as archive:
            require(len(archive.files) == len(expected) and set(archive.files) == expected,
                    "prior NPZ inventory differs")
            for clock, panel in panels.items():
                input_guard.validate_panel(panel, day, clock)
                for field, value in panel.items():
                    actual = archive[clock + "_" + field]
                    require(actual.dtype == value.dtype and actual.shape == value.shape
                            and np.array_equal(actual, value, equal_nan=True), "prior decoded NPZ differs")
        data[f"{day:02}.npz"] = row["npz_sha256"]
    if stage:
        attempt_body = (root / f"stage{stage}.attempt.json").read_bytes()
        attempt = json.loads(attempt_body)
        require(attempt["stage"] == stage and record["freeze_sha256"] == attempt["freeze_sha256"],
                "prior stage was not collected under its first exposure identity")
        require(sha(attempt_body) == record["attempt_sha256"], "prior attempt identity differs")
        require(exposure is not None, "prior stage requires its expected first-exposure bindings")
        expected_attempt = attempt_record(stage, {**exposure, "freeze_sha256": record["freeze_sha256"]},
                                          input_guard.PINNED["chronology/bi5_r13.py"])
        require(attempt == expected_attempt, "prior stage was exposed under another fit or code identity")
    require(path.read_bytes() == body, "prior receipt changed during verification")
    return {"receipt_sha256": sha(body), "data_sha256": data}


def verify_runtime_files(root):
    body = (HERE / "runtime_lock.json").read_bytes()
    require(sha(body) == RUNTIME_LOCK_SHA256, "native source lock differs")
    lock = json.loads(body)
    root = Path(root).resolve(strict=True)
    for name, digest in lock["files"].items():
        path = root / name
        require(path.resolve().is_relative_to(root) and sha(path.read_bytes()) == digest,
                "native comparison source or build differs: " + name)
    return root


def load_runtime(root):
    root = verify_runtime_files(root)
    require(not any(name in sys.modules for name in ("native", "oracle")),
            "native verification requires a fresh process, not cached modules")
    sys.path.insert(0, str(root))
    spec = importlib.util.spec_from_file_location("r21_native_trial", root / "trial.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify_native(runtime_root, phase, fit_file, data_folder, comparison, veto_file=None):
    """A fresh interpreter pins the code and first-loads the exact shared library."""
    runtime_root = verify_runtime_files(runtime_root)
    args = [sys.executable, "-B", str(Path(__file__).resolve()), "--native-worker",
            str(runtime_root), phase, str(fit_file), str(data_folder), str(comparison)]
    if veto_file is not None:
        args.append(str(veto_file))
    result = subprocess.run(args, capture_output=True, text=True, timeout=120)
    require(result.returncode == 0, "native decision verification failed: " + result.stderr[-2500:])
    verify_runtime_files(runtime_root)
    return json.loads(result.stdout)


def verify_freeze(path, stage, root, decoder):
    require(stage in (1, 2) and path is not None, "later stages need an exact decision freeze")
    root, path = Path(root).resolve(), Path(path)
    body = path.read_bytes()
    document = json.loads(body)
    artifacts = frozen_artifacts(document, stage, root)
    guard, _, locked = input_guard.load_verified_fit(root, raw_root=root)
    earlier = verify_receipt(root, 0, decoder)
    require(earlier["receipt_sha256"] == sha(artifacts["stage0_receipt"][1]), "stage0 binding differs")
    comparison = input_guard.PRIOR / "october"
    if stage == 1:
        native = verify_native(document["runtime_root"], "fit", artifacts["runtime_fit"][0], root, comparison)
        native_role = "runtime_fit"
    else:
        exposure = {"prior_data_sha256": earlier["data_sha256"],
                    "native_receipt_sha256": sha(artifacts["runtime_fit"][1]),
                    "published_fit_sha256": input_guard.PINNED["october/fit.json"]}
        selection = verify_receipt(root, 1, decoder, exposure)
        require(selection["receipt_sha256"] == sha(artifacts["stage1_receipt"][1]), "stage1 binding differs")
        earlier["data_sha256"].update(selection["data_sha256"])
        choice = json.loads(artifacts["ci_choice"][1])
        require(choice == locked.lock(root)[0], "ridge choice does not reproduce the first twelve dates")
        native = verify_native(document["runtime_root"], "veto", artifacts["runtime_fit"][0],
                               root, comparison, artifacts["runtime_veto"][0])
        native_role = "runtime_veto"
    require(native["verified"] is True and native["receipt_sha256"] == sha(artifacts[native_role][1]),
            "native decision binding differs")
    require(native["data_sha256"] == earlier["data_sha256"], "native and decoded input identities differ")
    for source, snapshot in artifacts.values():
        require(source.read_bytes() == snapshot, "frozen artifact changed during verification")
    require(path.read_bytes() == body, "freeze changed during verification")
    return {"freeze_sha256": sha(body), "stage": stage,
            "prior_data_sha256": earlier["data_sha256"],
            "published_fit_sha256": input_guard.PINNED["october/fit.json"],
            "native_receipt_sha256": native["receipt_sha256"],
            "fit_guard_passed": guard["raw_hour_sha256_verified"]}


def attempt_record(stage, proof, decoder_sha):
    return {"schema": "hepta.wsp.r21.october.attempt.v1", "stage": stage,
              "freeze_sha256": proof["freeze_sha256"] if proof else None,
              "prior_data_sha256": proof["prior_data_sha256"] if proof else {},
              "native_receipt_sha256": proof["native_receipt_sha256"] if proof else None,
              "published_fit_sha256": proof["published_fit_sha256"] if proof else None,
              "runtime_lock_sha256": RUNTIME_LOCK_SHA256,
              "decoder_sha256": decoder_sha,
              "collector_sha256": sha((HERE / "collect.py").read_bytes()),
              "gate_sha256": sha(Path(__file__).read_bytes())}


def begin_attempt(root, stage, proof, decoder_sha):
    """After first exposure, a retry must retain the same code and decisions."""
    path = root / f"stage{stage}.attempt.json"
    record = attempt_record(stage, proof, decoder_sha)
    body = canonical(record)
    if path.exists():
        require(path.read_bytes() == body, "retry would change a previously exposed study")
    else:
        publish_new(path, body)
    return sha(body)


def main():
    parser = argparse.ArgumentParser(description="Freeze verified decisions before downloading a later stage")
    parser.add_argument("root", type=Path)
    parser.add_argument("stage", type=int, choices=(1, 2))
    parser.add_argument("--runtime-root", required=True, type=Path)
    parser.add_argument("--runtime-fit", required=True, type=Path)
    parser.add_argument("--runtime-veto", type=Path)
    parser.add_argument("--ci-choice", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    paths = {"stage0_receipt": args.root / "stage0.json",
             "ci_fit": input_guard.PRIOR / "october/fit.json", "runtime_fit": args.runtime_fit}
    if args.stage == 2:
        require(args.runtime_veto is not None and args.ci_choice is not None, "stage2 needs both choices")
        paths.update(stage1_receipt=args.root / "stage1.json", runtime_veto=args.runtime_veto,
                     ci_choice=args.ci_choice)
    else:
        require(args.runtime_veto is None and args.ci_choice is None, "stage1 cannot use later decisions")
    document = {"schema": SCHEMA, "next_stage": args.stage,
                "runtime_root": str(args.runtime_root.resolve()),
                "artifacts": {role: {"path": str(path.resolve()), "sha256": sha(path.read_bytes())}
                              for role, path in paths.items()}}
    import collect
    with tempfile.TemporaryDirectory(prefix="wsp-freeze-") as temporary:
        candidate = Path(temporary) / "freeze.json"
        frozen_body = canonical(document)
        candidate.write_bytes(frozen_body)
        proof = verify_freeze(candidate, args.stage, args.root, collect.load_decoder())
        require(sha(frozen_body) == proof["freeze_sha256"], "verified freeze bytes differ")
        publish_new(args.output, frozen_body)
    print(json.dumps({**proof, "path": str(args.output.resolve())}, indent=1))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--native-worker":
        runtime, phase, fit_file, folder, comparison = sys.argv[2:7]
        trial = load_runtime(runtime)
        if phase == "fit" and len(sys.argv) == 7:
            proof = trial.verify_fit_receipt(Path(fit_file), Path(folder), Path(comparison))
        elif phase == "veto" and len(sys.argv) == 8:
            proof = trial.verify_veto_receipt(Path(sys.argv[7]), Path(fit_file), Path(folder), Path(comparison))
        else:
            raise ValueError("invalid native verification phase")
        print(json.dumps(proof, allow_nan=False))
    else:
        main()
