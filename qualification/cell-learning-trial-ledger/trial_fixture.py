"""Real original-owner fixtures and hash-verified native calls for accounting."""

from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import sys

from trial_owner import TrialCellOwner
from trial_contract import TrialAdmission, digest, trial_request
from study import ENVELOPE, PROFILE, prepare as prepare_policy
from hepta_cells import population_closure as original

REPOSITORY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY / "qualification/cell-hia-state-integration"))
from hia_state import NativeKernel, Q


def write_json(path, value):
    with Path(path).open("x") as stream:
        stream.write(json.dumps(value, sort_keys=True, indent=2) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def components(root, run="train:0"):
    return {"mem": (original.partition("mem", run), original.load_model(Path(root), "mem", "parent"))}


def prepare(root, *, max_trials=8, max_readbacks=2):
    root = Path(root)
    prepare_policy(root)
    kernel = NativeKernel(REPOSITORY, root / "native-cache")
    semantic = Path(__import__("hepta_cells.semantic_component", fromlist=["x"]).__file__)
    meters = {"native" + str(width): {"identity_digest": kernel.identity_digest,
        "dimensions": {"width": width}, "unit": "native_invocation", "total_calls": 8, "train_steps_by_cell": {"mem": 0}}
        for width in (5, 7)}
    meters["host_sgd"] = {"identity_digest": hashlib.sha256(semantic.read_bytes()).hexdigest(),
        "dimensions": {"batch": 8, "steps": 64}, "unit": "host_operation", "total_calls": 2, "train_steps_by_cell": {"mem": 64}}
    envelope = {"allowance_id": "retained-local-trial-allowance", "admission_authority_digest": digest("fixture-host-admission"),
        "evaluator_digest": ENVELOPE["evaluator_digest"], "profiles": [PROFILE], "max_trials": max_trials,
        "max_readbacks": max_readbacks, "max_invocations_per_trial": 64, "meters": meters}
    owner = TrialCellOwner(root / "owner.sqlite", trial_envelope=envelope, admitted_components=components(root))
    write_json(root / "TRIAL_SOURCE.json", owner.policy_snapshot())
    write_json(root / "TRIAL_ENVELOPE.json", envelope)
    return owner, kernel


def arguments(root, *, name="trial:one", tag="same-work", maximum=None, run="train:0", source=None):
    root = Path(root)
    work = {"kind": "candidate", "inputs_digest": digest(original.PROTOCOL["training_cues"]),
        "implementation_digest": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "configuration_digest": digest(tag), "output_contract_digest": digest("bounded-native-output-reference")}
    learning = {"mem": {"batch_items": 8, "feature_items": 8, "train_steps": 64,
                       "input_bytes_per_batch": 128, "estimated_array_bytes": 2048}}
    return (name, source or json.loads((root / "TRIAL_SOURCE.json").read_text()), work,
        maximum or {"native5": 3, "native7": 2}, PROFILE, components(root, run), learning)


def admit(owner, args):
    request, checksum = trial_request(owner, *args)
    envelope = owner._trial_envelope
    expected = TrialAdmission(digest(args[1]), request["work_digest"], checksum, args[4],
        envelope["admission_authority_digest"], envelope["evaluator_digest"])
    owner.trial_admit = lambda candidate: asdict(candidate) == asdict(expected)
    return request, checksum


def invoke(meter, kernel, width):
    return meter.invoke("native" + str(width), kernel.identity_digest, {"width": width}, kernel.transition,
        [0] * width, [Q] + [0] * (width - 1), [Q] * width, Q // 4)
