"""Independent read-only audit of the complete terminal-coalescing qualification.

The reader verifies the original tar, every member, every paired trajectory and
ledger, and all saved gradient tensors. It does not import scientific modules,
construct a model, sample RNG, run forward/autograd, or update parameters.
"""

import argparse
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path, PurePosixPath
import resource
import sys
import tarfile
import time
import traceback

import numpy as np
import torch


ARCHIVE = "414b8136e232121344848a1401fb69547228667672b9800b7b1cbb11db8362c8"
ARCHIVE_BYTES = 49540794
OUTER = "d7fa157b7f9efd601c78c05adc5a1aa7cb80e1199fc8907488f486242b5069b6"
RESULT = "7f0b083157aa408db429bd05522afff540a6b81464735057e892fad197c149a1"
PLAN = "9f69c70b9f6b121b0c3859e9b9c9b3b5ddb9e4425c0c4866d9a5d7c9d6af6467"
FILES = "3358945b66165ecb8dcb6a79dc9011f5272bc576f6e45cd51fff3f9750946aa0"
SOURCE = "71f5d9b03b5af8b39baea572e98f5ffc8a4ab22f00ad59e2ce3273569aee5628"
INHERITED = "d78d883473beba7f40c20aaf62cef3aadf545094df0f68c4d4344a3a9cac4f09"
REGISTRY = "1e7e4a0dfaf341d1af66158d55c75f27d997b98ef2985e5b2a64dd4d45edffc8"
POPULATION = "25208319dff3cb7bb8525f50e3cd459ea29f0f5661fbf343d6a55cf29de3e661"
PROTOCOL = "ca131d587949e298b68f65c25ce235882f79549e709febeb4fb35b574494d52e"
CLAIM = "4e66e401d80adfae5658f34c9f3497f018df3d2fb2e45aab31735372c2780134"
ADMISSION = "77998cee0e21ed8641c4b0ed56e37378f00d934ceb7665f3a2ac983eeaad2ff6"
ENVELOPE = "3b6cd3c62c3c8fecd9c7a32f4fd14bc487fd1250cab742888360f940edb37840"
SCIENTIFIC_PREFIX = "qualification/scientific_result/"
NAMESPACE = "hepta-terminal-coalescing-dynamic-20261208-456586-v1"
SCHEMA = "hepta.terminal-coalescing-qualification-plan.v1"
ANCESTORS = ("hepta-17-32", "ordinary-17-32", "hepta-29-32", "ordinary-29-32")
CONTEXTS = (
    {"label": "forced_stop", "source_id": 0, "credits": 65, "horizon": 3},
    {"label": "verify_unaffordable", "source_id": 1, "credits": 90, "horizon": 3},
    {"label": "budget_dominance", "source_id": 2, "credits": 115, "horizon": 3},
    {"label": "horizon_dominance", "source_id": 3, "credits": 190, "horizon": 1},
    {"label": "budget_and_horizon", "source_id": 4, "credits": 115, "horizon": 1},
    {"label": "open_continuation", "source_id": 5, "credits": 190, "horizon": 3},
)
ACTIONS = ("shared", "image", "audio", "video", "text", "verify", "stop")
FEES = {
    "encode": 10,
    "shared": 40,
    "image": 25,
    "audio": 25,
    "video": 25,
    "text": 25,
    "verify": 30,
    "stop": 5,
    "delivery": 50,
    "control_failure": 0,
}
MEDIA = {
    "image": "image.png",
    "audio": "audio.wav",
    "video": "video.gif",
    "text": "text.txt",
}
COEFFICIENTS = (0.5, 0.9, 1.3, 1.7, 2.1, 1.9, 0.7)
FORMS = (
    "latent_expectation",
    "effective_expectation",
    "effective_score",
    "latent_score",
    "incorrect_unmerged_STOP_score",
)
ATOL, RTOL = 2e-11, 2e-10


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def identity(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def read(path, expected):
    path = Path(path)
    require(
        path.is_file() and not path.is_symlink() and sha(path) == expected,
        "Pinned regular input changed: " + str(path),
    )
    return json.loads(path.read_bytes())


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def write_csv(path, rows):
    require(bool(rows), "An audit output cannot silently be empty")
    with Path(path).open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def error_record(error):
    return {
        "type": type(error).__name__,
        "message": str(error),
        "traceback": traceback.format_exc(),
    }


def close_number(actual, expected, context, absolute=ATOL, relative=RTOL):
    require(math.isfinite(actual) and math.isfinite(expected), "Nonfinite " + context)
    error = abs(actual - expected)
    require(
        error <= absolute + relative * abs(actual), "Numerical mismatch: " + context
    )
    return error


def safe_name(name):
    path = PurePosixPath(name)
    require(
        bool(name)
        and not path.is_absolute()
        and path.as_posix() == name
        and all(part not in (".", "..", "") for part in name.split("/"))
        and "\\" not in name
        and "\x00" not in name,
        "Unsafe or noncanonical archive path: " + name,
    )
    return name


def inspect_archive(root, output):
    archive = root / "qualification-v1.tar.gz"
    require(
        archive.stat().st_size == ARCHIVE_BYTES and sha(archive) == ARCHIVE,
        "Complete original archive changed",
    )
    inventory = read(root / "qualification-v1/RETAINED_FILES.json", OUTER)
    expected = dict(inventory["files"])
    require(len(expected) == 2463, "Outer retained population differs")
    expected["qualification/RETAINED_FILES.json"] = {
        "bytes": (root / "qualification-v1/RETAINED_FILES.json").stat().st_size,
        "sha256": OUTER,
    }
    for name in expected:
        safe_name(name)
    actual, json_bytes = {}, {}
    with tarfile.open(archive, "r|gz") as packed:
        for member in packed:
            name = safe_name(member.name)
            require(
                member.type in (tarfile.REGTYPE, tarfile.AREGTYPE)
                and member.sparse is None
                and name not in actual
                and name in expected,
                "Unexpected, linked, sparse, or duplicate member: " + name,
            )
            require(
                member.size == expected[name]["bytes"], "Member size differs: " + name
            )
            stream = packed.extractfile(member)
            require(stream is not None, "Missing regular member payload")
            digest, size, pieces = hashlib.sha256(), 0, []
            keep_json = name.endswith(".json")
            if keep_json:
                require(
                    member.size <= 2 * 1024 * 1024, "Unexpectedly large JSON member"
                )
            while True:
                block = stream.read(1048576)
                if not block:
                    break
                digest.update(block)
                size += len(block)
                if keep_json:
                    pieces.append(block)
            actual[name] = {"bytes": size, "sha256": digest.hexdigest()}
            require(
                actual[name] == expected[name],
                "Actual tar member bytes differ: " + name,
            )
            if keep_json:
                json_bytes[name] = b"".join(pieces)
    require(
        set(actual) == set(expected) and len(actual) == 2464,
        "Partial original tar population",
    )
    require(sha(archive) == ARCHIVE, "Archive changed while reading members")
    nested = json.loads(json_bytes[SCIENTIFIC_PREFIX + "ALL_FILES.json"])
    require(
        nested["excluded_terminal_receipt"] == "RESULTS.json", "Nested schema differs"
    )
    observed_science = {
        name.removeprefix(SCIENTIFIC_PREFIX): value
        for name, value in actual.items()
        if name.startswith(SCIENTIFIC_PREFIX)
    }
    require(
        set(observed_science)
        == set(nested["files"]) | {"ALL_FILES.json", "RESULTS.json"}
        and len(nested["files"]) == 2456,
        "Nested complete scientific population differs",
    )
    require(
        all(observed_science[name] == value for name, value in nested["files"].items()),
        "Nested byte declaration differs from actual tar",
    )
    fixed = {
        "claim/CLAIM.json": CLAIM,
        "claim/ADMISSION.json": ADMISSION,
        "qualification/ENVELOPE.json": ENVELOPE,
        SCIENTIFIC_PREFIX + "RESULTS.json": RESULT,
        SCIENTIFIC_PREFIX + "PLAN.json": PLAN,
        SCIENTIFIC_PREFIX + "ALL_FILES.json": FILES,
    }
    require(
        all(actual[name]["sha256"] == pin for name, pin in fixed.items()),
        "Pinned archive metadata differs",
    )
    write(output / "ARCHIVE_MEMBERS.json", {"files": actual})
    return (
        actual,
        json_bytes,
        {
            "status": "passed",
            "archive_sha256": ARCHIVE,
            "archive_bytes": ARCHIVE_BYTES,
            "regular_members": len(actual),
            "member_bytes": sum(x["bytes"] for x in actual.values()),
            "scientific_members": len(observed_science),
            "nested_declared_members": len(nested["files"]),
            "no_extraction_or_links": True,
        },
    )


def rebuild_cases(models):
    cases = []
    for model, context, strategy in itertools.product(
        models, CONTEXTS, ("dynamic", "greedy")
    ):
        prefix = {
            "schema": SCHEMA,
            "namespace": NAMESPACE,
            "context": context,
            "strategy": strategy,
        }
        seeds = {
            key: int(identity({**prefix, "stream": key})[:15], 16)
            for key in (
                "policy_seed",
                "prefix_core_seed",
                "continuation_core_seed",
                "emission_seed",
            )
        }
        require(len(set(seeds.values())) == 4, "Owned streams collide")
        seeds.update(
            prefix_content_transitions=1,
            schema="hepta.sampled-prefix-future-seed-plan.v3",
        )
        case = {
            "namespace": NAMESPACE,
            "model_id": model["model_id"],
            "context": context,
            "strategy": strategy,
            "seeds": seeds,
        }
        cases.append({**case, "case_id": identity(case)})
    require(
        len(cases) == 144 and identity(cases) == POPULATION,
        "Independent complete population differs",
    )
    return cases


def verify_source(root):
    source = read(root / "source/TERMINAL_POLICY_SOURCE_MANIFEST.json", SOURCE)
    prior = read(root / "source/SOURCE_MANIFEST.json", INHERITED)
    require(
        len(source["files"]) == 116
        and len(prior["files"]) == 110
        and source["inherited_manifest_sha256"] == INHERITED
        and source["files"]["SOURCE_MANIFEST.json"] == INHERITED,
        "Source inheritance changed",
    )
    require(
        all(source["files"].get(name) == pin for name, pin in prior["files"].items()),
        "Inherited source bytes were replaced",
    )
    for name, pin in source["files"].items():
        safe_name(name)
        path = root / "source" / name
        require(
            not path.is_symlink() and sha(path) == pin,
            "Scientific source changed: " + name,
        )
    actual = {
        p.relative_to(root / "source").as_posix()
        for p in (root / "source").rglob("*")
        if p.is_file()
    }
    require(
        actual == set(source["files"]) | {"TERMINAL_POLICY_SOURCE_MANIFEST.json"},
        "Missing or undeclared sealed source",
    )
    return source


def tensor_tree_hash(tree):
    """Read-only implementation of the declared tensor-tree byte identity."""
    digest = hashlib.sha256()

    def visit(item):
        if torch.is_tensor(item):
            value = item.detach().cpu().contiguous()
            digest.update(str((str(value.dtype), tuple(value.shape))).encode())
            digest.update(value.numpy().tobytes())
        elif isinstance(item, dict):
            for key in sorted(item):
                digest.update(str(key).encode())
                visit(item[key])
        elif isinstance(item, (list, tuple)):
            for value in item:
                visit(value)
        else:
            digest.update(repr(item).encode())

    visit(tree)
    return digest.hexdigest()


def load_raw_packet(root, relative, inventory):
    safe_name(relative)
    path = root / "qualification-v1/scientific_result" / relative
    expected = inventory[SCIENTIFIC_PREFIX + relative]
    require(
        path.is_file()
        and not path.is_symlink()
        and path.stat().st_size == expected["bytes"]
        and sha(path) == expected["sha256"],
        "Saved tensor packet changed: " + relative,
    )
    payload = torch.load(path, map_location="cpu", weights_only=True)
    require(sha(path) == expected["sha256"], "Saved tensor changed during safe load")
    return payload


def receipt(initial, spent, phase):
    return {
        "initial_service_credits": initial,
        "spent_service_credits": spent,
        "remaining_service_credits": initial - spent,
        "phase": phase,
        "credit_tariff_value": 0.0001,
        "physical_time_is_hard_bounded_by_this_account": False,
    }


def feasible(remaining, step, horizon, fresh):
    mask = [
        remaining >= FEES[action] + (50 if action == "stop" else 55)
        for action in ACTIONS
    ]
    if step >= horizon:
        mask[:6] = [False] * 6
    if fresh:
        mask[5] = False
    return mask


def inspect_episode(record, close, name, case, model, inventory, inputs):
    require(
        record["failure"] is None
        and record["snapshot_errors"] == {}
        and record["strategy"] == case["strategy"]
        and record["source_id"] == case["context"]["source_id"],
        "Failed or mismatched actual request",
    )
    for prefix in ("parameter", "auxiliary", "source", "model_execution", "observer"):
        require(
            record[prefix + "_snapshot_unchanged"] is True, "Snapshot drift retained"
        )
    require(
        record["parameter_snapshot_sha256"] == model["model_sha256"]
        and record["autograd_enabled_at_entry"] is False
        and record["profile"]["resource_observation"] == "logical_zero"
        and record["profile"]["service_fees"] == FEES
        and record["profile"]["physical_tariff"]
        == {"cpu_second": 0.02, "wall_second": 0.001}
        and record["profile"]["horizon"] == case["context"]["horizon"]
        and record["profile"]["execution_autograd"] is False,
        "Actual execution profile differs",
    )
    for field in (
        "profile",
        "model_config",
        "model_execution_snapshot",
        "observer_snapshot",
        "sampled_seed_plan",
    ):
        require(
            identity(record[field]) == record[field + "_sha256"],
            "Embedded snapshot digest differs: " + field,
        )
    require(record["sampled_seed_plan"] == case["seeds"], "Owned seed plan differs")
    require(
        record["seeds"]
        == {
            "policy": case["seeds"]["policy_seed"],
            "sampled_core_prefix": case["seeds"]["prefix_core_seed"],
            "sampled_core_continuation": case["seeds"]["continuation_core_seed"],
            "emission": case["seeds"]["emission_seed"],
        },
        "Actual owned seeds differ",
    )
    source_input = inputs[case["context"]["source_id"]]
    require(
        record["input_sha256"] == source_input["public_sha256"]
        and record["observer_snapshot"]["target_tensor_tree_sha256"]
        == source_input["target_sha256"]
        and record["observer_snapshot"]["namespace"] == NAMESPACE,
        "Retained public/target packet identity differs",
    )
    require(
        close["trajectory_sha256"] == inventory[name + "TRAJECTORY.json"]["sha256"],
        "Audit-close trajectory binding differs",
    )
    require(set(record["artifact_sha256"]) == set(MEDIA), "Missing actual modality")
    for modality, filename in MEDIA.items():
        require(
            inventory[name + "outputs/" + filename]["sha256"]
            == record["artifact_sha256"][modality],
            "Actual four-media bytes differ",
        )
    actions, events = record["actions"], record["events"]
    require(
        actions
        and actions[-1]["selected_action"] == "stop"
        and [e["action"] for e in events]
        == ["encode", *[a["selected_action"] for a in actions], "delivery"],
        "Event and action execution populations differ",
    )
    initial, spent, phase = case["context"]["credits"], 0, "unencoded"
    for index, event in enumerate(events):
        action = event["action"]
        require(
            event["index"] == index
            and event["before"] == receipt(initial, spent, phase),
            "Broken complete service ledger prefix",
        )
        if action == "encode":
            require(
                index == 0 and phase == "unencoded" and initial >= 65,
                "Invalid encode phase",
            )
            phase = "active"
        elif action == "delivery":
            require(
                index == len(events) - 1
                and phase == "stopped"
                and initial - spent >= 50,
                "Invalid delivery reserve",
            )
            phase = "delivered"
        else:
            require(
                phase == "active"
                and initial - spent >= FEES[action] + (50 if action == "stop" else 55),
                "Admitted action exhausted its reserved completion",
            )
            require(
                event["details"] == actions[index - 1],
                "Actual action and ledger details differ",
            )
            if action == "stop":
                phase = "stopped"
        spent += FEES[action]
        require(
            event["after"] == receipt(initial, spent, phase)
            and event["service_credits"] == FEES[action]
            and event["service_cost"] == FEES[action] * 0.0001,
            "Service credit charge or phase differs",
        )
        require(
            event["cpu_seconds"] >= 0 and event["wall_seconds"] >= 0,
            "Negative measured resource use",
        )
        physical = 0.02 * event["cpu_seconds"] + 0.001 * event["wall_seconds"]
        close_number(event["physical_cost"], physical, "event physical cost", 1e-15, 0)
        require(
            event["amount"] == event["physical_cost"] + event["service_cost"],
            "Physical and service cost settlement differs",
        )
    require(
        record["budget"] == receipt(initial, spent, "delivered")
        and record["actual_cost"] == math.fsum(e["amount"] for e in events)
        and record["service_cost"] == spent * 0.0001
        and record["service_only_return"]
        == record["observed_utility"] - record["service_cost"]
        and record["net_return"] == record["observed_utility"] - record["actual_cost"],
        "Return and complete ledger do not reconcile",
    )
    require(
        close["audit_close_cpu_seconds"] >= 0
        and close["audit_close_wall_seconds"] >= 0,
        "Negative audit-close cost",
    )
    require(
        close["net_with_audit_close"]
        == record["net_return"]
        - 0.02 * close["audit_close_cpu_seconds"]
        - 0.001 * close["audit_close_wall_seconds"],
        "Audit-close return differs",
    )
    content_indices = [
        i for i, row in enumerate(actions) if row["selected_action"] in ACTIONS[:5]
    ]
    require(
        [trace["action_index"] for trace in record["core_trace_files"]]
        == content_indices,
        "Content advances and complete core files differ",
    )
    for trace in record["core_trace_files"]:
        require(
            trace["path"] == f"CORE-{trace['action_index']:03d}.pt"
            and inventory[name + trace["path"]]["sha256"] == trace["sha256"],
            "Actual core byte identity differs",
        )
    fresh, core_count = False, 0
    core_prefix = {
        k: v
        for k, v in record["initial_rng_sha256"].items()
        if k.startswith("sampled_core_")
    }
    for index, row in enumerate(actions):
        remaining = events[index + 1]["before"]["remaining_service_credits"]
        require(
            row["legal_mask"]
            == feasible(remaining, index, case["context"]["horizon"], fresh),
            "Independent public action feasibility differs",
        )
        require(
            row["legal_mask"][ACTIONS.index(row["selected_action"])],
            "Executed illegal action",
        )
        require(
            row["control"]
            == {
                "remaining": remaining * 0.0001,
                "initial": initial * 0.0001,
                "horizon": case["context"]["horizon"],
                "elapsed_cpu_seconds": 0.0,
                "elapsed_wall_seconds": 0.0,
                "cpu_limit_seconds": None,
                "wall_limit_seconds": None,
            },
            "Actual policy observations include a different clock or budget",
        )
        head = index < case["context"]["horizon"] and sum(row["legal_mask"]) > 1
        require(
            row["policy_head_executed"] == head
            and row["stochastic_draw"] == (head and case["strategy"] == "dynamic"),
            "Actual head/RNG query schedule differs",
        )
        if index:
            require(
                row["before_state_sha256"] == actions[index - 1]["after_state_sha256"],
                "Broken actual state prefix",
            )
        stream = (
            "sampled_core_prefix" if core_count < 1 else "sampled_core_continuation"
        )
        require(
            row["core_stream"] == stream
            and row["core_rng_before_sha256"] == core_prefix[stream],
            "Owned core RNG prefix differs",
        )
        generated = row["selected_action"] in ACTIONS[:5]
        if generated:
            core_count += 1
            fresh = False
        elif row["selected_action"] == "verify":
            require(not fresh, "Repeated fresh verification")
            fresh = True
        if not generated:
            require(
                row["core_rng_after_sha256"] == row["core_rng_before_sha256"],
                "Non-content action consumed core RNG",
            )
        core_prefix[stream] = row["core_rng_after_sha256"]
        require(
            row["transition"]["core_transition_count"] == core_count
            and row["transition"]["verification_fresh"] == fresh,
            "Actual transition counters or verification flags differ",
        )
    require(
        all(
            record["final_rng_sha256"][stream] == pin
            for stream, pin in core_prefix.items()
        )
        and record["terminal_state_sha256"] == actions[-1]["after_state_sha256"],
        "Final core RNG or state chain differs",
    )
    return {"events": len(events), "media": 4, "core": core_count, "spent": spent}


def inspect_pair(
    case, old, new, old_close, new_close, original_pair, old_name, new_name, inventory
):
    for key in (
        "parameter_snapshot_sha256",
        "auxiliary_snapshot_sha256",
        "model_execution_snapshot_sha256",
        "observer_snapshot_sha256",
        "model_config_sha256",
        "input_sha256",
        "seeds",
        "initial_rng_sha256",
        "final_rng_sha256",
        "artifact_sha256",
        "emitted_sample_sha256",
        "observed_utility",
        "core_trace_files",
    ):
        require(old[key] == new[key], "Paired actual identity differs: " + key)
    mapped, admissible, draws = [], 0, 0
    policy_rng = new["initial_rng_sha256"]["policy"]
    largest_mass_error = 0.0
    for index, row in enumerate(new["actions"]):
        reference = old["actions"][index]
        require(
            all(
                reference[key] == row[key]
                for key in (
                    "before_state_sha256",
                    "legal_mask",
                    "control",
                    "policy_head_executed",
                    "stochastic_draw",
                )
            ),
            "Paired information differs before the first mapped VERIFY",
        )
        require(
            row["policy_rng_before_sha256"] == policy_rng,
            "Logged policy RNG prefix is discontinuous",
        )
        if not row["stochastic_draw"]:
            require(
                row["policy_rng_after_sha256"] == policy_rng,
                "No-draw branch consumed policy RNG",
            )
        policy_rng = row["policy_rng_after_sha256"]
        draws += int(row["stochastic_draw"])
        p, q = row["base_policy_probabilities"], row["effective_policy_probabilities"]
        remaining = old["events"][index + 1]["before"]["remaining_service_credits"]
        gate = bool(
            row["policy_head_executed"]
            and row["legal_mask"][5]
            and remaining >= 85
            and (index + 1 >= case["context"]["horizon"] or remaining - 30 < 80)
        )
        require(
            row["coalescing_admissible"] == gate,
            "Predictable predecision dominance gate differs",
        )
        admissible += int(gate)
        if row["policy_head_executed"]:
            require(
                len(p) == len(q) == 7
                and all(math.isfinite(v) and v >= 0 for v in (*p, *q)),
                "Invalid saved action-law mass",
            )
            close_number(math.fsum(p), 1.0, "old mass normalization", 2e-15, 0)
            close_number(math.fsum(q), 1.0, "new mass normalization", 2e-15, 0)
            require(
                all(
                    allowed or mass == 0
                    for allowed, mass in zip(row["legal_mask"], p, strict=True)
                ),
                "Old mass outside legal support",
            )
            expected_q = list(p)
            expected_legal = list(row["legal_mask"])
            if gate:
                expected_q[5], expected_q[6] = 0.0, p[5] + p[6]
                expected_legal[5] = False
            for given, expected in zip(q, expected_q, strict=True):
                largest_mass_error = max(
                    largest_mass_error,
                    close_number(given, expected, "pushed-forward mass", 2e-15, 0),
                )
            require(
                row["effective_legal_mask"] == expected_legal,
                "Effective support differs",
            )
            if row["stochastic_draw"]:
                require(
                    p == reference["joint_action_probabilities"]
                    and q == row["joint_action_probabilities"],
                    "Paired dynamic law differs",
                )
            else:
                require(
                    ACTIONS[max(range(7), key=lambda i: (p[i], -i))]
                    == reference["selected_action"],
                    "Greedy re-ranked the merged distribution",
                )
            require(
                row["latent_selected_action"] == reference["selected_action"],
                "Retained latent action is not the paired old action",
            )
            latent, effective = (
                ACTIONS.index(row["latent_selected_action"]),
                ACTIONS.index(row["selected_action"]),
            )
            if row["stochastic_draw"]:
                close_number(
                    row["latent_log_probability"],
                    math.log(p[latent]),
                    "retained latent log score",
                    2e-15,
                    0,
                )
                close_number(
                    row["effective_log_probability"],
                    math.log(q[effective]),
                    "retained marginal log score",
                    2e-15,
                    0,
                )
            else:
                # Greedy is deterministic. The saved neural categorical law
                # audits the mapped original argmax, not a stochastic score.
                require(
                    row["latent_log_probability"] == 0.0
                    and row["effective_log_probability"] == 0.0,
                    "Deterministic greedy retained a stochastic score",
                )
        else:
            require(
                p is None
                and q is None
                and reference["selected_action"] == row["selected_action"] == "stop",
                "Forced STOP evaluated a policy law",
            )
            require(
                row["latent_log_probability"] == 0.0
                and row["effective_log_probability"] == 0.0,
                "Forced STOP retained a stochastic score",
            )
        mapped_now = gate and reference["selected_action"] == "verify"
        require(
            row["terminal_VERIFY_mapped"] == mapped_now
            and row["selected_action"]
            == ("stop" if mapped_now else reference["selected_action"]),
            "The retained action does not implement the declared pushforward",
        )
        if mapped_now:
            mapped.append(index)
            require(
                index == len(new["actions"]) - 1 and len(old["actions"]) == index + 2,
                "Unexpected continuation after mapped terminal VERIFY",
            )
            last = old["actions"][-1]
            require(
                last["selected_action"] == "stop"
                and not last["policy_head_executed"]
                and not last["stochastic_draw"]
                and sum(last["legal_mask"]) == 1,
                "Original removed suffix is not a forced unqueried STOP",
            )
        else:
            require(
                reference["after_state_sha256"] == row["after_state_sha256"],
                "Unmapped state transition differs",
            )
    require(
        len(mapped) <= 1
        and draws == sum(a["stochastic_draw"] for a in old["actions"])
        and policy_rng
        == old["final_rng_sha256"]["policy"]
        == new["final_rng_sha256"]["policy"],
        "Final policy RNG/draw schedule differs",
    )
    if not mapped:
        require(
            len(old["actions"]) == len(new["actions"])
            and old["terminal_state_sha256"] == new["terminal_state_sha256"],
            "An unmapped episode changed terminal metadata",
        )
    saving = (
        old["budget"]["spent_service_credits"] - new["budget"]["spent_service_credits"]
    )
    gain = new["service_only_return"] - old["service_only_return"]
    require(
        saving == 30 * len(mapped),
        "Service saving is not exactly the removed verification",
    )
    close_number(gain, saving * 0.0001, "paired service utility", 2e-15, 0)
    recomputed = {
        "case_id": case["case_id"],
        "case": case,
        "mapped_action_indices": mapped,
        "admissible_decisions": admissible,
        "policy_draws_old": draws,
        "policy_draws_new": draws,
        "core_transitions_each": len(old["core_trace_files"]),
        "service_credits_saved": saving,
        "service_return_gain": gain,
        "physical_return_difference_observed_only": new_close["net_with_audit_close"]
        - old_close["net_with_audit_close"],
        "four_media_and_all_owned_RNG_identical": True,
        "old_trajectory_sha256": inventory[old_name + "TRAJECTORY.json"]["sha256"],
        "new_trajectory_sha256": inventory[new_name + "TRAJECTORY.json"]["sha256"],
    }
    require(
        recomputed == original_pair,
        "Complete stored pair receipt differs from independent reconstruction",
    )
    return {
        "case_id": case["case_id"],
        "model_id": case["model_id"],
        "context": case["context"]["label"],
        "strategy": case["strategy"],
        "admissible_decisions": admissible,
        "mapped_pairs": len(mapped),
        "credits_saved": saving,
        "service_gain": gain,
        "physical_return_difference_observed_only": recomputed[
            "physical_return_difference_observed_only"
        ],
        "policy_draws_each": draws,
        "core_transitions_each": len(old["core_trace_files"]),
        "maximum_probability_pushforward_error": largest_mass_error,
        "status": "passed",
        "error": None,
    }


def array(value, shape, context):
    require(
        torch.is_tensor(value)
        and value.device.type == "cpu"
        and value.dtype == torch.float64
        and list(value.shape) == list(shape)
        and not value.requires_grad
        and value.grad_fn is None,
        "Raw tensor dtype/shape/graph differs: " + context,
    )
    result = value.numpy()
    require(bool(np.isfinite(result).all()), "Nonfinite raw saved tensor: " + context)
    return result


def array_close(expected, actual, context):
    difference = np.abs(expected - actual)
    require(
        bool(np.all(difference <= ATOL + RTOL * np.abs(actual))),
        "Saved elementwise gradient identity differs: " + context,
    )
    return float(difference.max(initial=0))


def inspect_gradient(case, metadata, payload, old, parameter_rows):
    require(
        payload["schema"] == "hepta.terminal-coalescing-neural-gradient-witness.v1"
        and payload["case"] == case
        and metadata["case_id"] == case["case_id"]
        and metadata["model_id"] == case["model_id"]
        and metadata["context"] == case["context"],
        "Gradient witness identity differs",
    )
    layout = payload["parameter_layout"]
    require(
        layout == metadata["parameter_layout"]
        and len({r["name"] for r in layout}) == len(layout),
        "Named parameter layout changed",
    )
    expected_layout = old["model_execution_snapshot"]["parameter_metadata"]
    require(
        {
            r["name"]: {k: r[k] for k in ("dtype", "shape", "requires_grad")}
            for r in layout
        }
        == expected_layout,
        "Saved gradient flags/shapes do not match actual execution snapshot",
    )
    require(
        all(
            r["numel"] == math.prod(r["shape"]) and r["dtype"] == "torch.float64"
            for r in layout
        ),
        "Malformed named parameter metadata",
    )
    width = expected_layout["actor.0.weight"]["shape"][1]
    logits = array(payload["logits"], (1, 7), "logits")
    features = array(payload["features"], (1, width), "features")
    coefficients = array(
        payload["fixed_action_loss_coefficients"], (7,), "coefficients"
    )
    require(
        tuple(coefficients) == COEFFICIENTS and set(payload["gradients"]) == set(FORMS),
        "Fixed coefficient or five-form population changed",
    )
    legal = old["actions"][0]["legal_mask"]
    require(
        legal[5] and legal[6] and old["actions"][0]["stochastic_draw"],
        "Raw gradient case is not the declared live initial law",
    )
    maximum = max(float(logits[0, i]) for i in range(7) if legal[i])
    exponentials = [
        math.exp(float(logits[0, i]) - maximum) if legal[i] else 0.0 for i in range(7)
    ]
    normalizer = math.fsum(exponentials)
    p = [x / normalizer for x in exponentials]
    for actual, expected in zip(
        old["actions"][0]["joint_action_probabilities"], p, strict=True
    ):
        close_number(actual, expected, "independent Python masked softmax", 2e-15, 0)
    mapped_coefficients = list(COEFFICIENTS)
    mapped_coefficients[5] = mapped_coefficients[6]
    expectation = math.fsum(
        probability * coefficient
        for probability, coefficient in zip(p, mapped_coefficients, strict=True)
    )
    oracle = np.asarray(
        [
            [
                probability * (coefficient - expectation)
                for probability, coefficient in zip(p, mapped_coefficients, strict=True)
            ]
        ],
        dtype=np.float64,
    )
    negative_oracle = np.zeros((1, 7), dtype=np.float64)
    negative_oracle[0, 5], negative_oracle[0, 6] = (
        -p[5] * COEFFICIENTS[6],
        p[5] * COEFFICIENTS[6],
    )
    reference = payload["gradients"]["latent_expectation"]
    all_names = {r["name"] for r in layout}
    trainable = {r["name"] for r in layout if r["requires_grad"]}
    counts = {
        "frozen_None_per_form": 0,
        "trainable_unused_None_per_form": 0,
        "trainable_used_per_form": 0,
        "used_parameter_elements_per_form": 0,
    }
    for row in layout:
        value = reference["parameters"][row["name"]]
        if not row["requires_grad"]:
            require(value is None, "Frozen gradient is not explicitly None")
            counts["frozen_None_per_form"] += 1
        elif value is None:
            counts["trainable_unused_None_per_form"] += 1
        else:
            counts["trainable_used_per_form"] += 1
            counts["used_parameter_elements_per_form"] += row["numel"]
    maximum_identity_error, maximum_oracle_error, elements_checked, stats = (
        0.0,
        0.0,
        0,
        {},
    )
    for form in FORMS:
        current = payload["gradients"][form]
        require(
            set(current) == {"parameters", "feature", "logit"}
            and set(current["parameters"]) == all_names,
            "A full named gradient map is incomplete",
        )
        largest, group_arrays = 0.0, {"actor": [], "generator": []}
        group_unused = {"actor": 0, "generator": 0}
        for row in layout:
            name = row["name"]
            given, ref = current["parameters"][name], reference["parameters"][name]
            require(
                (given is None) == (ref is None),
                "A representation changed None semantics: " + name,
            )
            if not row["requires_grad"]:
                require(given is None, "Frozen parameter acquired a gradient")
            group = "actor" if name.startswith("actor.") else "generator"
            if given is None:
                if name in trainable:
                    group_unused[group] += 1
                difference, checked_elements = None, 0
            else:
                actual_array = array(given, row["shape"], form + "/" + name)
                reference_array = array(ref, row["shape"], "reference/" + name)
                difference = float(
                    np.abs(reference_array - actual_array).max(initial=0)
                )
                largest = max(largest, difference)
                group_arrays[group].append(actual_array)
                checked_elements = row["numel"] if form != FORMS[-1] else 0
                if form != FORMS[-1]:
                    array_close(reference_array, actual_array, form + "/" + name)
                    elements_checked += checked_elements
                    maximum_identity_error = max(maximum_identity_error, difference)
            parameter_rows.append(
                {
                    "case_id": case["case_id"],
                    "model_id": case["model_id"],
                    "form": form,
                    "parameter_name": name,
                    "requires_grad": row["requires_grad"],
                    "is_None": given is None,
                    "shape": json.dumps(row["shape"]),
                    "numel": row["numel"],
                    "equal_to_reference_required": form != FORMS[-1],
                    "elements_compared": checked_elements,
                    "maximum_absolute_difference": difference,
                }
            )
        for key, shape in (("feature", features.shape), ("logit", logits.shape)):
            actual_array = array(current[key], shape, form + "/" + key)
            reference_array = array(reference[key], shape, "reference/" + key)
            difference = float(np.abs(reference_array - actual_array).max(initial=0))
            largest = max(largest, difference)
            if form != FORMS[-1]:
                array_close(reference_array, actual_array, form + "/" + key)
                elements_checked += actual_array.size
                maximum_identity_error = max(maximum_identity_error, difference)
        current_logit = current["logit"].numpy()
        expected_logit = oracle + negative_oracle if form == FORMS[-1] else oracle
        maximum_oracle_error = max(
            maximum_oracle_error,
            array_close(
                expected_logit, current_logit, form + " independent logit oracle"
            ),
        )
        observed = metadata["statistics"][form]
        require(
            current_logit.tolist() == observed["logit_gradient"],
            "Recorded logit gradient differs from raw tensor",
        )
        close_number(
            largest,
            observed["max_absolute_difference_from_latent_expectation"],
            "largest raw gradient difference",
        )
        groups = {}
        for group, arrays in group_arrays.items():
            groups[group] = {
                "used_tensors": len(arrays),
                "unused_tensors": group_unused[group],
                "nonzero_elements": sum(int(np.count_nonzero(a)) for a in arrays),
                "norm": math.sqrt(
                    math.fsum(float(np.sum(a * a, dtype=np.float64)) for a in arrays)
                ),
            }
            for field in ("used_tensors", "unused_tensors", "nonzero_elements"):
                require(
                    groups[group][field] == observed["groups"][group][field],
                    "Recorded full gradient group count differs",
                )
            close_number(
                groups[group]["norm"],
                observed["groups"][group]["norm"],
                "independent raw full gradient norm",
            )
        stats[form] = {
            "groups": groups,
            "maximum_absolute_difference_from_reference": largest,
        }
    require(
        stats["latent_expectation"]["groups"]["actor"]["nonzero_elements"] > 0
        and stats["latent_expectation"]["groups"]["generator"]["nonzero_elements"] > 0,
        "No nonzero retained live encoder-to-actor path",
    )
    observed_difference = (
        payload["gradients"][FORMS[-1]]["logit"].numpy() - reference["logit"].numpy()
    )
    negative_error = array_close(
        negative_oracle, observed_difference, "independent wrong-minus-correct formula"
    )
    expected_scale, observed_scale = (
        float(np.abs(negative_oracle).max()),
        float(np.abs(observed_difference).max()),
    )
    negative = metadata["negative_control"]
    require(
        negative["resolution_threshold"] == 1e-12
        and negative["resolved"] == (expected_scale > 1e-12 and observed_scale > 1e-12)
        and negative["unresolved_case_retained_without_reseeding_or_weight_edit"]
        is True,
        "Negative-control coverage changed",
    )
    close_number(
        p[5],
        negative["original_VERIFY_probability"],
        "negative-control VERIFY mass",
        2e-15,
        0,
    )
    array_close(
        negative_oracle,
        np.asarray(negative["expected_wrong_minus_correct_logit_gradient"]),
        "saved analytical negative oracle",
    )
    require(
        observed_difference.tolist()
        == negative["observed_wrong_minus_correct_logit_gradient"],
        "Saved negative-control observation differs from raw tensors",
    )
    for field, value in (
        ("expected_max_absolute_difference", expected_scale),
        ("observed_max_absolute_difference", observed_scale),
    ):
        close_number(value, negative[field], "negative-control scale")
    return {
        "case_id": case["case_id"],
        "model_id": case["model_id"],
        "context": case["context"]["label"],
        "status": "passed",
        "all_named_parameters": len(layout),
        **counts,
        "elementwise_values_compared_across_four_correct_forms": elements_checked,
        "maximum_identity_error": maximum_identity_error,
        "maximum_independent_logit_oracle_error": maximum_oracle_error,
        "negative_control_formula_error": negative_error,
        "negative_expected_scale": expected_scale,
        "negative_observed_scale": observed_scale,
        "negative_resolved": negative["resolved"],
        "raw_packet_sha256": metadata["raw_witness_sha256"],
        "statistics_recomputed": stats,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root, output = Path(args.root), Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(1)
    torch.set_grad_enabled(False)
    began = time.perf_counter()
    report = {
        "schema": "hepta.terminal-coalescing-independent-complete-raw-review.v2",
        "prior_audit_retained": {
            "script_sha256": "b6c831f1a2ccddde07f54ce2ad233c69bca6d3cea9faefec899f6886c906ca4a",
            "result_sha256": "80c55fae002a3e3cf212d5ff4da9d32cbe8ce206098d592bf1d24f300784a8ce",
            "correction": "Only stochastic choices have logp/logq; deterministic greedy and forced STOP retain exactly zero. No scientific source, request population, data, or gradient tolerance changed.",
        },
        "status": "failed_retained",
        "script_sha256": sha(__file__),
        "new_neural_requests": 0,
        "new_forward_calls": 0,
        "new_autograd_calls": 0,
        "new_optimizer_updates": 0,
        "random_draws_repeated": 0,
        "original_scientific_modules_imported": False,
        "safe_tensor_load_only": True,
        "torch": str(torch.__version__),
        "numpy": str(np.__version__),
        "python": sys.version,
        "scope": "complete raw bytes, paired actual trace/ledger/media, all saved named gradients and independent finite logit oracle; no unsaved terminal tensor reconstruction or codec-return gradient claim",
    }
    phase, pair_rows, gradient_rows, parameter_rows, failures = (
        "archive",
        [],
        [],
        [],
        [],
    )
    try:
        inventory, data, archive_receipt = inspect_archive(root, output)
        report["archive"] = archive_receipt
        get = lambda name: json.loads(data[name])
        result, plan = (
            get(SCIENTIFIC_PREFIX + "RESULTS.json"),
            get(SCIENTIFIC_PREFIX + "PLAN.json"),
        )
        phase = "frozen_source_claim_and_complete_population"
        source = verify_source(root)
        registry_path = (
            root.parent / "sampled-media-cv-training-v1/models44-v1/MODEL_REGISTRY.json"
        )
        registry = read(registry_path, REGISTRY)
        selected = [
            m
            for m in registry["models"]
            if m["kind"] in {"initial", "media_cv_trained"}
        ]
        wanted = {a + "--initial" for a in ANCESTORS} | {
            f"{a}--r{seed}--joint_media_cv_anchor"
            for a, seed in itertools.product(ANCESTORS, (2026120701, 2026120702))
        }
        require(
            len(selected) == 12 and {m["model_id"] for m in selected} == wanted,
            "Predeclared four-initial/eight-CV endpoint set differs",
        )
        models = [
            {
                key: m[key]
                for key in (
                    "model_id",
                    "ancestor",
                    "arm",
                    "replicate",
                    "kind",
                    "model_sha256",
                    "packet_sha256",
                )
            }
            for m in selected
        ]
        require(
            plan["models"] == models
            and plan["registry_sha256"] == REGISTRY
            and plan["source"]["manifest_sha256"] == SOURCE
            and plan["source"]["files"] == 116
            and plan["case_population_sha256"] == POPULATION
            and identity(plan["protocol"]) == plan["protocol_sha256"] == PROTOCOL,
            "Whole plan/source/model binding differs",
        )
        cases = rebuild_cases(models)
        require(cases == plan["cases"], "Complete case order, contexts or seeds differ")
        require(
            result["status"] == "qualified"
            and result["plan_sha256"] == PLAN
            and result["all_files_sha256"] == FILES
            and result["protocol_sha256"] == PROTOCOL
            and result["registry_sha256"] == REGISTRY
            and result["source"] == plan["source"]
            and result["runtime"] == plan["runtime"] == registry["runtime"]
            and result["optimizer_updates"] == 0
            and result["new_TRAIN_or_TEST"] is False,
            "Actual terminal result binding differs",
        )
        claim, admission, envelope = (
            get("claim/CLAIM.json"),
            get("claim/ADMISSION.json"),
            get("qualification/ENVELOPE.json"),
        )
        require(
            identity(claim["canonical"]) == claim["canonical_sha256"]
            and claim["canonical"] == admission["canonical"] == envelope["canonical"]
            and claim["canonical"]["source_sha256"] == SOURCE
            and claim["canonical"]["population_sha256"] == POPULATION
            and claim["canonical"]["registry_sha256"] == REGISTRY
            and claim["canonical"]["requests"] == 288
            and envelope["scientific_result_sha256"] == RESULT
            and envelope["scientific_success"] is True
            and envelope["returncode"] == 0,
            "Actual unique-launch metadata binding differs",
        )
        require(
            result["component_tests"]
            == {"ran": 6, "failures": 0, "errors": 0, "skips": 0},
            "Component-test receipt differs",
        )
        inputs = {}
        for source_id in range(6):
            payload = load_raw_packet(
                root, f"inputs/source-{source_id:03d}.pt", inventory
            )
            require(
                payload["namespace"] == NAMESPACE and payload["source_id"] == source_id,
                "Raw input packet role differs",
            )
            inputs[source_id] = {
                "public_sha256": tensor_tree_hash(payload["public"]),
                "target_sha256": tensor_tree_hash(payload["target"]),
            }
            del payload
        model_map = {m["model_id"]: m for m in models}
        for model in models:
            imported = get(SCIENTIFIC_PREFIX + model["model_id"] + "--IMPORT.json")
            require(
                all(
                    imported[key] == model[key]
                    for key in ("model_id", "model_sha256", "packet_sha256")
                )
                and imported["registry_sha256"] == REGISTRY
                and imported["history_used_for_qualification_updates"] is False,
                "Frozen-model import receipt differs",
            )
        require(
            len(result["paired_cases"]) == len(result["mapping_coverage"]) == 144,
            "Stored pair population is incomplete",
        )
        phase = "all_144_raw_pairs"
        totals = {"requests": 0, "media": 0, "core": 0, "ledger_events": 0}
        for index, case in enumerate(cases):
            try:
                prefix = SCIENTIFIC_PREFIX + "episodes/" + case["case_id"] + "/"
                old_name, new_name = prefix + "old/", prefix + "coalesced/"
                old, new = (
                    get(old_name + "TRAJECTORY.json"),
                    get(new_name + "TRAJECTORY.json"),
                )
                old_close, new_close = (
                    get(old_name + "AUDIT_CLOSE.json"),
                    get(new_name + "AUDIT_CLOSE.json"),
                )
                pair = get(SCIENTIFIC_PREFIX + case["case_id"] + "--PAIR.json")
                require(
                    pair == result["paired_cases"][index],
                    "Paired terminal receipt row differs",
                )
                for record, close, name in (
                    (old, old_close, old_name),
                    (new, new_close, new_name),
                ):
                    numbers = inspect_episode(
                        record,
                        close,
                        name,
                        case,
                        model_map[case["model_id"]],
                        inventory,
                        inputs,
                    )
                    totals["requests"] += 1
                    totals["media"] += numbers["media"]
                    totals["core"] += numbers["core"]
                    totals["ledger_events"] += numbers["events"]
                checked = inspect_pair(
                    case,
                    old,
                    new,
                    old_close,
                    new_close,
                    pair,
                    old_name,
                    new_name,
                    inventory,
                )
                coverage = {
                    "case_id": case["case_id"],
                    "model_id": case["model_id"],
                    "strategy": case["strategy"],
                    "context": case["context"],
                    "pairs": 1,
                    "admissible_decisions": checked["admissible_decisions"],
                    "mapped_pairs": checked["mapped_pairs"],
                }
                require(
                    coverage == result["mapping_coverage"][index],
                    "Zero/nonzero mapping coverage changed",
                )
                pair_rows.append(checked)
            except BaseException as error:
                failed = {
                    "case_id": case["case_id"],
                    "phase": phase,
                    **error_record(error),
                }
                failures.append(failed)
        report["actual_raw_counts"] = totals
        report["pairs_visited"] = len(cases)
        report["pairs_passed"] = len(pair_rows)
        require(
            totals["requests"]
            == result["actual_requests"]
            == result["attempted_requests"]
            == 288
            and totals["media"] == result["actual_media_files"] == 1152
            and totals["core"] == result["actual_core_traces"] == 228,
            "Full actual request/media/core denominators differ",
        )
        phase = "all_24_full_named_gradient_packets"
        gradient_cases = [
            case
            for case in cases
            if case["strategy"] == "dynamic"
            and case["context"]["label"] in {"budget_dominance", "horizon_dominance"}
        ]
        require(
            len(gradient_cases) == len(result["neural_gradient_cases"]) == 24,
            "Full gradient-case population differs",
        )
        for index, case in enumerate(gradient_cases):
            try:
                metadata = get(SCIENTIFIC_PREFIX + case["case_id"] + "--GRADIENT.json")
                require(
                    metadata == result["neural_gradient_cases"][index],
                    "Raw gradient receipt differs from terminal result",
                )
                relative = "gradients/" + case["case_id"] + ".pt"
                require(
                    metadata["raw_witness_path"] == case["case_id"] + ".pt"
                    and metadata["raw_witness_sha256"]
                    == inventory[SCIENTIFIC_PREFIX + relative]["sha256"]
                    and metadata["raw_witness_bytes"]
                    == inventory[SCIENTIFIC_PREFIX + relative]["bytes"],
                    "Raw full-gradient byte binding differs",
                )
                payload = load_raw_packet(root, relative, inventory)
                old = get(
                    SCIENTIFIC_PREFIX
                    + "episodes/"
                    + case["case_id"]
                    + "/old/TRAJECTORY.json"
                )
                gradient_rows.append(
                    inspect_gradient(case, metadata, payload, old, parameter_rows)
                )
                del payload
            except BaseException as error:
                failures.append(
                    {"case_id": case["case_id"], "phase": phase, **error_record(error)}
                )
        report["gradient_cases_visited"] = 24
        report["gradient_cases_passed"] = len(gradient_rows)
        require(
            len(pair_rows) == 144 and len(gradient_rows) == 24 and not failures,
            "An original case failed independent raw verification; none were discarded",
        )
        write_csv(output / "PAIR_REVIEW.csv", pair_rows)
        write(output / "GRADIENT_REVIEW.json", {"cases": gradient_rows})
        write_csv(output / "GRADIENT_PARAMETER_CHECKS.csv", parameter_rows)
        coverage = result["negative_control_coverage"]
        resolved = sum(r["negative_resolved"] for r in gradient_rows)
        require(
            coverage["fixed_cases"] == coverage["returned_cases"] == 24
            and coverage["resolved_cases"] == resolved
            and coverage["unresolved_cases_retained"] == 24 - resolved,
            "Unresolved negative controls were not preserved",
        )
        require(
            sha(root / "qualification-v1.tar.gz") == ARCHIVE
            and sha(registry_path) == REGISTRY
            and not torch.is_grad_enabled()
            and not any(name.startswith("experiments.") for name in sys.modules),
            "Read-only audit boundary or pinned input changed",
        )
        verify_source(root)
        report.update(
            status="passed",
            source_files_verified=len(source["files"]),
            source_inherited_files_unchanged=111,
            source_sha256=SOURCE,
            registry_sha256=REGISTRY,
            result_sha256=RESULT,
            plan_sha256=PLAN,
            complete_case_population_sha256=POPULATION,
            pairs_mapped=sum(r["mapped_pairs"] for r in pair_rows),
            pairs_without_mapping=sum(r["mapped_pairs"] == 0 for r in pair_rows),
            total_service_credits_saved=sum(r["credits_saved"] for r in pair_rows),
            maximum_probability_pushforward_error=max(
                r["maximum_probability_pushforward_error"] for r in pair_rows
            ),
            named_parameter_rows_checked=len(parameter_rows),
            correct_form_scalar_elements_checked=sum(
                r["elementwise_values_compared_across_four_correct_forms"]
                for r in gradient_rows
            ),
            maximum_gradient_identity_error=max(
                r["maximum_identity_error"] for r in gradient_rows
            ),
            maximum_independent_logit_oracle_error=max(
                r["maximum_independent_logit_oracle_error"] for r in gradient_rows
            ),
            maximum_negative_control_formula_error=max(
                r["negative_control_formula_error"] for r in gradient_rows
            ),
            resolved_negative_control_cases=resolved,
            unresolved_negative_control_cases_retained=24 - resolved,
            mathematical_scope="finite seven-action mapped-payoff policy identity; not a full trajectory or codec-return gradient",
            unsaved_terminal_tensor_values_recomputed=False,
            RNG_scope="original paired seeds, complete logged state hashes and draw schedules; no fresh categorical draws",
            physical_cost_dominance_claimed=False,
            all_original_inputs_unchanged=True,
        )
    except BaseException as error:
        report["failure"] = {"phase": phase, **error_record(error)}
    report["case_failures_retained"] = failures
    if pair_rows and not (output / "PAIR_REVIEW.csv").exists():
        write_csv(output / "PAIR_REVIEW.csv", pair_rows)
    if gradient_rows and not (output / "GRADIENT_REVIEW.json").exists():
        write(output / "GRADIENT_REVIEW.json", {"cases": gradient_rows})
    if parameter_rows and not (output / "GRADIENT_PARAMETER_CHECKS.csv").exists():
        write_csv(output / "GRADIENT_PARAMETER_CHECKS.csv", parameter_rows)
    report["wall_seconds"] = time.perf_counter() - began
    report["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    report["output_files"] = {
        p.name: {"bytes": p.stat().st_size, "sha256": sha(p)}
        for p in sorted(output.iterdir())
        if p.is_file()
    }
    write(output / "REVIEW.json", report)
    print(
        json.dumps(
            {
                "status": report["status"],
                "review_sha256": sha(output / "REVIEW.json"),
                "failure": report.get("failure"),
                "case_failures": len(failures),
            },
            allow_nan=False,
        ),
        flush=True,
    )
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
