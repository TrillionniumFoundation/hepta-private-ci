"""Load explicit, immutable research dependencies without copying them into main."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys

RESEARCH_COMMIT = "f63b4febf734fef99fd8b29e337b3e0ca1fe74a0"
DIRECTORIES = ("cell-system-integration", "cell-complementarity", "cell-joint-adoption",
               "cell-policy-evolution", "cell-hia-state-integration", "cell-hia-local-credit",
               "cell-hia-head-learning")
DEPENDENCIES = (
    "cell-system-integration/owner_data.py", "cell-system-integration/cutover.py", "cell-system-integration/serve.py",
    "cell-complementarity/models.py", "cell-complementarity/task.py", "cell-complementarity/UPSTREAM.json",
    "cell-joint-adoption/joint_owner.py", "cell-joint-adoption/joint_consumer.py", "cell-joint-adoption/source_pin.py",
    "cell-policy-evolution/policy_owner.py", "cell-hia-state-integration/hia_state.py",
    "cell-hia-local-credit/native_score.py", "cell-hia-local-credit/score_q24.hepta",
    "cell-hia-head-learning/native_update.py", "cell-hia-head-learning/experiment.py",
    "cell-hia-head-learning/run.py", "cell-hia-head-learning/README.md", "cell-hia-head-learning/PROTOCOL.json",
    "cell-role-identifiability/EXECUTION_MANIFEST.json", "cell_biomimetic_kernel/state_q24.hepta",
    "cell_biomimetic_kernel/vector_state_q24.hepta",
)
PACKAGE_FILES = ("bootstrap.py", "frozen_candidate.py", "policy_path.py", "run.py", "PROTOCOL.json", "README.md")


def load(research_root, upstream_source, *, source_commit=None, development=False):
    research, upstream = Path(research_root).resolve(), Path(upstream_source).resolve()
    actual = subprocess.check_output(["git", "-C", str(research), "rev-parse", "HEAD"], text=True).strip()
    if actual != RESEARCH_COMMIT:
        raise ValueError("research-root must be the fixed f63b4feb snapshot")
    files = {}
    for name in DEPENDENCIES:
        relative = "qualification/" + name
        current = (research / relative).read_bytes()
        committed = subprocess.check_output(["git", "-C", str(research), "show", RESEARCH_COMMIT + ":" + relative])
        if current != committed:
            raise ValueError("research dependency differs from its fixed Git object: " + relative)
        files["research/" + relative] = hashlib.sha256(current).hexdigest()
    sys.path.insert(0, str(upstream / "scripts"))
    for directory in DIRECTORIES:
        sys.path.append(str(research / "qualification" / directory))
    from source_pin import verify_source
    source = verify_source(upstream)
    manifest = json.loads((research / "qualification/cell-role-identifiability/EXECUTION_MANIFEST.json").read_text())
    files.update({"upstream/" + item["path"]: item["sha256"] for item in manifest["source_files"]})
    package = Path(__file__).resolve().parent
    if not development and (not source_commit or len(source_commit) != 40 or any(c not in "0123456789abcdef" for c in source_commit)):
        raise ValueError("formal engineering execution requires an exact published source commit")
    for name in PACKAGE_FILES:
        current = (package / name).read_bytes()
        if not development:
            committed = subprocess.check_output(["git", "-C", str(package.parents[1]), "show",
                source_commit + ":qualification/cell-native-policy-consumer/" + name])
            if current != committed:
                raise ValueError("package source differs from its frozen Git commit: " + name)
        files["package/" + name] = hashlib.sha256(current).hexdigest()
    return {"research_commit": RESEARCH_COMMIT, "upstream_commit": source["commit"], "files": files,
            "package_source_commit": source_commit, "committed_package_inputs_required": not development,
            "development_only": development,
            "roots": {"research": str(research), "upstream": str(upstream), "package": str(package)}}


def verify(record):
    for name, expected in record["files"].items():
        kind, relative = name.split("/", 1)
        if hashlib.sha256((Path(record["roots"][kind]) / relative).read_bytes()).hexdigest() != expected:
            raise ValueError("execution source changed: " + name)
