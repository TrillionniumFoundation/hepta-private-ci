"""Replay the frozen offline and online scorers from three retained archives."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath
import platform
import subprocess
import sys
import tarfile
import time


RESEARCH = Path(__file__).resolve().parents[1]
CONTROLLER = RESEARCH / "generative_controller"
FROZEN_COMMIT = "aa7b639acd3b3708f004fc6ee0c9791af3797a39"
ARCHIVES = {
    "cohort": (
        "Hepta_NDU_Independent_Cohort_Originals_20261219.tar.xz",
        "48f9a44f06027ea5aaf63c3d0961992c0a16a794a3267688fc17975c83a43ef7",
    ),
    "online": (
        "Hepta_NDU_Online_Original_Execution_20261219.tar.xz",
        "9c4d1f8ae010948c5a27642dcca8d8acec2b9439ae56a859751a6b885ca73bb6",
    ),
    "critic": (
        "Hepta_NDU_Critic_Original_Fit_And_Decisions_20261219.tar.xz",
        "ee5a0e2feb71926879b0c57b379c0da7ee91b64b17a8c7a5353620ef0ada4af3",
    ),
}
SOURCES = (
    "score_online.py", "online_admission.py", "score_critic.py", "score_decisions.py",
    "freeze_decisions.py", "critic.py", "critic_data.py", "critic_inference.py",
    "online_v1/online_contract.py", "online_v1/run_cloud.py", "CRITIC_PLAN.json",
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def unpack(path, destination):
    """Copy regular members; reject links, duplicate names, and traversal."""
    destination.mkdir(parents=True, exist_ok=False)
    members = []
    seen = set()
    with tarfile.open(path, "r:xz") as archive:
        for item in archive.getmembers():
            name = PurePosixPath(item.name)
            if name.is_absolute() or ".." in name.parts or item.name in seen:
                raise ValueError("invalid archive member")
            seen.add(item.name)
            target = destination.joinpath(*name.parts)
            if item.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            if not item.isfile():
                raise ValueError("non-regular archive member")
            raw = archive.extractfile(item).read()
            if len(raw) != item.size:
                raise ValueError("incomplete archive member")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            members.append({"path": item.name, "bytes": len(raw), "sha256": digest(raw)})
    return members


def execute(name, script, arguments, out):
    command = [sys.executable, "-B", str(CONTROLLER / script), *map(str, arguments)]
    started = datetime.now(timezone.utc).isoformat()
    clock = time.perf_counter()
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    (out / (name + ".stdout.log")).write_text(result.stdout)
    (out / (name + ".stderr.log")).write_text(result.stderr)
    receipt = {
        "argv": command, "started_at_utc": started,
        "finished_at_utc": datetime.now(timezone.utc).isoformat(),
        "wall_seconds": time.perf_counter() - clock, "exit_code": result.returncode,
        "stdout_sha256": digest(result.stdout.encode()),
        "stderr_sha256": digest(result.stderr.encode()),
    }
    write(out / (name + "_EXECUTION.json"), receipt)
    if result.returncode:
        raise RuntimeError(name + " scoring failed; retained original logs")
    return receipt


def main():
    parser = argparse.ArgumentParser()
    for name in ("archives", "work", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    if args.work.exists() or args.out.exists():
        raise ValueError("work and output paths must both be new")
    sources = {}
    repo = RESEARCH.parents[1]
    for name in SOURCES:
        path = CONTROLLER / name
        frozen = subprocess.run(
            ["git", "show", FROZEN_COMMIT + ":" + path.relative_to(repo).as_posix()],
            cwd=repo, capture_output=True, check=True,
        ).stdout
        raw = path.read_bytes()
        if raw != frozen:
            raise ValueError("frozen scorer dependency changed: " + name)
        sources[name] = {"bytes": len(raw), "sha256": digest(raw)}
    identities = {}
    # Verify all archives before unpacking any one of them.
    for name, (filename, expected) in ARCHIVES.items():
        raw = (args.archives / filename).read_bytes()
        if digest(raw) != expected:
            raise ValueError("retained archive identity mismatch: " + name)
        identities[name] = {"filename": filename, "bytes": len(raw), "sha256": expected}
    args.out.mkdir(parents=True)
    args.work.mkdir(parents=True)
    for name, (filename, _) in ARCHIVES.items():
        identities[name]["members"] = unpack(args.archives / filename, args.work / name)
    write(args.out / "INPUT_VERIFICATION.json", {
        "schema": "hepta.ndu.frozen-score-inputs.v1", "archives": identities,
        "frozen_commit": FROZEN_COMMIT, "scorer_sources": sources,
        "reference_text_displayed": False, "new_model_calls": 0,
        "scoring_methods_or_policies_changed": False,
    })
    selection = args.work / "cohort/selection"
    online = args.work / "online/research/ndu_completion_20261219"
    critic = args.work / "critic"
    receipts = {}
    receipts["online"] = execute("ONLINE", "score_online.py", [
        "--artifacts", online / "continuation_runtime/generative_online_v1",
        "--bundle", online / "generative_controller/online_v1/frozen_bundle_v2",
        "--selection-manifest", selection / "SELECTION_MANIFEST.json",
        "--targets", selection / "scoring_only/TARGETS_sealed_test.json",
        "--out", args.out / "online",
    ], args.out)
    receipts["offline"] = execute("OFFLINE", "score_critic.py", [
        "--critics", critic / "actual_fit_v1/CRITICS.json",
        "--critics-fixed", critic / "actual_fit_v1/CRITICS_FIXED_BEFORE_TEST_SCORING.json",
        "--decisions", critic / "actual_decisions_v1/TEST_DECISIONS.json",
        "--decisions-fixed", critic / "actual_decisions_v1/TEST_DECISIONS_FIXED_BEFORE_SCORING.json",
        "--selection-manifest", selection / "SELECTION_MANIFEST.json",
        "--targets", selection / "scoring_only/TARGETS_sealed_test.json",
        "--out", args.out / "OFFLINE_SCORES.json",
    ], args.out)
    write(args.out / "EXECUTION_SUMMARY.json", {
        "schema": "hepta.ndu.frozen-score-replay.v1", "passed": True,
        "python": sys.version, "platform": platform.platform(), "commands": receipts,
        "source_sha256": digest(Path(__file__).read_bytes()), "frozen_commit": FROZEN_COMMIT,
        "new_model_calls": 0, "decoder_training_calls": 0,
        "online_policy_count": 3, "offline_policy_count": 23,
        "target_read_by_scorers_after_frozen_identity_checks": True,
        "target_content_displayed": False,
    })
    print(json.dumps({"passed": True, "new_model_calls": 0, "out": str(args.out)}))


if __name__ == "__main__":
    main()
