"""Restore a fixed native learner and bind its actual inputs to the old owner."""

import hashlib
import io
import json
from pathlib import Path
import tarfile

import numpy as np

import owner_data
from owner_data import PROFILE, committed_data, components, sha, write_json
from models import evaluate, load_models, save_models, semantic
from task import array_digest
from hepta_cells.component_types import digest
from hepta_cells.semantic import LocalHead
from hepta_cells.semantic_component import semantic_components
from native_update import NativeHead, Q, require
from experiment import train

HERE = Path(__file__).resolve().parent
QUALIFICATION = Path(owner_data.__file__).resolve().parent.parent
PINS = {
    "cell-hia-head-learning/evidence/run_01/MANIFEST.json":
        "7b802f05baf346b56e971f72da880f10546dc9d70f9ff6e19a9affc45f348abf",
    "cell-complementarity/evidence/local_run_01/MANIFEST.json":
        "e606cc3be75ee4bd8d3610b8a89bb9928d010162813eb7f85175885380f95636",
}


def archive_members(relative, archive=None):
    path = QUALIFICATION / relative
    require(sha(path) == PINS[relative], "fixed input manifest changed")
    manifest = json.loads(path.read_text())
    record = manifest if archive is None else next(r for r in manifest["archives"] if r["archive"] == archive)
    raw = (path.parent / record["archive"]).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == record["sha256"], "fixed input archive changed")
    expected, result = record["members"], {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as stream:
        members = stream.getmembers()
        require(len(members) == len(expected) and {m.name for m in members} == set(expected), "archive inventory changed")
        for member in members:
            require(member.isfile(), "archive member is not a file")
            value, entry = stream.extractfile(member).read(), expected[member.name]
            checksum = entry if isinstance(entry, str) else entry["sha256"]
            require(hashlib.sha256(value).hexdigest() == checksum, "archive member changed")
            if isinstance(entry, dict):
                require(len(value) == entry["bytes"], "archive member size changed")
            result[member.name] = value
    return result


def restore_inputs(output):
    output = Path(output)
    specifications = (
        ("artifacts", archive_members("cell-complementarity/evidence/local_run_01/MANIFEST.json", "constant_mode-27011.tar.gz"), ""),
        ("head", archive_members("cell-hia-head-learning/evidence/run_01/MANIFEST.json"), "formal/run/"),
        ("score", archive_members("cell-hia-head-learning/evidence/run_01/MANIFEST.json"), "formal/native_inputs/"),
    )
    records = {}
    for name, members, prefix in specifications:
        root = output / "inputs" / name
        root.mkdir(parents=True)
        for member, value in members.items():
            if not member.startswith(prefix):
                continue
            target = root / member[len(prefix):]
            require(target.resolve().is_relative_to(root.resolve()), "archive path escapes its input root")
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(value)
        records[name] = str(root)
    write_json(output / "INPUTS.json", {"manifest_sha256": PINS, "directories": records})
    return {name: Path(path) for name, path in records.items()}


def reproduce_native(output, roots, protocol):
    """Reexecute the unchanged frozen learner; this is not another efficacy trial."""
    head = roots["head"]
    report = json.loads((head / "TRAINING_REPORT.json").read_text())
    frozen = json.loads((head / "FREEZE.json").read_text())
    confirmation = json.loads((head / "CONFIRMATION.json").read_text())
    require(report["status"] == "PASS_NATIVE_CANDIDATE_TRAINING" and
            confirmation["status"] == "PASS_NATIVE_HEAD_LEARNING", "retained native qualification failed")
    for name, checksum in frozen["files"].items():
        require(sha(head / name) == checksum, "frozen native training input changed")
    for name, checksum in report["source"]["files"].items():
        require(sha(QUALIFICATION.parent / name) == checksum, "native learner source changed")
    require(sha(head / "NATIVE_CANDIDATE.npz") == protocol["native_candidate_sha256"], "another native head was selected")
    learner = report["learner"]
    require(digest(learner["record"]) == learner["update_rule"] == protocol["native_update_rule"] == frozen["learner_update_rule"], "learner identity differs")
    parents = components(roots["artifacts"], output)
    data, provenance = committed_data(output, parents)
    with np.load(head / "INPUT_TRAINING.npz", allow_pickle=False) as saved:
        original = {key: saved[key].copy() for key in data}
    require(array_digest(data) == array_digest(original), "owner observations differ from native training inputs")
    target = Path(output) / "native-reproduction"
    target.mkdir()
    native = NativeHead(roots["score"], target / "native-cache")
    require(native.identity == learner["record"]["native_identity"], "native machine identity differs")
    training_protocol = json.loads((QUALIFICATION / "cell-hia-head-learning/PROTOCOL.json").read_text())
    result = train(native, data, training_protocol, target)
    require(result["updates"] == protocol["native_updates"] and
            (target / "TRAINING_STEPS.jsonl.gz").read_bytes() == (head / "TRAINING_STEPS.jsonl.gz").read_bytes(),
            "reproduced native transition history differs")
    with np.load(head / "NATIVE_CANDIDATE.npz", allow_pickle=False) as expected, np.load(target / "NATIVE_CANDIDATE.npz", allow_pickle=False) as actual:
        require(set(actual.files) == set(expected.files) and all(np.array_equal(actual[key], expected[key]) for key in expected.files), "reproduced native head differs")
        weights, bias = actual["weights"].copy(), actual["bias"].copy()
    native_cell = semantic(LocalHead(weights, bias))
    write_json(target / "OWNER_PROVENANCE.json", provenance)
    dataset = digest({"owner_inputs": array_digest(data), "owner_provenance_file": sha(target / "OWNER_PROVENANCE.json"),
                      "frozen_training_file": sha(head / "INPUT_TRAINING.npz"), "training_trace": sha(target / "TRAINING_STEPS.jsonl.gz")})
    bundle = parents["mem"].bundle.successor("artifact:mem:native-policy", semantic_components(native_cell._cell),
                                           dataset, learner["update_rule"], PROFILE)
    candidate = semantic(LocalHead(weights, bias), bundle)
    (Path(output) / "producer-mem").mkdir()
    save_models(Path(output) / "producer-mem", {"mem_candidate": candidate})
    record = {"learner": learner, "training": result, "native_calls": native.counts(),
              "candidate": {"identity": candidate.identity.digest, "bundle": bundle.record()},
              "frozen_candidate_sha256": protocol["native_candidate_sha256"], "trace_byte_identical": True,
              "source_rows": len(data["cue"]), "owner_inputs_sha256": array_digest(data),
              "scope": "exact engineering reproduction from original committed observations; old task and weights"}
    write_json(target / "REPRODUCTION.json", record)
    return candidate, record


def known_panel(output, roots, candidate):
    """Check the complete changed cohort on retained data, without new inference claims."""
    head, artifacts = roots["head"], roots["artifacts"]
    models = load_models(artifacts)
    models["mem_candidate"] = candidate
    models["flat_head"] = LocalHead(candidate._cell.head.first.copy(), candidate._cell.head.bias.copy())
    with np.load(artifacts / "confirmation_8.npz", allow_pickle=False) as raw:
        data = {name: raw[name].copy() for name in ("cue", "unrelated_cue", "history", "action", "goal", "outcome", "optimal_action", "final_mode")}
        previous_actions = raw["action_joint"].copy()
    results, decisions = evaluate(models, data)
    require(np.array_equal(decisions["action_joint"], previous_actions) and
            results["diagnostics"]["flat_action_mismatches"] == 0 and
            results["diagnostics"]["candidate_order_mismatches"] == 0, "new cohort changed fixed-panel physical decisions")
    with np.load(head / "CONFIRMATION_RAW.npz", allow_pickle=False) as raw:
        cues = raw["cue"].copy()
        prior_decisions = raw["decision_native"].copy()
    theta = np.r_[candidate._cell.head.first[:, 1] - candidate._cell.head.first[:, 0],
                  candidate._cell.head.bias[1] - candidate._cell.head.bias[0]]
    raw_logits = np.column_stack((cues, np.ones(len(cues)))) @ theta
    represented_logits = np.column_stack((np.rint(cues * Q) / Q, np.ones(len(cues)))) @ theta
    bound = float(np.abs(theta[:4]).sum() / (2 * Q))
    measured = float(np.max(np.abs(raw_logits - represented_logits)))
    require(measured <= bound + 1e-12 and np.array_equal(raw_logits > 0, prior_decisions), "raw-input hosting changed the qualified head's decisions")
    report = {"scope": "previously inspected panels reused for engineering model admission; no fresh statistical claim",
              "cohort_results": results, "complete_joint_rows": len(previous_actions), "joint_action_changes": 0,
              "flat_head_control": "copied native parameters through flat arithmetic; not independent fitting",
              "head_rows": len(cues), "head_action_changes": 0, "maximum_input_rounding_logit_error": measured,
              "analytic_logit_error_bound": bound, "analytic_sigmoid_error_bound": bound / 4,
              "minimum_represented_absolute_margin": float(np.min(np.abs(represented_logits))),
              "candidate_identity": candidate.identity.digest}
    write_json(Path(output) / "KNOWN_PANEL.json", report)
    return report
