#!/usr/bin/env python3
"""Freeze the committed P01 source, inherited locked leaf and exact sole command."""
import argparse
import ast
import datetime
import hashlib
import json
import os
import stat
import subprocess
from pathlib import Path

BASE = "969885f9452c578c0ad4be3e431c18ff98a4dec4"
PRIOR_SHA = "cd5028b5ce6904a6620f7918379186d34110723192ada1f92634ec6c9e676e68"
LOCAL = "research/cell_federation/persistent_memory/online_head/prequential"
RIDGE = "research/cell_federation/persistent_memory/online_head/ridge"
CRATES = ("codex-rs/hepta-neuron/", "codex-rs/hepta-types/", "codex-rs/hepta-infer-core/")
TEST = "memory_model::ridge::rank_one::tests::prequential::p01_actual_prequential_quantization_can_defeat_exact_ftrl_transfer"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("regular single-link input required: " + str(path))
    data = path.read_bytes()
    identity = lambda value: (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
    if identity(before) != identity(path.lstat()):
        raise ValueError("input changed while reading")
    return data


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as output:
        output.write(data)
        output.flush()
        os.fsync(output.fileno())
    return {"path":str(path), "bytes":len(data), "sha256":sha(data)}


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--prior-freeze", type=Path, required=True)
    parser.add_argument("--review-root", type=Path, required=True)
    args = parser.parse_args()
    work, evidence = args.worktree, args.evidence_root
    if any(not p.is_absolute() for p in (work, evidence, args.prior_freeze, args.review_root)):
        raise ValueError("absolute source/evidence roots required")
    git = lambda *argv: subprocess.check_output(["git","-C",str(work),*argv], timeout=60)
    head = git("rev-parse","HEAD").decode().strip()
    if git("status","--porcelain=v1","--untracked-files=all"):
        raise ValueError("commit the complete reviewed source before freeze")
    prior_raw = read(args.prior_freeze)
    if sha(prior_raw) != PRIOR_SHA:
        raise ValueError("prior reviewed leaf freeze changed")
    prior = json.loads(prior_raw)
    tree = {}
    for entry in git("ls-tree","-r","-z","HEAD").split(b"\0"):
        if entry:
            metadata, name = entry.split(b"\t",1)
            mode, kind, oid = metadata.decode().split()
            if kind == "blob":
                tree[name.decode()] = (mode, oid)
    names = sorted(name for name in tree if name.startswith(CRATES))
    bounds = {row["path"] for row in prior["bound_files"]}
    bounds.update(name for name in tree if name.startswith(LOCAL + "/"))
    changed = set(git("diff","--name-only",BASE,head).decode().splitlines())
    allowed = {"codex-rs/hepta-neuron/src/memory_ridge_prequential_tests.rs",
               "codex-rs/hepta-neuron/src/memory_ridge_rank_one_tests.rs"}
    if any(name not in allowed and not name.startswith(LOCAL + "/") for name in changed):
        raise ValueError("P01 modifies an unreviewed production/dependency input")
    evidence.mkdir(mode=0o700)
    out = evidence / "source-freeze-v1"
    out.mkdir()
    def snapshot(name):
        mode, oid = tree[name]
        if mode not in ("100644","100755"):
            raise ValueError("unsupported source mode")
        raw = read(work / name)
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if blob != oid:
            raise ValueError("actual bytes differ from Git: " + name)
        saved = write(out / "source" / name, raw)
        return {"path":name,"bytes":len(raw),"sha256":sha(raw),"git_blob":oid,
                "mode":mode,"snapshot":saved["path"]}
    crate_files = [snapshot(name) for name in names]
    bound_files = [snapshot(name) for name in sorted(bounds)]
    for name in ("originals_v1.py","run_prequential_v1.py","prepare_sources_v1.py"):
        ast.parse(read(work / LOCAL / name), filename=name)
    by_name = {row["path"]:row for row in crate_files + bound_files}
    leaf_configs = []
    for row in prior["leaf_config_files"]:
        actual = by_name[row["source"]]
        if actual["bytes"] != row["bytes"] or actual["sha256"] != row["sha256"]:
            raise ValueError("reviewed leaf config bytes changed")
        leaf_configs.append({key:row[key] for key in ("source","destination","bytes","sha256")})
    external = []
    for path in sorted(args.review_root.rglob("*")):
        if path.is_file():
            data = read(path)
            saved = write(out / "original-review" / path.relative_to(args.review_root), data)
            external.append({"source":str(path),"bytes":len(data),"sha256":sha(data),"snapshot":saved["path"]})
    prior_copy = write(out / "PRIOR_RANK_ONE_FREEZE.json", prior_raw)
    leaf = evidence / "leaf-v1"
    gate = ["just","--justfile",str(work / "justfile"),"test","--manifest-path",
            str(leaf / "codex-rs/Cargo.toml"),"--locked","--offline","--release","--lib",
            "-p","codex-hepta-neuron","-E","test(=" + TEST + ")",
            "--success-output","immediate","--failure-output","immediate","--no-output-indent",
            "--status-level","all","--final-status-level","all","--test-threads","1","--retries","0"]
    identities = [["rustc","--version","--verbose"],["cargo","--version"],
                  ["cargo","nextest","--version"],["just","--version"]]
    patch = write(out / "SOURCE_REVIEW.patch", git("diff","--binary","--no-ext-diff",BASE,head,"--"))
    freeze = {"schema":"hepta.memory.prequential.source-freeze.v1",
        "status":"committed_sources_frozen_before_build_or_test",
        "created_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "base":BASE,"worktree":str(work),"worktree_head":head,
        "worktree_tree":git("rev-parse","HEAD^{tree}").decode().strip(),
        "crate_files":crate_files,"bound_files":bound_files,"leaf_config_files":leaf_configs,
        "prior_rank_one_freeze":prior_copy,"prior_leaf_configs_byte_identical":True,
        "original_review_files":external,"source_review_patch":patch,
        "exact_test":TEST,"gate_argv":gate,"toolchain_argv":identities,
        "gate_timeout_seconds":1200,"toolchain_timeout_seconds_each":30,
        "fresh_target":str(evidence / "target-v1"),"junit_store":str(leaf / "codex-rs/target"),
        "intended_controls":1,"predeclared_control_steps":8,
        "predeclared_original_artifacts":16,"predeclared_journal_records":90,
        "actual_builds":0,"actual_tests":0,"actual_model_calls":0,
        "scope":"One new exact P01 control; complete three-crate sources; no old control replay, production adoption or speed hypothesis"}
    frozen_path = out / "SOURCE_FREEZE.json"
    binding = write(frozen_path, json_bytes(freeze))
    common = ["--freeze",str(frozen_path),"--freeze-sha256",binding["sha256"],"--evidence-root",str(evidence)]
    invoke = {"source_freeze":binding,
        "prepare":["/opt/homebrew/bin/python3",str(work / RIDGE / "prepare_leaf_v1.py"),*common],
        "gate":["/opt/homebrew/bin/python3",str(work / LOCAL / "run_prequential_v1.py"),*common],
        "actual_gate":gate,"identity_commands":identities,
        "environment":{"PYTHONDONTWRITEBYTECODE":"1"},"prepare_executed":False,"gate_executed":False}
    write(out / "INVOKE.json", json_bytes(invoke))
    print(json.dumps({"source_freeze":binding,"head":head,"crate_files":len(crate_files),
        "bound_files":len(bound_files),"leaf_configs":len(leaf_configs),"external_originals":len(external),
        "source_patch":patch,"new_model_calls":0}, sort_keys=True))


if __name__ == "__main__":
    main()
