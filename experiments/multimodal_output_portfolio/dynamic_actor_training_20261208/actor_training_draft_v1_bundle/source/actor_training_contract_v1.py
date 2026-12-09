"""New, unexecuted actor-TRAIN diagnostic contract; imports only the stdlib."""
import hashlib
import json
import math
import os
from pathlib import Path

PROFILE = "hepta.proper-pair.dynamic-actor-sgd-diagnostic.v1"
STREAM_PROFILE = PROFILE + ".owned-streams"
DATA_PROFILE = "hepta.conditional-mechanism.integer-observable.v4"
NAMESPACE = "hepta-dynamic-actor-sgd-20261208-v1"
ANCESTORS = ("hepta-17-32", "ordinary-17-32")
ARMS = ("root_success", "own_excluded_cycle")
PARAMETERS = ("actor.2.weight", "actor.2.bias")
HORIZON, MAX_ROOTS, ESTIMATES_PER_STEP, STEPS, READOUT_PAIRS = 3, 8, 2, 4, 8
STUDY_SEEDS = {"hepta-17-32": 2026120871, "ordinary-17-32": 2026120872}
READOUT_SEEDS = {"hepta-17-32": 2026120881, "ordinary-17-32": 2026120882}
READOUT_DATA_SEED = 2026120879
TRAIN_CASES = [[source, mask] for source in range(8) for mask in range(1, 16)]
VALIDATION_CASES = [[source, mask] for source in range(1000, 1008) for mask in range(1, 16)]
OPTIMIZER = {"type": "SGD", "lr": .001, "momentum": 0., "dampening": 0.,
             "weight_decay": 0., "nesterov": False, "maximize": True, "foreach": False,
             "differentiable": False, "fused": False, "gradient_clipping": False}
ENVIRONMENT_SHA = "7ac453e7d60281a7e9f9a085cff1c0be9e8ffcb0cc936ed4ed870830a0213e2d"
BASE_SOURCE_SHA = "88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433"
DEPENDENCIES = {
    "dynamic_pair_actor_root_v1.py": "62575c1ec89a4206675c486f8b273edbcb0305450967520ec09b6b546418d33b",
    "root_success_paired_gradient_v1.py": "f1734a9aaae0de65b175a6b786e9f28f76a97ed607cc18a40655af9f432087d6",
    "paired_global_objective_v1.py": "4886dbf2ca08d8cc6df071ed04e0206cc891882a1c335dd1e222e6092937d4b9",
    "paired_global_multiplier_v1.py": "e4daef2ccf1aaa1d7cc7dc967dbbcc395aaa6d2def0a00fbe0f45f4d55e18700",
    "dynamic_cycle_gradient_v1.py": "41f3b5283f02a97f64328079e561d59a9ac6b6eda44f51ef76a33d4e9f4b79e7",
    "dynamic_own_excluded_cycle_v1.py": "304dcd8a16cf8bdee97e9802a17bf0fc45d24955a3b3773efbe669c847608da0",
}
QUALIFIED_INITIAL_PARAMETER_SHA = {
    "hepta-17-32": "c6bdc0649541a2062f41470b7dc2501015db09d9390ebd3faf223fd96fd88966",
    "ordinary-17-32": "2b37b628b6bf9babc57ce66b800160b388ca35b5e76d40eea54b9137166c1dd2",
}


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fsync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n"); stream.flush(); os.fsync(stream.fileno())
    fsync_directory(Path(path).parent)


def data_law(role):
    require(role in ("TRAIN", "DIAGNOSTIC_VALIDATION"), "No qualification, DEV or TEST role is opened here")
    cases = TRAIN_CASES if role == "TRAIN" else VALIDATION_CASES
    return {"profile": DATA_PROFILE, "study_profile": PROFILE, "role": role,
            "namespace": NAMESPACE + "/" + role.lower(), "cases": [list(row) for row in cases],
            "sampling": "iid_uniform_with_replacement_complete_case",
            "target_is_averaged_inside_global_reciprocal_moment": True}


def _seed(role, ancestor, counter, attempt, *parts):
    seed = STUDY_SEEDS[ancestor] if role == "TRAIN" else READOUT_SEEDS[ancestor]
    if role == "DIAGNOSTIC_VALIDATION" and parts == ("data",):
        seed = READOUT_DATA_SEED
    return int(identity([STREAM_PROFILE, role, seed, counter, attempt, *parts])[:16], 16) % 2**63


def pair_plan(role, ancestor, counter, attempt):
    require(role in ("TRAIN", "DIAGNOSTIC_VALIDATION") and ancestor in ANCESTORS,
            "A predeclared data role and ancestor are required")
    if role == "TRAIN":
        require(type(counter) is int and 0 <= counter < STEPS*ESTIMATES_PER_STEP
                and type(attempt) is int and 0 <= attempt < MAX_ROOTS, "Different TRAIN population")
    else:
        require(counter == 0 and type(attempt) is int and 0 <= attempt < READOUT_PAIRS,
                "Readout is exactly eight complete pairs, without acceptance filtering")
    return {"role": role, "ancestor": ancestor, "counter": counter, "attempt": attempt,
            "data_seed": _seed(role, ancestor, counter, attempt, "data"),
            "paths": [{"particle": j, **{kind + "_seed": _seed(role, ancestor, counter, attempt, j, kind)
                       for kind in ("action", "core", "emission")}} for j in range(2)]}


def estimate_plan(ancestor, step, estimate):
    require(ancestor in ANCESTORS and type(step) is int and 1 <= step <= STEPS
            and type(estimate) is int and 0 <= estimate < ESTIMATES_PER_STEP, "Different optimizer-step estimate population")
    counter = ESTIMATES_PER_STEP*(step-1)+estimate
    rows = [{"attempt": attempt, "pair": pair_plan("TRAIN", ancestor, counter, attempt),
             "acceptance_seed": _seed("TRAIN", ancestor, counter, attempt, "acceptance")}
            for attempt in range(MAX_ROOTS)]
    values = []
    for row in rows:
        values.extend((row["pair"]["data_seed"], row["acceptance_seed"]))
        values.extend(path[kind + "_seed"] for path in row["pair"]["paths"]
                      for kind in ("action", "core", "emission"))
    require(len(set(values)) == len(values), "Owned seed collision; no replacement seed")
    return rows


def pair_counts(roots, *, with_score):
    require(type(roots) is int and roots >= 0 and type(with_score) is bool, "Invalid realized root count")
    return {"data_draws": roots, "source_constructor_calls": roots, "public_tensor_constructor_calls": roots,
            "encoded_initial_states": 2*roots, "generator_particles": 2*roots,
            "core_transitions": 2*HORIZON*roots, "actor_forward_calls": 2*HORIZON*roots,
            "actor_analytic_softmax_score_steps": 2*HORIZON*roots,
            "actor_score_autograd_calls": 2*roots if with_score else 0,
            "canonical_codec_calls": 2*roots, "media_files": 8*roots,
            "complete_pair_score_calls": roots, "native_kernel_score_calls": 0}


def binding(ancestor, arm, *, protocol_sha256, source_manifest_sha256):
    require(ancestor in ANCESTORS and arm in ARMS, "Unknown chain")
    require(all(type(pin) is str and len(pin) == 64 and all(ch in "0123456789abcdef" for ch in pin)
                for pin in (protocol_sha256, source_manifest_sha256)), "Missing sealed source/protocol identity")
    return {"profile": PROFILE, "ancestor": ancestor, "arm": arm, "environment_sha256": ENVIRONMENT_SHA,
            "protocol_sha256": protocol_sha256, "source_manifest_sha256": source_manifest_sha256,
            "train_law": data_law("TRAIN"), "horizon": HORIZON, "max_roots": MAX_ROOTS,
            "estimates_per_step": ESTIMATES_PER_STEP, "optimizer": dict(OPTIMIZER)}


def task_rows(protocol_sha256):
    require(type(protocol_sha256) is str and len(protocol_sha256) == 64
            and all(ch in "0123456789abcdef" for ch in protocol_sha256), "A final protocol identity is required")
    rows = []
    for ancestor in ANCESTORS:
        for arm in ARMS:
            for step in range(1, STEPS+1):
                row = {"mode": "update", "ancestor": ancestor, "arm": arm, "step": step}
                rows.append(row)
    for ancestor in ANCESTORS:
        for state in ("initial", *ARMS):
            rows.append({"mode": "readout", "ancestor": ancestor, "state": state})
    for i, row in enumerate(rows):
        row["logical_task_id"] = identity({"protocol_sha256": protocol_sha256, **row})
        row["execution_key"] = f"ndu-actor-sgd-88bf-{protocol_sha256[:12]}-{i:02d}"
    return rows


def validate_gradient_summary(summary):
    require(type(summary["L2"]) is float and math.isfinite(summary["L2"]) and summary["L2"] >= 0,
            "Nonfinite original gradient norm")
    require(summary["parameter_order"] == list(PARAMETERS), "Different last-layer gradient membership")


def validate_cohort_gate(gate, protocol_sha256, source_manifest_sha256):
    require(gate["schema"] == PROFILE + ".cohort-ready" and gate["status"] == "all_original_updates_admitted"
            and gate["protocol_sha256"] == protocol_sha256 and gate["source_manifest_sha256"] == source_manifest_sha256
            and gate["environment_sha256"] == ENVIRONMENT_SHA and gate["completed_optimizer_updates"] == 16
            and gate["all_original_official_attempted_ledger_and_full_bytes_admitted"] is True,
            "All sixteen original updates must pass both gates before any validation draw")
    expected = [row for row in task_rows(protocol_sha256) if row["mode"] == "update"]
    require(len(gate["update_tasks"]) == len(expected), "Missing or extra original update in the cohort")
    for row, planned in zip(gate["update_tasks"], expected, strict=True):
        require(all(row[key] == value for key, value in planned.items()), "Replaced, reordered or missing original update")
        for key in ("original_task_sha256", "admitted_task_sha256", "checkpoint_file_sha256", "checkpoint_payload_sha256"):
            value = row[key]
            require(type(value) is str and len(value) == 64 and all(ch in "0123456789abcdef" for ch in value),
                    "Missing original task/checkpoint evidence pin")
    require(set(gate["cross_arm_initial_numerical_identities"]) == set(ANCESTORS), "Missing initial arm comparison")
    for ancestor, values in gate["cross_arm_initial_numerical_identities"].items():
        require(set(values) == set(ARMS) and values[ARMS[0]] == values[ARMS[1]],
                "The two actual initial model/empty-SGD numerical states differ")
    wanted = {(ancestor, state) for ancestor in ANCESTORS for state in ("initial", *ARMS)}
    require(len(gate["readout_inputs"]) == 6 and {(row["ancestor"], row["state"]) for row in gate["readout_inputs"]} == wanted,
            "The complete two-initial/four-endpoint readout population changed")
    return gate
