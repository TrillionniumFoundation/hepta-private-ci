"""Independent read-only audit of the seven original Ordinary-study archives.

This program imports no study modules and executes no model or optimizer. Torch
is used only to load the already saved checkpoint tensors with weights_only=True.
The complete archive byte audit is a separately pinned prerequisite. This audit
rechecks extracted member bytes, population, history, checkpoints, and the actual
media/particle arithmetic that the original files make independently observable.
It does not reconstruct missing neural states, gradients, or raw Gaussian draws.
"""

import argparse
import ast
import collections
import copy
import csv
import hashlib
import json
import math
import pathlib
import platform
import re
import resource
import sys
import time
import traceback
import wave

import numpy as np
import PIL
from PIL import Image
import torch


BASE = pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-output-portfolio-456586c72ec9")
STAGE = BASE / "ordinary6-independent-audit-v1"
STAGE_SHA = "75a57f0d2cfc5a7dedb12acf85eaa367e0196d8ba7a15bdd19b6577d57ebdf1e"
SOURCE_SHA = "36303c54bf4b34043eabc877824888a3eaa782f99029343a67dddba1e9aa2cb9"
PROTOCOL_SHA = "8be1e65875acc4a7c8334fd3ace5a6d3d5bffa36fb2e973155f51a5fd182f60f"
ANCESTOR_SHA = "8c9886d38db879fe86a6904e1c19ba19f5ed604d5db89231ef9adf4d5277c9e0"
PUBLIC_SHA = "216b5e3c513b5d46a6b14284bb675e731a1c9443102355d21bc071783f26d147"
QUALIFIED_SHA = "99854400e861b201f67ec60a6f0a9c4eb9579964253eb6c20f5de977c85d114b"
PLAN_SCHEMA = "hepta.proper-observable-fitting-plan.v4"
UPDATE_SCHEMA = "hepta.complete-conditional-generator-update.v4"
RUN_SCHEMA = "hepta.conditional-law-fitting-run.v4"
COHORT_SCHEMA = "hepta.conditional-law-complete-cohort.v4"
CASE_SCHEMA = "hepta.conditional-law-complete-evaluation.v4"
NAMESPACE = "closure-v4-proper-conditional-fitting-20261207"
ANCESTORS = {
    "hepta-17-32": "61e71dc1f4923a6a8941592a769b857bbd2396d607c19e2f006fe3af4ea4076c",
    "ordinary-17-32": "7be4502a00063321358734340b85fafd87ca2e13df2eaba5341e362f0c2ab98f",
    "hepta-29-32": "9cb8143bce026ef0fc56cd7d5b2a1c1ab2591bf132de5aa12cf37622f885af78",
    "ordinary-29-32": "338c09aab1fa35370936aac53c93868ae86f6c8d0d69e3fe23d666ff89a522ac",
}
ARMS = (
    "joint_bound_k1",
    "joint_bound_k4",
    "reconstruction_k1",
    "reconstruction_k4",
    "kernel_cv_k4",
)
INDICES = (3, 4, 12, 16, 17, 19)
MEDIA = {
    "image": "image.png",
    "audio": "audio.wav",
    "video": "video.apng",
    "text": "text.txt",
}
SHAPES = {"image": (3, 16, 16), "audio": (1024,), "video": (4, 3, 16, 16), "text": (2,)}
DTYPES = {
    "image": np.dtype("uint8"),
    "audio": np.dtype("<i2"),
    "video": np.dtype("uint8"),
    "text": np.dtype("int64"),
}
HEADS = ("actor.", "critic.", "delivery_critic.")
EXPECTED_ENV = {
    "python": "3.13.18",
    "torch": "2.11.0+cpu",
    "numpy": "2.1.3",
    "pillow": "13.0.0",
    "platform": "Linux-6.18.55+-x86_64-with-glibc2.39",
    "device": "cpu",
    "torch_threads": 1,
    "torch_interop_threads": 1,
    "deterministic_algorithms": False,
}
COUNTS = collections.Counter()
ERRORS = {"arithmetic_checks": 0, "max_scaled_error": 0.0}
SOURCE_PINS = {}
TARGET_CACHE = {}
ENTRIES = {}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha(path):
    h = hashlib.sha256()
    with pathlib.Path(path).open("rb") as stream:
        while block := stream.read(1024 * 1024):
            h.update(block)
    return h.hexdigest()


def canonical(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def json_load(path):
    def pairs(values):
        out = {}
        for key, value in values:
            require(key not in out, "Duplicate JSON key")
            out[key] = value
        return out

    def invalid(value):
        raise ValueError("Nonfinite JSON number: " + value)

    return json.loads(
        pathlib.Path(path).read_bytes(), object_pairs_hook=pairs, parse_constant=invalid
    )


def write(path, value):
    pathlib.Path(path).write_text(
        json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


def close(actual, expected, label):
    a, b = np.asarray(actual, dtype=np.float64), np.asarray(expected, dtype=np.float64)
    require(
        a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all(),
        label + ": shape/finite",
    )
    difference = (
        float(np.max(np.abs(a - b) / np.maximum(1.0, np.maximum(np.abs(a), np.abs(b)))))
        if a.size
        else 0.0
    )
    ERRORS["arithmetic_checks"] += a.size
    ERRORS["max_scaled_error"] = max(ERRORS["max_scaled_error"], difference)
    require(
        difference <= 5e-11,
        label + ": arithmetic differs, scaled error=" + repr(difference),
    )


def valid_pin(value):
    require(
        type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None,
        "Malformed SHA256",
    )


def tensor_digest(value):
    h = hashlib.sha256()

    def visit(item):
        if torch.is_tensor(item):
            array = item.detach().cpu().contiguous()
            h.update(str((str(array.dtype), tuple(array.shape))).encode())
            h.update(array.numpy().tobytes())
        elif isinstance(item, dict):
            for key in sorted(item):
                h.update(str(key).encode())
                visit(item[key])
        elif isinstance(item, (list, tuple)):
            for child in item:
                visit(child)
        else:
            h.update(repr(item).encode())

    visit(value)
    return h.hexdigest()


def tensor_map_digest(values):
    h = hashlib.sha256()
    names = {
        np.dtype("float64"): "torch.float64",
        np.dtype("int64"): "torch.int64",
        np.dtype("uint8"): "torch.uint8",
        np.dtype("int16"): "torch.int16",
    }
    for key in sorted(values):
        value = np.ascontiguousarray(values[key])
        h.update(key.encode())
        h.update(str((names[value.dtype], tuple(value.shape))).encode())
        h.update(value.tobytes())
    return h.hexdigest()


def array_identity(values):
    h = hashlib.sha256()
    for key in sorted(values):
        value = np.asarray(values[key])
        require(not value.dtype.hasobject, "Object array is forbidden")
        h.update(
            json.dumps(
                [key, value.dtype.str, list(value.shape)], separators=(",", ":")
            ).encode()
        )
        h.update(np.ascontiguousarray(value).tobytes())
    return h.hexdigest()


def arrays(path):
    with np.load(path, allow_pickle=False) as saved:
        return {key: saved[key] for key in saved.files}


def observation(value):
    require(set(value) == set(SHAPES), "Canonical observation modalities")
    for name, shape in SHAPES.items():
        require(
            value[name].shape == shape and value[name].dtype == DTYPES[name],
            "Canonical observation shape/dtype",
        )
    require(
        np.min(value["audio"]) >= -32767 and np.max(value["audio"]) <= 32767,
        "PCM lattice bounds",
    )
    require(
        0 <= value["text"][0] < 63 and 0 <= value["text"][1] < 17,
        "Text alphabet bounds",
    )
    return value


def public_input(target, subset):
    result = {}
    for bit, name in enumerate(("image", "audio", "video")):
        value = target[name].astype(np.float64) / (
            32767.0 if name == "audio" else 255.0
        )
        mask = np.ones_like(value)
        if name == "image":
            mask[:, :, 6:10] = 0.0
        elif name == "audio":
            mask[256:768] = 0.0
        else:
            mask[1:3] = 0.0
        if not subset & (1 << bit):
            mask.fill(0.0)
        result[name] = np.where(mask != 0.0, value, np.zeros_like(value))[None]
        result[name + "_mask"] = mask[None]
    shape, tone = map(int, target["text"])
    require(shape < 4 and tone < 4, "Task instruction classes")
    result["tokens"] = np.asarray(
        [[1, 2 + shape, 6 + tone] if subset & 8 else [0, 0, 0]], dtype=np.int64
    )
    return result


def all_runs():
    return sorted(
        ((ancestor, arm) for ancestor in ANCESTORS for arm in ARMS),
        key=lambda row: (canonical([PLAN_SCHEMA, "run-order", *row]), row),
    )


def training_cases(update, arm, qualification):
    role = "QUALIFICATION" if qualification else "TRAIN"
    maximum = 2 if qualification else 256
    sources = sorted(
        range(maximum),
        key=lambda i: (canonical([PLAN_SCHEMA, role, "source-order", i]), i),
    )
    masks = sorted(
        range(1, 16),
        key=lambda m: (canonical([PLAN_SCHEMA, role, "mask-order", update, m]), m),
    )
    return [
        {
            "namespace": NAMESPACE + "/" + role.lower(),
            "source_id": sources[update],
            "subset": mask,
            "seeds": [
                (9700700000 if qualification else 9700600000)
                + update * 60
                + (mask - 1) * 4
                + i
                for i in range(4)
            ],
            "emission_seeds": [
                (9701300000 if qualification else 9701200000)
                + update * 60
                + (mask - 1) * 4
                + i
                for i in range(4)
            ],
            "schedule": ["shared"],
            "update": update,
            "arm": arm,
        }
        for mask in masks
    ]


def development_case(source, subset, qualification):
    offset = source * 15 + subset - 1
    return {
        "namespace": NAMESPACE + ("/qualification" if qualification else "/dev"),
        "source_id": source,
        "subset": subset,
        "schedule": ["shared"],
        "core_seeds": [
            (9701400000 if qualification else 9700800000) + offset * 32 + i
            for i in range(32)
        ],
        "emission_seeds": [
            (9701500000 if qualification else 9700900000) + offset * 4 + i
            for i in range(4)
        ],
    }


def binding(ancestor, arm):
    return {
        "source_manifest_sha256": SOURCE_SHA,
        "protocol_sha256": PROTOCOL_SHA,
        "original_ancestor_manifest_sha256": ANCESTOR_SHA,
        "ancestor": ancestor,
        "ancestor_file_sha256": ANCESTORS[ancestor],
        "arm": arm,
        "run_id": ancestor + "--" + arm,
    }


def initial_history():
    return {
        "schema": UPDATE_SCHEMA + ".history",
        "completed_updates": 0,
        "rows": [
            {"subset": m, "count": 0, "sum": 0.0, "mean": 0.0} for m in range(1, 16)
        ],
    }


class Archive:
    def __init__(self, row):
        inventory = pathlib.Path(row["member_inventory"])
        require(sha(inventory) == row["inventory_sha256"], "Whole-member inventory pin")
        self.members = json_load(inventory)["regular_files"]
        self.root = pathlib.Path(row["extracted_root"])
        require(
            row["byte_retention_status"] == "all_members_and_whole_archive_verified",
            "Prerequisite raw archive byte audit",
        )
        require(len(self.members) == row["regular_files"], "Archive member count")
        actual = set()
        for path in self.root.rglob("*"):
            require(not path.is_symlink(), "Extracted symlink")
            if path.is_file():
                name = path.relative_to(self.root).as_posix()
                actual.add(name)
                require(name in self.members, "Extra extracted member")
                expected = self.members[name]
                require(
                    path.stat().st_size == expected["bytes"]
                    and sha(path) == expected["sha256"],
                    "Extracted bytes differ from original archive: " + name,
                )
        require(actual == set(self.members), "Missing extracted member")
        COUNTS["original_members_rechecked"] += len(actual)

    def relative(self, path):
        return pathlib.Path(path).relative_to(self.root).as_posix()

    def pin(self, path):
        return self.members[self.relative(path)]["sha256"]

    def inventory(self, directory, final_name):
        directory = pathlib.Path(directory)
        result = json_load(directory / "ALL_FILES.json")
        expected = {}
        prefix = self.relative(directory) + "/"
        for name, row in self.members.items():
            if name.startswith(prefix):
                tail = name[len(prefix) :]
                if tail not in {"ALL_FILES.json", final_name}:
                    expected[tail] = row
        require(result["files"] == expected, "Nested ALL_FILES exact population")
        COUNTS["nested_inventories"] += 1
        return expected


def snapshot(value):
    require(
        value["torch_version"] == EXPECTED_ENV["torch"]
        and value["torch_num_threads"] == 1
        and value["torch_num_interop_threads"] == 1
        and value["torch_deterministic_algorithms"] is False,
        "Original execution profile",
    )
    require(
        value["global_hooks_absent"]
        == [
            "_global_backward_hooks",
            "_global_backward_pre_hooks",
            "_global_buffer_registration_hooks",
            "_global_forward_hooks",
            "_global_forward_hooks_always_called",
            "_global_forward_hooks_with_kwargs",
            "_global_forward_pre_hooks",
            "_global_module_registration_hooks",
            "_global_parameter_registration_hooks",
        ]
        and value["instance_overrides_absent"] is True,
        "Original hooks declaration",
    )
    for name, pin in value["source_sha256"].items():
        require(SOURCE_PINS[name] == pin, "Execution source pin")
    require(
        all(row["training"] is False for row in value["modules"].values()),
        "Evaluation mode during original fit",
    )
    for name, row in value["parameter_metadata"].items():
        require(
            row["requires_grad"] is (not name.startswith(HEADS)),
            "Generator/head requires_grad partition",
        )
        require(row["dtype"] == "torch.float64", "Original generator precision")
    valid_pin(value["parameter_state_sha256"])


def checkpoint(path, archive, ancestor, arm, completed):
    receipt = json_load(str(path) + ".json")
    require(
        receipt["schema"] == UPDATE_SCHEMA + ".checkpoint-receipt"
        and receipt["bindings"] == binding(ancestor, arm)
        and receipt["arm"] == arm
        and receipt["completed_updates"] == completed
        and receipt["file_sha256"] == archive.pin(path)
        and receipt["bytes"] == path.stat().st_size
        and receipt["optimizer_and_history_retained"] is True,
        "Checkpoint independent binding",
    )
    payload = torch.load(path, map_location="cpu", weights_only=True)
    require(
        set(payload)
        == {
            "schema",
            "arm",
            "completed_updates",
            "model",
            "buffers",
            "execution",
            "optimizer",
            "history",
            "bindings",
            "randomness",
        },
        "Checkpoint complete payload fields",
    )
    require(
        payload["schema"] == UPDATE_SCHEMA + ".checkpoint"
        and payload["bindings"] == receipt["bindings"]
        and payload["arm"] == arm
        and payload["completed_updates"] == completed
        and tensor_digest(payload) == receipt["payload_sha256"],
        "Actual checkpoint tensor identity",
    )
    execution = payload["execution"]
    snapshot(execution)
    require(
        canonical(execution) == receipt["model_execution_sha256"]
        and tensor_digest(payload["model"]) == execution["parameter_state_sha256"],
        "Actual checkpoint model/execution digest",
    )
    names = execution["parameter_metadata"]
    require(
        set(payload["model"])
        == set(names)
        | {name for name, row in execution["buffers"].items() if row["persistent"]},
        "Checkpoint model complete state_dict",
    )
    for name, row in names.items():
        tensor = payload["model"][name]
        require(
            str(tensor.dtype) == row["dtype"]
            and list(tensor.shape) == row["shape"]
            and bool(torch.isfinite(tensor).all()),
            "Checkpoint parameter shape/dtype/finite",
        )
    require(
        set(payload["buffers"]) == set(execution["buffers"]),
        "All persistent/nonpersistent buffers",
    )
    for name, tensor in payload["buffers"].items():
        row = execution["buffers"][name]
        require(
            str(tensor.dtype) == row["dtype"]
            and list(tensor.shape) == row["shape"]
            and tensor_digest(tensor) == row["tensor_sha256"],
            "Actual checkpoint buffer identity",
        )
    optimizer = payload["optimizer"]
    require(
        set(optimizer) == {"state", "param_groups"}
        and len(optimizer["param_groups"]) == 1,
        "One complete Adam optimizer",
    )
    group = optimizer["param_groups"][0]
    parameter_names = [
        name
        for name in payload["model"]
        if name in names and names[name]["requires_grad"]
    ]
    require(
        group["params"] == list(range(len(parameter_names)))
        and group["lr"] == 0.001
        and tuple(group["betas"]) == (0.9, 0.999)
        and group["eps"] == 1e-8
        and group["weight_decay"] == 0.0
        and all(
            group.get(k, False) is False
            for k in (
                "amsgrad",
                "maximize",
                "capturable",
                "differentiable",
                "decoupled_weight_decay",
            )
        )
        and group.get("foreach") is None
        and group.get("fused") is None,
        "Original Adam membership/hyperparameters",
    )
    require(
        set(optimizer["state"])
        == (set(range(len(parameter_names))) if completed else set()),
        "Adam complete state population",
    )
    for index, values in optimizer["state"].items():
        require(
            set(values) == {"step", "exp_avg", "exp_avg_sq"}
            and float(values["step"]) == completed,
            "Actual Adam completed step",
        )
        parameter = payload["model"][parameter_names[index]]
        for key in ("exp_avg", "exp_avg_sq"):
            value = values[key]
            require(
                value.shape == parameter.shape
                and value.dtype == parameter.dtype
                and bool(torch.isfinite(value).all()),
                "Actual Adam moment shape/dtype/finite",
            )
    require(
        payload["history"]["completed_updates"] == completed,
        "Checkpoint history prefix",
    )
    COUNTS["checkpoint_payloads_weights_only_verified"] += 1
    return {
        "receipt": receipt,
        "history": payload["history"],
        "execution": execution,
        "optimizer_sha256": tensor_digest(optimizer),
        "generator_sha256": tensor_digest(
            {
                name: value
                for name, value in payload["model"].items()
                if not name.startswith(HEADS)
            }
        ),
        "frozen_heads_sha256": tensor_digest(
            {name: payload["model"][name] for name in names if name.startswith(HEADS)}
        ),
    }


def source_receipt(path, target, case):
    value = json_load(path)
    require(
        value["profile"] == "hepta.conditional-mechanism.integer-observable.v4"
        and value["namespace"] == case["namespace"]
        and value["source_id"] == case["source_id"]
        and value["observation_sha256"] == array_identity(target)
        and value["numpy_version"] == EXPECTED_ENV["numpy"],
        "Original target/source binding",
    )
    seed = int.from_bytes(
        hashlib.sha256(
            f"{value['profile']}:{case['namespace']}:{case['source_id']}".encode()
        ).digest()[:8],
        "little",
    )
    require(value["seed"] == seed, "Original source seed formula")
    key = (case["namespace"], case["source_id"])
    previous = TARGET_CACHE.setdefault(key, value["observation_sha256"])
    require(
        previous == value["observation_sha256"],
        "Paired underlying source target differs across endpoints",
    )
    factors = value["factors"]
    require(
        int(target["text"][0]) == factors["shape"]
        and int(target["text"][1]) == factors["tone"]
        and 5.0 <= factors["cx"] <= 10.0
        and 5.0 <= factors["cy"] <= 10.0
        and -0.1 <= factors["phase"] <= 0.1,
        "Retained private factor bounds",
    )


def transition(rows):
    require(len(rows) == 1, "Exactly one original shared transition")
    row = rows[0]
    require(
        row["action"] == "shared"
        and row["content_revision"] == 1
        and row["core_transition_count"] == 1
        and row["sampled_core_executed"] is True
        and row["cache_hit"] is False,
        "Original shared core transition contract",
    )
    for name in (
        "complete_core_trace_sha256",
        "innovation_sha256",
        "kernel_log_mass_sha256",
    ):
        valid_pin(row[name])
    COUNTS["transition_receipts_hash_only"] += 1


def logsumexp(values):
    values = [float(x) for x in values]
    require(values and all(math.isfinite(x) for x in values), "Finite log masses")
    maximum = max(values)
    return maximum + math.log(math.fsum(math.exp(x - maximum) for x in values))


def update(
    directory,
    archive,
    arm,
    index,
    history,
    before_execution,
    before_optimizer,
    qualification,
):
    plan = json_load(directory / "PLAN.json")
    cases = training_cases(index, arm, qualification)
    require(
        plan["profile"] == UPDATE_SCHEMA
        and plan["arm"] == arm
        and plan["update"] == index
        and plan["qualification"] is qualification
        and plan["cases"] == cases
        and plan["history_before"] == history,
        "Complete update plan/history/population",
    )
    snapshot(plan["model_before"])
    if before_execution is not None:
        require(
            canonical(plan["model_before"]) == before_execution,
            "Consecutive actual model identity chain",
        )
    if before_optimizer is not None:
        require(
            plan["optimizer_before_sha256"] == before_optimizer,
            "Consecutive Adam identity chain",
        )
    target = observation(arrays(directory / "TARGET.npz"))
    source_receipt(directory / "SOURCE.json", target, cases[0])
    require(
        {p.name for p in directory.glob("CASE-*.json")}
        == {f"CASE-{i:02d}.json" for i in range(15)},
        "All fifteen case files",
    )
    values = {}
    particle_bundles = 0
    for position, case in enumerate(cases):
        row = json_load(directory / f"CASE-{position:02d}.json")
        public = public_input(target, case["subset"])
        require(
            row["case"] == case
            and row["case_id"] == canonical(case)
            and row["baseline_from_prior_completed_updates"]
            == history["rows"][case["subset"] - 1]["mean"]
            and row["target_sha256"] == array_identity(target)
            and row["public_sha256"] == tensor_map_digest(public),
            "Actual training case/input/old-baseline binding",
        )
        value = row["objective"]
        require(
            type(value) in (int, float) and math.isfinite(value),
            "Finite completed objective",
        )
        values[case["subset"]] = value
        receipt = row["objective_receipt"]
        require(len(receipt["particles"]) == 4, "Complete K4 population")
        if arm == "kernel_cv_k4":
            require(
                receipt["model_execution_sha256"] == canonical(plan["model_before"])
                and receipt["public_sha256"] == row["public_sha256"]
                and receipt["target_sha256"] == row["target_sha256"]
                and receipt["same_canonical_joint_kernel_objective"] is True
                and receipt["text_analytically_integrated"] is True,
                "Original kernel estimator identity",
            )
            item = row["particle_file"]
            require(
                item["path"] == f"PARTICLES-{position:02d}.npz"
                and item["canonical_bundles"] == 4
                and archive.pin(directory / item["path"]) == item["sha256"]
                and (directory / item["path"]).stat().st_size == item["bytes"],
                "Complete raw canonical K4 bundle file",
            )
            raw = arrays(directory / item["path"])
            require(
                set(raw) == {f"p{i}_{name}" for i in range(4) for name in SHAPES},
                "Canonical particle array keys",
            )
            for i, particle in enumerate(receipt["particles"]):
                obs = observation({name: raw[f"p{i}_{name}"] for name in SHAPES})
                require(
                    particle["core_seed"] == case["seeds"][i]
                    and particle["emission_seed"] == case["emission_seeds"][i]
                    and particle["observation_sha256"] == array_identity(obs),
                    "Original K4 canonical draw/seed identity",
                )
                transition(particle["transitions"])
                for key in (
                    "terminal_state_sha256",
                    "final_core_rng_sha256",
                    "final_emission_rng_sha256",
                    "raw_latents_sha256",
                ):
                    valid_pin(particle[key])
            particle_bundles += 4
        else:
            require(
                row["particle_file"] is None,
                "Non-kernel arm has no canonical training bundle claim",
            )
            for i, particle in enumerate(receipt["particles"]):
                require(
                    particle["seed"] == case["seeds"][i], "Training core seed order"
                )
                transition(particle["steps"])
                valid_pin(particle["terminal_state_sha256"])
                valid_pin(particle["final_rng_sha256"])
            if arm == "reconstruction_k4":
                scores = receipt["negative_supervised_loss"]
                require(
                    len(scores) == 4 and all(math.isfinite(x) for x in scores),
                    "Retained reconstruction scores",
                )
                close(
                    value,
                    math.fsum(scores) / 4,
                    "Reported reconstruction objective from retained particle scores",
                )
                close(
                    receipt["score_baselines"],
                    [math.fsum(scores[:i] + scores[i + 1 :]) / 3 for i in range(4)],
                    "Leave-one-particle reconstruction baseline",
                )
            else:
                require(
                    arm == "joint_bound_k4"
                    and receipt["normalization_coordinates"] == 4866
                    and receipt["historical_mean_for_K1"] is None
                    and receipt["model_execution_sha256"]
                    == canonical(plan["model_before"])
                    and receipt["public_input_sha256"] == row["public_sha256"]
                    and receipt["observation_sha256"] == tensor_map_digest(target),
                    "Original joint-bound identity",
                )
                masses = []
                for particle in receipt["particles"]:
                    require(
                        set(particle["modality_log_masses"]) == set(SHAPES),
                        "Complete four-modality log mass",
                    )
                    masses.append(math.fsum(particle["modality_log_masses"].values()))
                normalizer = logsumexp(masses)
                close(
                    value,
                    (normalizer - math.log(4)) / 4866,
                    "Finite-K bound from full retained component log masses",
                )
                # The masses can be around -1e6. Subtracting an already
                # rounded unshifted logsumexp loses the small normalization
                # term. Normalize shifted exponentials directly instead.
                shifted = [math.exp(x - max(masses)) for x in masses]
                denominator = math.fsum(shifted)
                close(
                    receipt["normalized_particle_weights"],
                    [x / denominator for x in shifted],
                    "Normalized four-particle weights",
                )
    actual = json_load(directory / "UPDATE.json")
    expected_history = copy.deepcopy(history)
    expected_history["completed_updates"] += 1
    for entry in expected_history["rows"]:
        entry["sum"] = math.fsum((entry["sum"], values[entry["subset"]]))
        entry["count"] += 1
        entry["mean"] = entry["sum"] / entry["count"]
    require(
        actual["schema"] == UPDATE_SCHEMA
        and actual["arm"] == arm
        and actual["update"] == index
        and actual["completed_masks"] == 15
        and actual["actual_latent_particle_paths"] == 60
        and actual["canonical_particle_bundles_retained"] == particle_bundles
        and actual["history_after"] == expected_history
        and actual["history_commit_after_complete_batch_and_step"] is True
        and actual["actor_and_critics_unchanged"] is True,
        "Complete actual update receipt/history",
    )
    close(
        actual["mean_objective"],
        math.fsum(values.values()) / 15,
        "Complete update mean",
    )
    norm = actual["gradient_preclip_l2"]
    require(math.isfinite(norm) and norm >= 0, "Original finite preclip norm")
    close(
        actual["torch_clip_scale"], min(1.0, 5.0 / (norm + 1e-6)), "Original clip scale"
    )
    absent = actual["absent_trainable_gradients_written_as_zero"]
    require(
        len(absent) == len(set(absent))
        and all(
            name in plan["model_before"]["parameter_metadata"]
            and not name.startswith(HEADS)
            for name in absent
        ),
        "Explicit original None-to-zero entries",
    )
    for key in (
        "gradient_before_clip_sha256",
        "gradient_after_clip_sha256",
        "model_after_sha256",
        "optimizer_after_sha256",
    ):
        valid_pin(actual[key])
    if actual["torch_clip_scale"] == 1:
        require(
            actual["gradient_before_clip_sha256"]
            == actual["gradient_after_clip_sha256"],
            "Unclipped gradient digest equality",
        )
    COUNTS["qualification_updates" if qualification else "formal_updates"] += 1
    COUNTS[
        "qualification_training_cases" if qualification else "formal_training_cases"
    ] += 15
    COUNTS[
        "qualification_training_latents" if qualification else "formal_training_latents"
    ] += 60
    COUNTS["canonical_training_bundles"] += particle_bundles
    return expected_history, actual


def decode_bundle(directory):
    require(
        {p.name for p in directory.iterdir()} == set(MEDIA.values()),
        "Complete four-file actual delivery",
    )
    with Image.open(directory / "image.png") as picture:
        require(
            picture.format == "PNG"
            and picture.mode == "RGB"
            and picture.size == (16, 16)
            and getattr(picture, "n_frames", 1) == 1,
            "Actual PNG format",
        )
        image = np.asarray(picture).copy().transpose(2, 0, 1)
    with wave.open(str(directory / "audio.wav"), "rb") as sound:
        require(
            sound.getnchannels() == 1
            and sound.getsampwidth() == 2
            and sound.getframerate() == 2048
            and sound.getnframes() == 1024
            and sound.getcomptype() == "NONE",
            "Actual PCM format",
        )
        audio = np.frombuffer(sound.readframes(1025), dtype="<i2").copy()
    frames = []
    with Image.open(directory / "video.apng") as movie:
        require(
            movie.format == "PNG"
            and movie.size == (16, 16)
            and not movie.info.get("default_image", False),
            "Actual APNG format",
        )
        for index in range(movie.n_frames):
            movie.seek(index)
            duration = movie.info.get("duration")
            require(
                type(duration) in (int, float) and duration in (120, 240, 360, 480),
                "Lossless APNG timing",
            )
            frame = np.asarray(movie.convert("RGB")).copy().transpose(2, 0, 1)
            frames.extend([frame] * int(duration / 120))
    require(len(frames) == 4, "Exactly four expanded APNG frames")
    raw = (directory / "text.txt").read_bytes()
    match = re.fullmatch(rb"action=(0|[1-9][0-9]*);sound=(0|[1-9][0-9]*)\n", raw)
    require(match is not None, "Actual structured text syntax")
    text = np.array([int(match[1]), int(match[2])], dtype=np.int64)
    return observation(
        {"image": image, "audio": audio, "video": np.stack(frames), "text": text}
    )


def pair_calibration(laws, reference):
    require(
        laws.ndim == 2
        and laws.shape[0] == 32
        and np.isfinite(laws).all()
        and np.min(laws) >= 0,
        "Full latent class laws",
    )
    close(laws.sum(1), np.ones(32), "Complete class probability normalization")
    average = np.asarray([math.fsum(laws[:, i]) / 32 for i in range(laws.shape[1])])
    plugin = math.fsum(
        (float(a) - float(b)) ** 2 for a, b in zip(average, reference, strict=True)
    )
    bias = math.fsum(
        (float(laws[i, j]) - float(average[j])) ** 2
        for i in range(32)
        for j in range(len(average))
    ) / (32 * 31)
    return {
        "mean_probability": average.tolist(),
        "plug_in_squared_error": plugin,
        "estimated_MC_upward_bias": bias,
        "unbiased_pair_squared_error": plugin - bias,
    }


def verify_calibration(actual, computed, label):
    for key, expected in computed.items():
        close(actual[key], expected, label + ": " + key)
    require(
        actual["negative_estimates_clipped"] is False
        and actual["finite_PRNG_independence_certified"] is False,
        "No clipping/PRNG certificate",
    )


def continuous_distance(left, right):
    return math.fsum(
        float(
            np.square(
                (left[name].astype(np.float64) - right[name].astype(np.float64))
                / (32767.0 if name == "audio" else 255.0)
            ).mean()
        )
        for name in ("image", "audio", "video")
    )


def kernel_expectations(draws, laws, target):
    targets = []
    pairs = np.zeros((4, 4), dtype=np.float64)
    for i in range(4):
        distance = continuous_distance(draws[i], target)
        terms = []
        for bandwidth in (0.1, 0.3, 1.0):
            unequal = math.exp(-1.0 / (2 * bandwidth**2))
            text = math.prod(
                unequal + (1 - unequal) * float(laws[h][i, int(target["text"][h])])
                for h in range(2)
            )
            terms.append(math.exp(-distance / (2 * bandwidth**2)) * text)
        targets.append(math.fsum(terms) / 3)
        for j in range(4):
            if i == j:
                continue
            distance = continuous_distance(draws[i], draws[j])
            terms = []
            for bandwidth in (0.1, 0.3, 1.0):
                unequal = math.exp(-1.0 / (2 * bandwidth**2))
                text = math.prod(
                    unequal
                    + (1 - unequal)
                    * math.fsum(
                        float(a) * float(b)
                        for a, b in zip(laws[h][i], laws[h][j], strict=True)
                    )
                    for h in range(2)
                )
                terms.append(math.exp(-distance / (2 * bandwidth**2)) * text)
            pairs[i, j] = math.fsum(terms) / 3
    score = 2 * math.fsum(targets) / 4 - math.fsum(pairs.flat) / 12
    return targets, pairs, score


def evaluate_case(directory, archive, case, execution):
    result = json_load(directory / "RESULT.json")
    plan = json_load(directory / "PLAN.json")
    require(
        result["schema"] == CASE_SCHEMA
        and result["case"] == case
        and result["case_id"] == canonical(case)
        and plan["case"] == case
        and plan["case_id"] == canonical(case)
        and plan["model_execution_sha256"]
        == execution
        == result["model_execution_sha256"]
        and plan["nested_likelihood_particles"] == [1, 4, 16, 32]
        and plan["actual_delivery_draws"] == 4,
        "Actual complete evaluation identity",
    )
    require(
        result["actual_latent_particle_paths"] == 32
        and result["actual_bundles"] == 4
        and result["actual_generation_media_files"] == 16
        and len(result["particles"]) == 32
        and len(result["deliveries"]) == 4,
        "Evaluation full latent/delivery population",
    )
    target = observation(arrays(directory / "TARGET.npz"))
    source_receipt(directory / "SOURCE.json", target, case)
    public = public_input(target, case["subset"])
    require(
        result["target_sha256"] == array_identity(target)
        and result["public_sha256"] == tensor_map_digest(public),
        "Evaluation target/public bytes",
    )
    saved = result["particle_arrays"]
    require(
        saved["path"] == "PARTICLES.npz"
        and saved["sha256"] == archive.pin(directory / saved["path"])
        and saved["bytes"] == (directory / saved["path"]).stat().st_size,
        "Raw evaluation particle arrays",
    )
    raw = arrays(directory / saved["path"])
    expected_keys = (
        {"joint_log_mass", "kernel_targets", "kernel_pairs"}
        | {"modality_log_mass_" + m for m in SHAPES}
        | {f"text_{kind}head_{h}" for h in range(2) for kind in ("", "log_")}
    )
    require(
        set(raw) == expected_keys and all(np.isfinite(a).all() for a in raw.values()),
        "Complete finite particle array population",
    )
    require(
        raw["joint_log_mass"].shape == (32,)
        and raw["kernel_targets"].shape == (4,)
        and raw["kernel_pairs"].shape == (4, 4),
        "Particle scalar-array shapes",
    )
    for name in SHAPES:
        require(
            raw["modality_log_mass_" + name].shape == (32,),
            "Four modality particle mass shapes",
        )
    close(
        raw["joint_log_mass"],
        [
            math.fsum(float(raw["modality_log_mass_" + name][i]) for name in SHAPES)
            for i in range(32)
        ],
        "Joint full component mass",
    )
    draws = []
    for index, particle in enumerate(result["particles"]):
        require(
            particle["index"] == index
            and particle["core_seed"] == case["core_seeds"][index]
            and particle["complete_H_log_mass"] is None
            and particle["complete_H_log_mass_status"]
            == "not_computed_in_the_forward_only_no_grad_profile",
            "Forward-only original latent receipt",
        )
        valid_pin(particle["terminal_state_sha256"])
        valid_pin(particle["final_core_rng_sha256"])
        transition(particle["transitions"])
        if index >= 4:
            require("emission_seed" not in particle, "No unowned actual emission claim")
            continue
        delivery = result["deliveries"][index]
        require(
            delivery["index"] == index
            and delivery["directory"] == f"DRAW-{index:02d}"
            and set(delivery["files"]) == set(MEDIA)
            and particle["emission_seed"] == case["emission_seeds"][index],
            "Owned actual delivery identity",
        )
        for modality, filename in MEDIA.items():
            require(
                archive.pin(directory / delivery["directory"] / filename)
                == delivery["files"][modality],
                "Actual media file bytes",
            )
        decoded = decode_bundle(directory / delivery["directory"])
        require(
            array_identity(decoded) == particle["observation_sha256"],
            "Independently decoded complete observation identity",
        )
        draws.append(decoded)
        for name in ("image", "audio", "video"):
            mask = public[name + "_mask"][0] != 0
            close(
                delivery["media_MSE"][name],
                float(
                    np.square(
                        (decoded[name].astype(np.float64) - target[name])
                        / (32767.0 if name == "audio" else 255.0)
                    ).mean()
                ),
                "Actual media MSE",
            )
            require(
                delivery["known_coordinate_diagnostics"][name]
                == {
                    "public_known_coordinates": int(mask.sum()),
                    "known_integer_mismatches": int(
                        (decoded[name][mask] != target[name][mask]).sum()
                    ),
                },
                "Known-coordinate actual integer mismatches",
            )
        require(
            delivery["text_correct"]
            == [
                bool(a == b)
                for a, b in zip(decoded["text"], target["text"], strict=True)
            ],
            "Actual text accuracy",
        )
        COUNTS["media_files_decoded"] += 4
    metrics = {}
    for count in (1, 4, 16, 32):
        value = (logsumexp(raw["joint_log_mass"][:count]) - math.log(count)) / 4866
        close(
            result["normalized_joint_log_mean_emission"][str(count)],
            value,
            "Nested joint log-mean diagnostic",
        )
        metrics["joint_log_mean_K" + str(count)] = value
    laws = []
    for head, (name, classes) in enumerate((("shape", 63), ("tone", 17))):
        probability = raw[f"text_head_{head}"]
        logs = raw[f"text_log_head_{head}"]
        require(
            probability.shape == logs.shape == (32, classes),
            "Complete per-latent finite text alphabets",
        )
        close(probability, np.exp(logs), "Retained class law versus log law")
        laws.append(probability)
        label = int(target["text"][head])
        reference = np.zeros(classes)
        reference[label] = 1.0
        brier = pair_calibration(probability, reference)
        actual = result["text"][name]
        verify_calibration(
            actual["unbiased_Brier"], brier, "Actual text Brier particle pair"
        )
        metrics[name + "_Brier_U"] = brier["unbiased_pair_squared_error"]
        subset = case["subset"]
        prior = None
        if subset & 8:
            prior = [float(i == label) for i in range(4)]
        elif name == "shape" and subset == 2:
            prior = [0.55, 0.25, 0.15, 0.05]
        elif name == "tone" and not subset & 2:
            prior = [0.4, 0.3, 0.2, 0.1]
        require(
            actual["known_conditional_law"] == prior, "Known conditional-law population"
        )
        if prior is None:
            require(
                actual["known_law_calibration"] is None,
                "Undefined law calibration remains undefined",
            )
            metrics[name + "_known_law_L2_U"] = None
        else:
            reference.fill(0.0)
            reference[:4] = prior
            calibration = pair_calibration(probability, reference)
            verify_calibration(
                actual["known_law_calibration"],
                calibration,
                "Known-law particle-pair calibration",
            )
            metrics[name + "_known_law_L2_U"] = calibration[
                "unbiased_pair_squared_error"
            ]
        outside = math.fsum(probability[:, 4:].flat) / 32
        close(
            actual["outside_four_task_classes_mass"],
            outside,
            "Complete outside-task class mass",
        )
        metrics[name + "_outside_task_mass"] = outside
        for count in (1, 4, 16, 32):
            value = logsumexp(logs[:count, label]) - math.log(count)
            close(
                actual["finite_particle_log_score_by_K"][str(count)],
                value,
                "Retained finite-particle class log score",
            )
            metrics[name + "_log_mean_K" + str(count)] = value
    targets, pairs, score = kernel_expectations(draws, laws, target)
    close(
        raw["kernel_targets"],
        targets,
        "Exact-text integrated actual joint target kernel",
    )
    close(raw["kernel_pairs"], pairs, "Complete off-diagonal actual joint pair kernel")
    close(
        result["joint_kernel_U_statistic_K4"],
        score,
        "Actual proper joint kernel U statistic",
    )
    metrics["joint_kernel_K4"] = score
    for name in ("image", "audio", "video"):
        metrics[name + "_MSE"] = (
            math.fsum(r["media_MSE"][name] for r in result["deliveries"]) / 4
        )
        known = sum(
            r["known_coordinate_diagnostics"][name]["public_known_coordinates"]
            for r in result["deliveries"]
        )
        mismatches = sum(
            r["known_coordinate_diagnostics"][name]["known_integer_mismatches"]
            for r in result["deliveries"]
        )
        metrics[name + "_known_integer_mismatch_rate"] = (
            mismatches / known if known else None
        )
    for head, name in enumerate(("shape", "tone")):
        metrics[name + "_actual_accuracy"] = (
            math.fsum(r["text_correct"][head] for r in result["deliveries"]) / 4
        )
    require(
        result["negative_unbiased_calibration_estimates_retained"] is True
        and result["formal_training_or_hardware_NDU_control_claimed"] is False,
        "Actual evaluation claim boundary",
    )
    return result, metrics


def cohort(directory, archive, ancestor, arm, saved, qualification, csv_rows):
    value = json_load(directory / "COHORT.json")
    plan = json_load(directory / "PLAN.json")
    cases = [
        development_case(i, m, qualification)
        for i in range(1 if qualification else 16)
        for m in range(1, 16)
    ]
    require(
        plan["schema"] == COHORT_SCHEMA + ".plan"
        and plan["ancestor"] == ancestor
        and plan["arm"] == arm
        and plan["cases"] == cases
        and plan["checkpoint_receipt"] == saved["receipt"]
        and plan["qualification"] is qualification
        and plan["completed_updates"] == (1 if qualification else 256)
        and plan["model_optimizer_updates_during_evaluation"] is False,
        "Complete actual evaluation plan/checkpoint",
    )
    require(
        value["schema"] == COHORT_SCHEMA
        and value["status"] == "complete"
        and value["ancestor"] == ancestor
        and value["arm"] == arm
        and value["qualification"] is qualification
        and value["checkpoint_receipt"] == saved["receipt"]
        and value["plan_sha256"] == archive.pin(directory / "PLAN.json")
        and value["all_files_sha256"] == archive.pin(directory / "ALL_FILES.json")
        and value["model_execution_sha256"]
        == saved["receipt"]["model_execution_sha256"]
        and value["complete_cases"] == len(cases)
        and value["actual_latent_paths"] == len(cases) * 32
        and value["actual_bundles"] == len(cases) * 4
        and value["actual_media_files"] == len(cases) * 16
        and len(value["rows"]) == len(cases),
        "Complete actual evaluation receipt",
    )
    inventory = archive.inventory(directory, "COHORT.json")
    require(
        sum(
            pathlib.Path(n).suffix in {".png", ".apng", ".wav", ".txt"}
            for n in inventory
        )
        == len(cases) * 16,
        "Actual full media denominator",
    )
    for row, case in zip(value["rows"], cases, strict=True):
        name = f"SOURCE-{case['source_id']:02d}-MASK-{case['subset']:02d}"
        require(
            row["case"] == case
            and row["case_id"] == canonical(case)
            and row["directory"] == name
            and row["result_sha256"] == archive.pin(directory / name / "RESULT.json")
            and row["actual_latent_particle_paths"] == 32
            and row["actual_bundles"] == 4
            and row["actual_generation_media_files"] == 16,
            "Exact complete paired case/order/pin",
        )
        _, computed = evaluate_case(
            directory / name, archive, case, value["model_execution_sha256"]
        )
        require(
            set(row["metrics"]) == set(computed),
            "Complete cohort scalar metric columns",
        )
        for metric, expected in computed.items():
            if expected is None:
                require(
                    row["metrics"][metric] is None, "Undefined cohort metric retained"
                )
            else:
                close(row["metrics"][metric], expected, "Cohort scalar arithmetic")
        csv_rows.append(
            {
                "ancestor": ancestor,
                "arm": arm,
                "qualification": qualification,
                "source_id": case["source_id"],
                "subset": case["subset"],
                "case_id": canonical(case),
                **computed,
            }
        )
    COUNTS[
        "qualification_evaluation_cases" if qualification else "formal_evaluation_cases"
    ] += len(cases)
    COUNTS[
        "qualification_evaluation_latents"
        if qualification
        else "formal_evaluation_latents"
    ] += len(cases) * 32
    return {
        "cases": len(cases),
        "latents": len(cases) * 32,
        "bundles": len(cases) * 4,
        "media": len(cases) * 16,
        "cohort_sha256": archive.pin(directory / "COHORT.json"),
        "checkpoint_file_sha256": saved["receipt"]["file_sha256"],
    }


def ancestor_import(directory, ancestor_root, archive, ancestor, initial=None):
    receipt = json_load(directory / "IMPORT.json")
    entry = ENTRIES[ancestor]
    require(
        receipt["entry"] == entry
        and receipt["all_generator_fields_imported"] is True
        and receipt["head_initialization_seed"] == 0
        and receipt["trained_under_sampled_law"] is False,
        "Original ancestor import provenance",
    )
    path = ancestor_root / entry["path"]
    require(
        archive.pin(path) == entry["file_sha256"] == ANCESTORS[ancestor],
        "Actual retained original ancestor bytes",
    )
    original = torch.load(path, map_location="cpu", weights_only=True)
    require(
        tensor_digest(original["model"]) == entry["model_sha256"]
        and original["config"] == receipt["original_config"],
        "Actual original ancestor semantic tensor identity",
    )
    generator = {
        name: value
        for name, value in original["model"].items()
        if not name.startswith(HEADS)
    }
    converted = {
        name: value.to(dtype=torch.float64) for name, value in generator.items()
    }
    require(
        receipt["transferred_names"] == sorted(generator)
        and tensor_digest(generator) == receipt["original_generator_sha256"]
        and tensor_digest(converted) == receipt["converted_generator_sha256"],
        "Pure tensor original-to-float64 conversion",
    )
    if initial is not None:
        require(
            initial["generator_sha256"] == receipt["converted_generator_sha256"],
            "Actual checkpoint-zero complete original generator import",
        )
    COUNTS["ancestor_payloads_weights_only_verified"] += 1
    return receipt


def inspect_run(root, archive, index, csv_rows):
    ancestor, arm = all_runs()[index]
    require(
        ancestor.startswith("ordinary-")
        and arm in {"joint_bound_k4", "reconstruction_k4", "kernel_cv_k4"},
        "Recovered six endpoint selection",
    )
    plan = json_load(root / "PLAN.json")
    expected = [
        case
        for update_index in range(256)
        for case in training_cases(update_index, arm, False)
    ]
    require(
        all(plan[key] == value for key, value in binding(ancestor, arm).items())
        and plan["schema"] == RUN_SCHEMA
        and plan["mode"] == "formal_training"
        and plan["run_index"] == index
        and plan["expected_updates"] == 256
        and plan["qualification_sha256"] == QUALIFIED_SHA
        and plan["cases"] == expected
        and plan["checkpoint_updates"] == [0, 128, 256]
        and plan["environment"] == EXPECTED_ENV,
        "Original complete formal plan/qualification/runtime",
    )
    require(
        not any(p.name in {"FAILED.json", "FAILED_STATE.pt"} for p in root.rglob("*")),
        "Original scientific failure retained; cannot accept as success",
    )
    require(
        not (root / "DEV-initial").exists(),
        "The six recovered K4 runs do not own initial DEV",
    )
    require(
        {p.name for p in root.glob("UPDATE-*")}
        == {f"UPDATE-{i:03d}" for i in range(256)},
        "Every original update directory",
    )
    checkpoints = {
        i: checkpoint(root / f"CHECKPOINT-{i:03d}.pt", archive, ancestor, arm, i)
        for i in (0, 128, 256)
    }
    require(
        len({row["frozen_heads_sha256"] for row in checkpoints.values()}) == 1,
        "Actual actor/critic tensors unchanged at all three retained boundaries",
    )
    ancestor_import(root, root / "ancestors", archive, ancestor, checkpoints[0])
    history = initial_history()
    require(checkpoints[0]["history"] == history, "Actual initial history")
    execution = checkpoints[0]["receipt"]["model_execution_sha256"]
    optimizer = checkpoints[0]["optimizer_sha256"]
    update_rows = []
    clip_count = 0
    for number in range(256):
        directory = root / f"UPDATE-{number:03d}"
        history, row = update(
            directory, archive, arm, number, history, execution, optimizer, False
        )
        execution, optimizer = row["model_after_sha256"], row["optimizer_after_sha256"]
        clip_count += row["torch_clip_scale"] < 1
        update_rows.append(
            {
                "update": number,
                "result_path": f"UPDATE-{number:03d}/UPDATE.json",
                "result_sha256": archive.pin(directory / "UPDATE.json"),
                "mean_objective": row["mean_objective"],
                "latent_paths": 60,
            }
        )
        if number + 1 in checkpoints:
            saved = checkpoints[number + 1]
            require(
                saved["history"] == history
                and saved["receipt"]["model_execution_sha256"] == execution
                and saved["optimizer_sha256"] == optimizer,
                "Actual saved checkpoint closes full model/Adam/history prefix",
            )
    training = json_load(root / "TRAINING.json")
    require(
        training["schema"] == RUN_SCHEMA
        and training["status"] == "complete"
        and all(training[k] == v for k, v in binding(ancestor, arm).items())
        and training["run_index"] == index
        and training["qualification_sha256"] == QUALIFIED_SHA
        and training["completed_updates"] == 256
        and training["updates"] == update_rows
        and training["data_task_evaluations"] == 3840
        and training["actual_latent_particle_paths"] == 15360
        and training["history"] == history
        and training["final_execution_sha256"] == execution
        and training["environment"] == EXPECTED_ENV
        and training["checkpoints"]
        == [checkpoints[i]["receipt"] for i in (0, 128, 256)],
        "Complete original 256-update training receipt",
    )
    evaluated = cohort(
        root / "DEV-final", archive, ancestor, arm, checkpoints[256], False, csv_rows
    )
    run = json_load(root / "RUN.json")
    require(
        run["schema"] == RUN_SCHEMA + ".complete-run"
        and run["status"] == "complete"
        and all(run[k] == v for k, v in binding(ancestor, arm).items())
        and run["run_index"] == index
        and run["qualification_sha256"] == QUALIFIED_SHA
        and run["completed_updates"] == 256
        and run["training_receipt_sha256"] == archive.pin(root / "TRAINING.json")
        and run["cohort_receipts"]
        == {"DEV-final": archive.pin(root / "DEV-final/COHORT.json")}
        and len(run["cohorts"]) == 1
        and run["cohorts"][0]["snapshot"] == "final"
        and run["environment"] == EXPECTED_ENV,
        "Complete original TRAIN-to-final-DEV ownership",
    )
    return {
        "run_index": index,
        "ancestor": ancestor,
        "arm": arm,
        "completed_updates": 256,
        "training_cases": 3840,
        "training_latents": 15360,
        "clipped_updates": clip_count,
        "evaluation": evaluated,
        "run_sha256": archive.pin(root / "RUN.json"),
        "training_sha256": archive.pin(root / "TRAINING.json"),
        "initial_DEV_owned_by_this_run": False,
    }


def inspect_qualification(root, archive, source_root, csv_rows):
    qualified = json_load(root / "QUALIFIED.json")
    require(
        archive.pin(root / "QUALIFIED.json") == QUALIFIED_SHA
        and qualified["schema"] == RUN_SCHEMA + ".qualified"
        and qualified["success"] is True
        and qualified["source_manifest_sha256"] == SOURCE_SHA
        and qualified["protocol_sha256"] == PROTOCOL_SHA
        and qualified["original_ancestor_manifest_sha256"] == ANCESTOR_SHA
        and qualified["public_sources_sha256"] == PUBLIC_SHA
        and qualified["environment"] == EXPECTED_ENV
        and qualified["actual_media_files"] == 1048
        and qualified["all_files_sha256"] == archive.pin(root / "ALL_FILES.json"),
        "Original qualification complete pin/binding",
    )
    inventory = archive.inventory(root, "QUALIFIED.json")
    plan = json_load(root / "PLAN.json")
    require(
        plan["mode"] == "qualification"
        and plan["source_manifest_sha256"] == SOURCE_SHA
        and plan["protocol_sha256"] == PROTOCOL_SHA
        and plan["environment"] == EXPECTED_ENV
        and plan["expected_tests"] == 37
        and plan["expected_media_files"] == 1048
        and plan["formal_TRAIN_or_DEV_consumed"] is False,
        "Original qualification role",
    )
    expected_unit = {
        "errors": 0,
        "failures": 0,
        "loaded": 37,
        "ran": 37,
        "skipped": 0,
        "success": True,
    }
    require(
        json_load(root / "TEST_RESULT.json") == qualified["tests"] == expected_unit,
        "All 37 original component outcomes",
    )
    module_names = (
        "test_conditional_mechanism_v4",
        "test_joint_kernel_v4",
        "test_kernel_score_torch_v4",
        "test_kernel_control_variate_v4",
        "test_proper_fitting_plan_v4",
        "test_proper_fitting_worker_v4",
        "test_proper_fitting_evaluate_v4",
        "test_proper_fitting_study_v4",
    )
    declarations = []
    prefix = (
        source_root / "experiments/multimodal_output_portfolio/joint_hepta_20261029"
    )
    for name in module_names:
        module = ast.parse((prefix / (name + ".py")).read_bytes())
        for cls in (node for node in module.body if isinstance(node, ast.ClassDef)):
            for function in cls.body:
                if isinstance(function, ast.FunctionDef) and function.name.startswith(
                    "test_"
                ):
                    declarations.append((name, cls.name, function.name))
    require(
        len(declarations) == 37,
        "Independent original test population from pinned source AST",
    )
    log = (root / "TEST_STDERR.txt").read_text()
    passed_lines = [line for line in log.splitlines() if line.endswith(" ... ok")]
    require(
        len(passed_lines) == 37
        and "Ran 37 tests" in log
        and log.rstrip().endswith("OK"),
        "Complete actual original unittest log",
    )
    for module, cls, test in declarations:
        require(
            sum(test in line and module + "." + cls in line for line in passed_lines)
            == 1,
            "Original individual component identity",
        )
    media = [
        name
        for name in inventory
        if name.startswith(("tests/", "actual/"))
        and pathlib.Path(name).suffix in {".png", ".apng", ".wav", ".txt"}
    ]
    require(len(media) == 1048, "All original component/actual qualification media")
    require(
        len(qualified["actual_ancestors"]) == 4
        and {r["ancestor"] for r in qualified["actual_ancestors"]} == set(ANCESTORS),
        "Four original qualification ancestors",
    )
    records = []
    for summary in qualified["actual_ancestors"]:
        ancestor = summary["ancestor"]
        directory = root / "actual" / ancestor
        imported = ancestor_import(directory, root / "ancestors", archive, ancestor)
        history, actual = update(
            directory / "UPDATE-000",
            archive,
            "kernel_cv_k4",
            0,
            initial_history(),
            None,
            None,
            True,
        )
        saved = checkpoint(
            directory / "QUALIFICATION.pt", archive, ancestor, "kernel_cv_k4", 1
        )
        require(
            saved["history"] == history
            and saved["receipt"]["model_execution_sha256"]
            == actual["model_after_sha256"]
            and saved["optimizer_sha256"] == actual["optimizer_after_sha256"],
            "Actual qualification checkpoint commits complete prefix",
        )
        evaluated = cohort(
            directory / "evaluated",
            archive,
            ancestor,
            "kernel_cv_k4",
            saved,
            True,
            csv_rows,
        )
        require(
            summary["original_file_sha256"] == ANCESTORS[ancestor]
            and summary["converted_generator_sha256"]
            == imported["converted_generator_sha256"]
            and summary["completed_masks"] == 15
            and summary["training_latent_paths"] == 60
            and summary["evaluation_latent_paths"] == 480
            and summary["actual_media_files"] == 240
            and summary["model_after_sha256"] == actual["model_after_sha256"]
            and summary["qualified_checkpoint_file_sha256"]
            == saved["receipt"]["file_sha256"]
            and summary["complete_masks_evaluated"] == 15,
            "Original qualification summary matches complete raw subtree",
        )
        records.append(
            {
                "ancestor": ancestor,
                "update_masks": 15,
                "training_latents": 60,
                "evaluation": evaluated,
            }
        )
    return {
        "original_component_tests_read": 37,
        "original_component_failures": 0,
        "component_tests_rerun": 0,
        "actual_ancestors": records,
        "all_qualification_media_bytes_verified": 1048,
        "ancestor_media_decoded": 960,
        "component_fixture_media_hash_only": 88,
        "original_restore_claim_present_but_second_restored_instance_not_saved": True,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = pathlib.Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(1)
    torch.set_grad_enabled(False)
    started = time.monotonic()
    report = {
        "schema": "hepta.original-ordinary6-independent-scientific-review.v2",
        "status": "failed",
        "new_neural_requests": 0,
        "new_optimizer_updates": 0,
        "new_autograd_calls": 0,
        "original_neural_source_imported": False,
        "torch_use": "weights_only loading, tensor bytes and finite checks only",
        "stage_receipt_sha256": STAGE_SHA,
        "source_manifest_sha256": SOURCE_SHA,
        "archives": [],
        "failures": [],
        "audit_environment": {
            "python": platform.python_version(),
            "torch": str(torch.__version__),
            "numpy": np.__version__,
            "pillow": PIL.__version__,
            "platform": platform.platform(),
        },
        "original_execution_environment": EXPECTED_ENV,
        "scope": {
            "original_fourteen_unknown_endpoints_untouched": True,
            "six_final_only_cohorts_initial_DEV_belongs_to_unknown_K1_owners": True,
            "full_twenty_run_study_accepted": False,
            "saved_raw_checkpoint_tensor_optimizer_history_verified_without_constructing_model": True,
            "missing_neural_states_scores_and_raw_gradients_not_recomputed": True,
            "training_kernel_scalar_not_independently_recomputed_without_unsaved_class_laws": True,
            "training_reconstruction_scalar_aggregated_from_retained_scores_not_neural_forward": True,
            "actual_media_and_DEV_kernel_Brier_likelihood_arithmetic_independently_recomputed": True,
            "checkpoint_restore_second_live_instance_not_independently_recovered": True,
            "generator_superiority_global_NDU_or_natural_semantics_not_claimed": True,
        },
    }
    csv_rows = []
    try:
        require(
            sha(STAGE / "STAGE_RESULT.json") == STAGE_SHA, "Byte stage exact receipt"
        )
        staged = json_load(STAGE / "STAGE_RESULT.json")
        require(
            staged["status"] == "byte_stage_complete_science_audit_pending"
            and staged["regular_files"] == 69127
            and len(staged["archives"]) == 7,
            "Complete original seven-archive byte stage",
        )
        source_manifest = pathlib.Path(staged["source"]["source_manifest"])
        require(sha(source_manifest) == SOURCE_SHA, "Old exact 49-file source identity")
        source_root = source_manifest.parent
        declared = json_load(source_manifest)["files"]
        require(
            len(declared) == 49
            and {
                p.relative_to(source_root).as_posix()
                for p in source_root.rglob("*")
                if p.is_file()
            }
            == set(declared) | {"SOURCE_MANIFEST.json"},
            "Exact old source file population",
        )
        for name, pin in declared.items():
            require(
                not (source_root / name).is_symlink()
                and sha(source_root / name) == pin,
                "Pinned old source bytes",
            )
            if name.endswith(".py"):
                SOURCE_PINS[pathlib.Path(name).name] = pin
        inputs = source_root.parent / "inputs"
        require(
            sha(inputs / "PROTOCOL.json") == PROTOCOL_SHA
            and sha(inputs / "CHECKPOINTS.json") == ANCESTOR_SHA
            and sha(inputs / "PUBLIC_SOURCES.json") == PUBLIC_SHA,
            "Original input/protocol exact pins",
        )
        manifest = json_load(inputs / "CHECKPOINTS.json")
        ENTRIES.update({row["label"]: row for row in manifest["checkpoints"]})
        require(
            {name: row["file_sha256"] for name, row in ENTRIES.items()} == ANCESTORS,
            "All four original ancestor pins",
        )
        protocol = json_load(inputs / "PROTOCOL.json")
        require(
            [(r["ancestor"], r["arm"]) for r in protocol["runs"]] == all_runs()
            and protocol["evaluation"]["execution"].endswith(
                "final_checkpoint_plus_initial_only_in_joint_bound_k1_owner_run"
            ),
            "Original 20-run/initial-owner declaration",
        )
        require(
            [pathlib.Path(row["archive"]).name for row in staged["archives"]]
            == ["qualification.tar.gz"] + [f"run-{i:02d}.tar.gz" for i in INDICES],
            "Original complete recovered archive order",
        )
        for position, row in enumerate(staged["archives"]):
            prefix = (
                "qualification" if position == 0 else f"run-{INDICES[position - 1]:02d}"
            )
            result = {
                "archive": row["archive"],
                "archive_sha256": row["archive_sha256"],
                "inventory_sha256": row["inventory_sha256"],
                "regular_files": row["regular_files"],
                "byte_retention_status": "pending_recheck",
                "scientific_status": "failed",
            }
            try:
                archive = Archive(row)
                result["byte_retention_status"] = (
                    "whole_archive_previously_verified_and_all_extracted_bytes_rechecked"
                )
                root = archive.root / prefix / "result"
                actual = (
                    inspect_qualification(root, archive, source_root, csv_rows)
                    if position == 0
                    else inspect_run(root, archive, INDICES[position - 1], csv_rows)
                )
                result.update(
                    scientific_status="retained_raw_contract_and_available_arithmetic_verified",
                    result=actual,
                )
            except BaseException as error:
                failure = {
                    "archive": prefix,
                    "error": repr(error),
                    "traceback": traceback.format_exc(),
                }
                report["failures"].append(failure)
                result["failure"] = failure
            report["archives"].append(result)
            write(output / (prefix + ".json"), result)
            print(
                json.dumps(
                    {
                        "archive": prefix,
                        "scientific_status": result["scientific_status"],
                        "failure": result.get("failure"),
                    }
                ),
                flush=True,
            )
        require(
            not report["failures"],
            "At least one original archive failed independent scientific audit",
        )
        require(
            COUNTS["formal_updates"] == 1536
            and COUNTS["formal_training_cases"] == 23040
            and COUNTS["formal_training_latents"] == 92160
            and COUNTS["formal_evaluation_cases"] == 1440
            and COUNTS["formal_evaluation_latents"] == 46080
            and COUNTS["qualification_updates"] == 4
            and COUNTS["qualification_training_cases"] == 60
            and COUNTS["qualification_evaluation_cases"] == 60
            and COUNTS["media_files_decoded"] == 24000
            and COUNTS["checkpoint_payloads_weights_only_verified"] == 22
            and COUNTS["original_members_rechecked"] == 69127,
            "Full qualification/six-run raw population",
        )
        require(len(csv_rows) == 1500, "Complete retained per-case metrics population")
        keys = list(csv_rows[0])
        require(
            all(set(row) == set(keys) for row in csv_rows),
            "Uniform full metric columns",
        )
        with (output / "CASE_METRICS.csv").open("x", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=keys)
            writer.writeheader()
            writer.writerows(csv_rows)
        summaries = []
        for ancestor, arm in [all_runs()[i] for i in INDICES]:
            rows = [
                r
                for r in csv_rows
                if not r["qualification"]
                and r["ancestor"] == ancestor
                and r["arm"] == arm
            ]
            require(len(rows) == 240, "Complete endpoint descriptive summaries")
            summaries.append(
                {
                    "ancestor": ancestor,
                    "arm": arm,
                    "cases": 240,
                    "metric_means": {
                        key: (
                            math.fsum(row[key] for row in rows if row[key] is not None)
                            / sum(row[key] is not None for row in rows)
                            if any(row[key] is not None for row in rows)
                            else None
                        )
                        for key in keys[6:]
                    },
                }
            )
        report.update(
            status="complete_recovered_six_endpoint_raw_audit_passed",
            descriptive_endpoints=summaries,
        )
    except BaseException as error:
        report["terminal_error"] = {
            "error": repr(error),
            "traceback": traceback.format_exc(),
        }
    report["counts"] = dict(COUNTS)
    report["arithmetic"] = ERRORS
    report["wall_seconds"] = time.monotonic() - started
    report["peak_RSS_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    report["output_files_before_review"] = {
        p.name: {"bytes": p.stat().st_size, "sha256": sha(p)}
        for p in output.iterdir()
        if p.is_file()
    }
    write(output / "REVIEW.json", report)
    print(
        json.dumps(
            {
                "status": report["status"],
                "review_sha256": sha(output / "REVIEW.json"),
                "counts": report["counts"],
                "terminal_error": report.get("terminal_error"),
                "wall_seconds": report["wall_seconds"],
            }
        ),
        flush=True,
    )
    return (
        0
        if report["status"] == "complete_recovered_six_endpoint_raw_audit_passed"
        else 1
    )


if __name__ == "__main__":
    sys.exit(main())
