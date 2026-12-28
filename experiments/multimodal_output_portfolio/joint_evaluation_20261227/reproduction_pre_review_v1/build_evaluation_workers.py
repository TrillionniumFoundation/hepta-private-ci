"""Build fixed benchmark workers from real published source and candidate locators."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re


SEEDS = (1103, 2207, 3301)
PREFIX = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"
R2_COMMIT = "277bc4187d18008498b11e3df8ff4458b1024699"
R3_COMMIT = "8a617596112898a23aaeba0fdc8ff7aa511c61d7"
EVAL_COMMIT = "d73711e5c6c7a344a46c781e00ab933f89dc1233"
REPO_ROOT = "experiments/multimodal_output_portfolio/"
R2_NAMES = ("PROTOCOL.json", "generator_adapter.py", "run_experiment.py", "method.py")
R3_NAMES = ("PROTOCOL.json", "reverse_array.py", "joint_model.py", "execution.py", "train_joint.py")
EVAL_NAMES = ("evaluate_joint.py", "scalar_reference.py", "SOURCE_PINS.json")


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def contract(commit, git_path, local_path, expected=None):
    path = PurePosixPath(git_path)
    if (not re.fullmatch(r"[0-9a-f]{40}", commit) or path.is_absolute() or ".." in path.parts
            or "\\" in git_path or any(character.isspace() for character in git_path)):
        raise ValueError("Expected an immutable Git commit and safe repository path")
    local_path = Path(local_path)
    actual = digest(local_path)
    if expected is not None and actual != expected:
        raise ValueError("Local bytes differ from frozen source/candidate identity: " + str(local_path))
    return {"url": PREFIX + commit + "/" + git_path,
            "bytes": local_path.stat().st_size, "sha256": actual}


def locator_contract(locator, suffix=None, expected=None):
    git_path = locator["git_path"]
    local_path = Path(locator["local_path"])
    if suffix is not None:
        git_path += "/" + suffix
        local_path /= suffix
    return contract(locator["commit"], git_path, local_path, expected)


def core_contracts(args, gate):
    pins = json.loads((args.eval_source / "SOURCE_PINS.json").read_text())
    files = {}
    for name in R2_NAMES:
        local = args.r2_method if name == "method.py" else args.r2_source / name
        files["r2/" + name] = contract(R2_COMMIT, REPO_ROOT + "root_moment_improvement_20261227/" + name,
                                       local, gate["source_bindings"][name])
    for name in R3_NAMES:
        files["r3/" + name] = contract(R3_COMMIT, REPO_ROOT + "joint_training_20261227/" + name,
                                       args.joint_source / name, pins["joint_sources"][name])
    for name in EVAL_NAMES:
        files["joint_eval/" + name] = contract(EVAL_COMMIT, REPO_ROOT + "joint_evaluation_20261227/" + name,
                                               args.eval_source / name, gate["joint_evaluation_source_sha256"][name])
    if gate["joint_training_publication"]["source_sha256"] != pins["joint_sources"]:
        raise ValueError("Publication and fixed joint source identities disagree")
    return files


def old_members(args, seed, protocol):
    names = list(protocol["source_sha256"])
    names += ["old_bundle/data/train.npz", "v2_selection/policies.json",
              "old_bundle/run/training/seed_" + str(seed) + "/joint.npz",
              "old_bundle/data/validation_inputs.npz", "old_bundle/data/validation_targets.npz",
              "old_bundle/data/test_inputs.npz", "old_bundle/data/test_targets.npz", "confirmation_inputs.npz"]
    paths = {"inputs/" + name: args.restored_root / name for name in names}
    paths.update({"legacy/" + name: args.legacy_source / name
                  for name in ("canonical_generator.py", "qualification.py")})
    return {name: {"bytes": path.stat().st_size, "sha256": digest(path)} for name, path in paths.items()}


def validate_release(index, gate, protocol):
    if (gate.get("git_objects_confirmed") is not True or gate.get("additional_studies_ready") is not True
            or gate.get("frozen_checkpoint_seeds") != list(SEEDS)
            or gate.get("conditional_iid_family", {}).get("alpha") != 0.05
            or gate.get("conditional_iid_family", {}).get("comparison_count") != 21
            or gate.get("protocol_commit") != R2_COMMIT
            or gate.get("joint_training_publication", {}).get("source_commit") != R3_COMMIT
            or gate.get("joint_training_publication", {}).get("all_candidates_qualified") is not True):
        raise ValueError("The real common publication gate is not complete")
    for key in ("r2_result", "r3_result"):
        if set(index[key]) != set(map(str, SEEDS)):
            raise ValueError("All three registered result locators are required")
    for seed in SEEDS:
        key = str(seed)
        r2 = index["r2_result"][key]
        if r2["commit"] != gate["candidate_commit"]:
            raise ValueError("R2 candidate commit differs from gate")
        locator_contract(r2, "CANDIDATES.json", gate["candidate_files"][key]["sha256"])
        r3 = index["r3_result"][key]
        joint_gate = gate["joint_training_publication"]
        if r3["commit"] != joint_gate["candidate_commit"]:
            raise ValueError("R3 candidate commit differs from gate")
        locator_contract(r3, "CANDIDATE_SEAL.json", joint_gate["candidate_seals"][key])
        seal = json.loads((Path(r3["local_path"]) / "CANDIDATE_SEAL.json").read_text())
        if seal["candidate_files"] != joint_gate["candidate_files"][key]:
            raise ValueError("R3 candidate names or coefficients differ from gate")
        for name, expected in seal["candidate_files"].items():
            locator_contract(r3, name + ".npz", expected)
    if protocol["frozen_checkpoint_seeds"] != list(SEEDS):
        raise ValueError("Registered checkpoint set changed")


def build(args):
    index = json.loads(args.release_index.read_text())
    gate_path = Path(index["publication_record"]["local_path"])
    gate = json.loads(gate_path.read_text())
    protocol = json.loads((args.r2_source / "PROTOCOL.json").read_text())
    validate_release(index, gate, protocol)
    template_path = args.eval_source / "evaluation_worker_template.py"
    template = template_path.read_text()
    if template.count("CONFIG = None") != 1:
        raise ValueError("Worker template configuration slot changed")
    common = core_contracts(args, gate)
    common["PUBLICATION.json"] = locator_contract(index["publication_record"])
    downloads = json.loads(args.old_cloud_index.read_text())["train_seed1103.py"]["download_contracts"]
    tasks = [("r2", 1103)] if args.phase == "prepare" else [(study, seed) for study in ("r2", "r3") for seed in SEEDS]
    resume = json.loads(args.resume_receipt.read_text()) if args.resume_receipt else None
    if resume is not None:
        if args.phase != "evaluate" or resume["status"] not in ("failed", "partial") or resume["registered_shard_starts"] != list(range(0, 10000, 1000)):
            raise ValueError("Only an incomplete registered evaluation may be resumed")
        if resume["publication_record_sha256"] != digest(gate_path):
            raise ValueError("Cannot resume a different publication record")
        if args.resume_artifact is None or digest(args.resume_artifact) != resume["artifact"]["sha256"]:
            raise ValueError("Resume requires the complete matching original artifact")
        tasks = [(resume["study"], resume["seed"])]
        if tasks[0] not in [(study, seed) for study in ("r2", "r3") for seed in SEEDS]:
            raise ValueError("Resume task identity changed")
    args.output.mkdir(parents=True, exist_ok=False)
    generated = {}
    for study, seed in tasks:
        key = str(seed)
        files = dict(common)
        files["R2_CANDIDATES.json"] = locator_contract(index["r2_result"][key], "CANDIDATES.json", gate["candidate_files"][key]["sha256"])
        joint_gate = gate["joint_training_publication"]
        files["r3_candidates/CANDIDATE_SEAL.json"] = locator_contract(index["r3_result"][key], "CANDIDATE_SEAL.json", joint_gate["candidate_seals"][key])
        for name, expected in joint_gate["candidate_files"][key].items():
            files["r3_candidates/" + name + ".npz"] = locator_contract(index["r3_result"][key], name + ".npz", expected)
        qualifier_local = "qualification_seed" + key + "_final/CANDIDATE_PATH_QUALIFICATION.json"
        qualifier_git = "qualification/seed_" + key + ".json"
        files["CANDIDATE_PATH_QUALIFICATION.json"] = contract(EVAL_COMMIT, REPO_ROOT + "joint_evaluation_20261227/" + qualifier_git,
                                                              args.eval_source / qualifier_local, joint_gate["qualification_files"][key])
        if args.phase == "evaluate":
            files["EXPECTED_DATA_IDENTITY.json"] = locator_contract(index["expected_data_identity"])
            identity = json.loads(Path(index["expected_data_identity"]["local_path"]).read_text())
            if identity.get("publication_record_sha256") != digest(gate_path):
                raise ValueError("Shared MNIST preparation used a different publication gate")
            if set(identity["identity"]["arrays"]) != {"x", "target", "label", "id", "noise_sigma"}:
                raise ValueError("Shared preparation does not bind all five arrays")
        label = "prepare" if args.phase == "prepare" else study + "_seed" + key
        if resume is not None:
            label += "_resume_" + digest(args.resume_receipt)[:8]
        starts = list(range(0, 10000, 1000))
        completed = []
        if resume is not None:
            if resume["expected_data_identity_sha256"] != files["EXPECTED_DATA_IDENTITY.json"]["sha256"]:
                raise ValueError("Resume input identity differs")
            completed = resume.get("previously_completed_shards", []) + resume["completed_shards"]
            if len(completed) != len(set(completed)) or not set(completed).issubset(starts):
                raise ValueError("Resume completion ledger is malformed")
            starts = [first for first in starts if first not in completed]
        if not starts:
            raise ValueError("No registered unfinished shards remain")
        config = {"phase": args.phase, "study": study, "seed": seed,
                  "registered_shard_starts": list(range(0, 10000, 1000)), "shard_starts": starts,
                  "previously_completed_shards": sorted(completed),
                  "files": files, "old_downloads": downloads, "old_members": old_members(args, seed, protocol),
                  "work_name": "ndu_eval_work_" + label,
                  "artifact_name": "ndu_eval_" + label + "_artifacts.zip",
                  "receipt_name": "ndu_eval_" + label + "_receipt.json",
                  "internal_wall_seconds": 540, "max_artifact_bytes": 32 * 1024 * 1024,
                  "resume_receipt_sha256": digest(args.resume_receipt) if args.resume_receipt else None,
                  "builder_source_sha256": digest(__file__), "template_source_sha256": digest(template_path),
                  "release_index_sha256": digest(args.release_index)}
        source = template.replace("CONFIG = None", "CONFIG = " + repr(config))
        filename = "evaluate_" + label + ".py"
        path = args.output / filename
        path.write_text(source)
        compile(source, str(path), "exec")
        generated[filename] = {"bytes": path.stat().st_size, "sha256": digest(path),
                               "phase": args.phase, "study": study, "seed": seed, "shard_starts": starts,
                               "expected_artifacts": [config["receipt_name"], config["artifact_name"]],
                               "configuration": config}
    (args.output / "EVALUATION_WORKER_INDEX.json").write_text(json.dumps(generated, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"workers": len(generated), "output": str(args.output),
                      "max_source_bytes": max(value["bytes"] for value in generated.values())}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-index", type=Path, required=True)
    parser.add_argument("--phase", choices=("prepare", "evaluate"), required=True)
    parser.add_argument("--r2-source", type=Path, required=True)
    parser.add_argument("--r2-method", type=Path, required=True)
    parser.add_argument("--joint-source", type=Path, required=True)
    parser.add_argument("--eval-source", type=Path, default=Path(__file__).parent)
    parser.add_argument("--restored-root", type=Path, required=True)
    parser.add_argument("--legacy-source", type=Path, required=True)
    parser.add_argument("--old-cloud-index", type=Path, required=True)
    parser.add_argument("--resume-receipt", type=Path)
    parser.add_argument("--resume-artifact", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    build(parser.parse_args())
