"""Create qualification-only source/evidence without changing any source branch."""

from collections import OrderedDict
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile


ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT / "hepta_episode_work"
WORK = ROOT / "episode_work"
BASE = "3ffe1e370c2759322f6598b1221e11e7521f4c8e"
OUT = REPO / "qualification/decentralized-cell-learning-20261209-4379/episode_pipeline"
INT = "codex-rs/hepta-intelligence/"
LED = "codex-rs/hepta-learning-ledger/"


def git(*args, data=None, index=None):
    env = os.environ.copy()
    if index is not None:
        env["GIT_INDEX_FILE"] = str(index)
    return subprocess.run(["git", "-C", str(REPO), *args], input=data,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          env=env, check=True).stdout


def digest(data):
    return hashlib.sha256(data).hexdigest()


def archive(path, entries):
    with path.open("xb") as target:
        with gzip.GzipFile(filename="", fileobj=target, mode="wb", mtime=0, compresslevel=9) as packed:
            with tarfile.open(fileobj=packed, mode="w") as tar:
                for name, raw in sorted(entries.items()):
                    info = tarfile.TarInfo(name)
                    info.size, info.mode = len(raw), 0o644
                    tar.addfile(info, io.BytesIO(raw))


def main():
    assert git("rev-parse", "HEAD").decode().strip() == BASE
    OUT.mkdir(parents=True, exist_ok=False)
    (OUT / "patches").mkdir()
    (OUT / "validation").mkdir()
    source = {}
    for directory in (REPO / INT, REPO / LED):
        for path in directory.rglob("*.rs"):
            relative = path.relative_to(REPO).as_posix()
            tracked = subprocess.run(["git", "-C", str(REPO), "cat-file", "-e", f"{BASE}:{relative}"], capture_output=True).returncode == 0
            if not tracked or git("show", f"{BASE}:{relative}") != path.read_bytes():
                source[relative] = path.read_bytes()
    assert len(source) == 14
    for relative, raw in source.items():
        target = OUT / "source" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)

    initial_lib = git("show", BASE + ":" + INT + "src/lib.rs").decode()
    first_lib = initial_lib.replace("mod evaluated_shadow;", "#[cfg(test)]\nmod cell_head_evaluation_test_support;\nmod cell_head_policy_artifact;\nmod evaluated_shadow;", 1)
    codec_exports = "".join(line + "\n" for line in source[INT + "src/lib.rs"].decode().splitlines()
                            if line.startswith("pub use cell_head_policy_artifact::"))
    first_lib = first_lib.replace("pub use evaluated_shadow::EvaluatedShadowError;", codec_exports + "pub use evaluated_shadow::EvaluatedShadowError;", 1)
    provider = source[INT + "src/cell_head_holdout.rs"]
    trailer = b'\n#[cfg(test)]\n#[path = "cell_head_holdout_tests.rs"]\nmod tests;\n'
    assert provider.endswith(trailer)
    stages = [
        ("01_real_cell_head_codec", {
            **{INT + "src/" + name: source[INT + "src/" + name] for name in
               ["cell_head_policy_artifact.rs", "cell_head_policy_artifact_tests.rs", "cell_head_evaluation_test_support.rs"]},
            INT + "src/lib.rs": first_lib.encode()}),
        ("02_actual_holdout_provider", {
            INT + "src/cell_head_holdout.rs": provider[:-len(trailer)] + b"\n",
            INT + "src/cell_head_holdout_digest.rs": source[INT + "src/cell_head_holdout_digest.rs"],
            INT + "src/lib.rs": source[INT + "src/lib.rs"]}),
        ("03_provider_integration_controls", {
            **{INT + "src/" + name: source[INT + "src/" + name] for name in
               ["cell_head_holdout.rs", "cell_head_holdout_tests.rs", "cell_head_holdout_test_support.rs"]}}),
        ("04_sealed_owner_episode_projection", {name: raw for name, raw in source.items() if name.startswith(LED)}),
        ("05_actual_artifact_replay_cli", {INT + "examples/cell_head_policy_replay.rs": source[INT + "examples/cell_head_policy_replay.rs"]}),
    ]
    history = []
    with tempfile.TemporaryDirectory(prefix="episode-qualification-index-", dir=WORK) as temp:
        index = Path(temp) / "build-index"
        check = Path(temp) / "apply-index"
        git("read-tree", BASE, index=index)
        previous = git("write-tree", index=index).decode().strip()
        for name, updates in stages:
            for relative, raw in updates.items():
                blob = git("hash-object", "-w", "--stdin", data=raw).decode().strip()
                git("update-index", "--add", "--cacheinfo", f"100644,{blob},{relative}", index=index)
            tree = git("write-tree", index=index).decode().strip()
            patch = git("diff", "--binary", "--full-index", previous, tree)
            target = OUT / "patches" / (name + ".patch")
            target.write_bytes(patch)
            numstat = git("diff", "--numstat", previous, tree).decode()
            changed = sum(int(add) + int(remove) for add, remove, _ in (line.split("\t", 2) for line in numstat.splitlines()))
            assert changed <= 800
            history.append({"name": name, "before_tree": previous, "after_tree": tree,
                            "changed_lines": changed, "patch_sha256": digest(patch), "numstat": numstat})
            previous = tree
        full = git("diff", "--binary", "--full-index", BASE, previous)
        (OUT / "patches" / "complete_source.patch").write_bytes(full)
        git("read-tree", BASE, index=check)
        for name, _ in stages:
            patch = (OUT / "patches" / (name + ".patch")).read_bytes()
            git("apply", "--cached", "--check", data=patch, index=check)
            git("apply", "--cached", data=patch, index=check)
        assert git("write-tree", index=check).decode().strip() == previous
        git("read-tree", BASE, index=check)
        git("apply", "--cached", "--check", data=full, index=check)
        git("apply", "--cached", data=full, index=check)
        assert git("write-tree", index=check).decode().strip() == previous
        for relative, raw in source.items():
            assert git("show", f"{previous}:{relative}") == raw
    source_manifest = {"schema": "hepta.episode-source-qualification.v1", "base_commit": BASE,
                       "base_tree": git("rev-parse", BASE + "^{tree}").decode().strip(),
                       "final_source_tree": previous, "review_stages": history,
                       "staged_and_complete_patches_apply_to_same_tree": True,
                       "cargo_lock_sha256": digest((REPO / "codex-rs/Cargo.lock").read_bytes()),
                       "files": [{"path": name, "bytes": len(raw), "lines": len(raw.splitlines()),
                                  "sha256": digest(raw)} for name, raw in sorted(source.items())]}
    (OUT / "SOURCE_MANIFEST.json").write_text(json.dumps(source_manifest, indent=2) + "\n")
    shutil.copytree(WORK / "linux_validation_v1", OUT / "validation" / "raw_logs")
    receipts = [
        "BUILD_V1_START.json", "BUILD_V1_STATUS.json", "GATES_V1_START.json", "GATES_V1_STATUS.json",
        "EPISODE_V1_START.json", "EPISODE_V1_FAILURE_TAIL.json", "EPISODE_V2_START.json", "EPISODE_V2_STATUS.json",
        "ARTIFACT_REPLAY_V1_START.json", "ARTIFACT_REPLAY_V1_STATUS.json", "ARTIFACT_EVIDENCE_PACK_START.json", "ARTIFACT_EVIDENCE_PACK_STATUS.json",
        "EXACT_BASE_SETUP_START.json", "EXACT_BASE_SETUP_STATUS.json", "EXACT_BASE_SETUP_FAILURE_READ.json",
        "EXACT_SOURCE_STAGE_V2_START.json", "EXACT_SOURCE_STAGE_V3_START.json", "EXACT_SOURCE_STAGE_V3_STATUS.json",
        "EXACT_SOURCE_STAGE_V3_READ.json", "BUILD_SOURCE_MANIFEST_V1.json", "MATERIALIZER_FORMAT_DIFF.txt",
    ]
    archive(OUT / "validation" / "PROCESS_RECEIPTS.tar.gz", {name: (WORK / name).read_bytes() for name in receipts})
    snapshots = ["BUILD_SOURCE_V1.json", "EPISODE_SOURCE_V1.json", "EPISODE_SOURCE_V2.json", "CODEC_REPLAY_SOURCE_V1.json", "EXACT_BUILD_TREE_MANIFEST.json"]
    archive(OUT / "validation" / "EXACT_SOURCE_SNAPSHOTS.tar.gz", {name: (WORK / name).read_bytes() for name in snapshots})
    for source_name, target_name in [
        ("ACTUAL_EVIDENCE.tar.gz", "actual_model/ACTUAL_EVIDENCE.tar.gz"),
        ("ACTUAL_EVIDENCE_MANIFEST.json", "actual_model/ACTUAL_EVIDENCE_MANIFEST.json"),
        ("actual_policy_replay_v1/RESULT.json", "actual_model/RESULT.json"),
        ("run_actual_policy_replay.py", "actual_model/run_actual_policy_replay.py"),
        ("review_q24_robust_controls.py", "independent_review/review_q24_robust_controls.py"),
        ("ROBUST_INDEPENDENT_CONTROLS_V1.json", "independent_review/ROBUST_INDEPENDENT_CONTROLS_V1.json"),
        ("IDENTITY_CONTROLS_LP_V1.json", "independent_review/IDENTITY_CONTROLS_LP_V1.json"),
        ("IDENTITY_CONTROLS_SLSQP_V1.json", "independent_review/IDENTITY_CONTROLS_SLSQP_V1.json"),
    ]:
        target = OUT / target_name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(WORK / source_name, target)
    print(json.dumps({"output": str(OUT), "source_files": len(source),
                      "stages": [(row["name"], row["changed_lines"]) for row in history],
                      "combined_patch_sha256": digest(full), "patch_apply_verification": "passed"}))


if __name__ == "__main__":
    main()
