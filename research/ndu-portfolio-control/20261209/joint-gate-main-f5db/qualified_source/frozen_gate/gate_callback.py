"""Native complete RR blocks for one frozen original/candidate model pair."""

from dataclasses import asdict
from fractions import Fraction as F
import os
import time

import numpy as np
import torch

from gate_io import read, require, sha, write
from gate_streams import validate_case
from joint_gate import Block, PROFILE, RootRecord, digest, root_id
from proper_kernel import Interval
from split_stream.rr_tree import RRTree
from values import attach_values, root_interval
from proper_joint_data_v1.contract import array_sha


class Prefix:
    def __init__(self, log, *prefix):
        self.log, self.prefix = log, prefix

    def record(self, operation, event, address=()):
        self.log.record(operation, event, (*self.prefix, *address))


class NativeCallback:
    def __init__(self, experiment, models, proposal, protocol, original, operations):
        self.experiment, self.models, self.proposal = experiment, models, proposal
        self.protocol, self.original, self.operations = protocol, original, operations
        self.context = {"phase": "not_started", "adapter": None}
        self.completed = []
        self.actual_counts = {key: 0 for key in ("input_blocks", "roots", "encode", "shared", "delivery", "media_files")}

    def __call__(self, case, directory):
        expected = validate_case(case, require_fresh=True)
        disk = os.statvfs(directory)
        require(disk.f_bavail * disk.f_frsize >= self.protocol["minimum_block_free_bytes"],
                "The issued original block lacks its registered evidence-retention reserve")
        require(read(directory / "ISSUED.json") == case, "The complete durable issue differs before model execution")
        require(torch.is_grad_enabled(), "The qualified numerical forward requires gradient mode enabled")
        execution = {}
        frozen = {}
        for arm, model in self.models.items():
            require(all(param.grad is None for param in model.parameters()), "An accumulated gradient entered the gate")
            expected_model = getattr(self.proposal.bindings, arm + "_model_sha256")
            require(self.experiment.digest(model.state_dict()) == expected_model, "Frozen actual model changed")
            execution[arm] = self.experiment.validate(model)
            frozen[arm] = self.experiment.frozen_identity(model)
        start, cpu = time.perf_counter(), time.process_time()
        rng_before = self.experiment.random_identity()
        before_operations = dict(self.operations.counts)
        self.context.update(phase="public_input", block_index=case["block_index"])
        arrays, provenance = self.experiment.table.public(case["mask"], case["public_seed"])
        require(set(arrays) == {"image", "image_mask", "audio", "audio_mask", "video", "video_mask", "tokens"},
                "A private target or undeclared field entered the public input")
        public_sha = array_sha(arrays)
        write(directory / "INPUT.json", provenance)
        with (directory / "PUBLIC.npz").open("xb") as stream:
            np.savez_compressed(stream, **arrays)
        public = {name: torch.from_numpy(value.copy()).unsqueeze(0) for name, value in arrays.items()}
        public_tensor_sha = self.experiment.digest(public)
        items = {arm: [] for arm in self.models}
        for arm, model in self.models.items():
            arm_dir = directory / arm
            arm_dir.mkdir()
            encoded = None
            for stream in case["root_streams"]:
                index = stream["index"]
                settings = {**self.original, "schema": self.protocol["schema"] + "/" + root_id(case, arm, index),
                            "issued_core_seeds": stream["core_seeds"], "issued_emission_seeds": stream["emission_seeds"]}
                adapter = RRTree(model, settings, Prefix(self.operations, case["block_index"], arm, index))
                self.context.update(phase="complete_RR_root", arm=arm, root_index=index, adapter=adapter)
                if encoded is None:
                    encoded = adapter.encode_case(public, case["mask"], arm_dir)
                root = arm_dir / f"root-{index:02d}"
                bindings = {**asdict(self.proposal.bindings), "root_id": root_id(case, arm, index),
                            "public_sha256": public_sha, "issued_case_sha256": digest(case)}
                tree, leaves = adapter.build_rr(public, case["mask"], root, bindings, PROFILE, stream["shape"], encoded)
                require(len(leaves) == stream["counts"]["leaf_callbacks"]
                        and len(adapter.edge_scores) == stream["counts"]["core_callbacks"], "Incomplete actual RR root")
                # No autograd is requested. Retain native evidence and release each
                # complete root's live score graph before starting the next root.
                native = [{key: leaf[key] for key in ("node", "observation", "receipt", "address", "directory")}
                          for leaf in leaves]
                selected = [leaf for leaf in native if leaf["address"] == (0, 0, 0)]
                require(len(selected) == 1, "Exactly one predesignated original-law path is required")
                items[arm].append({"tree": tree, "leaves": native, "selected": selected[0], "directory": root,
                                   "stream": stream, "bindings": bindings})
                leaves.clear()
                adapter.leaves.clear()
                adapter.edge_scores.clear()
                self.context["adapter"] = None
                del adapter, leaves
            del encoded
        self.context["phase"] = "full_Q_only_after_all_eight_actual_roots"
        selected = [item["selected"] for item in items["candidate"]]
        delivered = [{"particle": index, "status": leaf["receipt"]["status"],
                      "path_sha256": sha(leaf["directory"] / "DELIVERY.json"),
                      "observation_sha256": leaf["receipt"]["observation_sha256"]}
                     for index, leaf in enumerate(selected)]
        self.operations.record("target_readback", "attempt", (case["block_index"],))
        targets, weights, sampled, target_receipt = self.experiment.table.full_targets(
            arrays, case["mask"], case["target_seeds"], delivered)
        self.operations.record("target_readback", "returned", (case["block_index"],))
        require(len(sampled) == 2 and sum(weights, F()) == 1, "Incomplete registered full conditional target law")
        write(directory / "TARGETS.json", target_receipt)
        write(directory / "TARGET_TIMING.json", {"all_complete_roots_before_target_access": 8,
              "all_complete_outputs_before_target_access": expected["two_model_actual_outputs"],
              "candidate_original_law_designated_paths": delivered, "targets_passed_to_model": False,
              "sampled_target_references_used_in_any_statistic": False})
        records = {arm: [] for arm in self.models}
        for arm, arm_items in items.items():
            for item in arm_items:
                index, root = item["stream"]["index"], item["directory"]
                values = attach_values(item["leaves"], targets, weights, 64)
                interval = root_interval(item["tree"], item["stream"]["shape"], PROFILE, 64)
                write(root / "TREE.json", item["tree"])
                receipt = {"bindings": item["bindings"], "shape_sha256": item["stream"]["shape_sha256"],
                           "counts": item["stream"]["counts"], "complete_native_valuation": values,
                           "inverse_interval": list(map(str, interval)), "tree_sha256": sha(root / "TREE.json"),
                           "complete_deliveries": [{"address": list(leaf["address"]),
                               "receipt_sha256": sha(leaf["directory"] / "DELIVERY.json"),
                               "value_sha256": sha(leaf["directory"] / "VALUE.json"),
                               "observation_sha256": leaf["receipt"]["observation_sha256"]} for leaf in item["leaves"]],
                           "designated_first_address": [0, 0, 0], "actual_autograd_calls": 0, "actual_optimizer_updates": 0}
                write(root / "ROOT.json", receipt)
                bindings = self.proposal.bindings
                records[arm].append(RootRecord(root_id(case, arm, index), getattr(bindings, arm + "_model_sha256"),
                    public_sha, bindings.target_law_sha256, bindings.ndu_objective_sha256,
                    bindings.generation_contract_sha256, bindings.rr_profile_sha256, item["stream"]["shape"],
                    Interval(*interval), item["selected"]["observation"], (0, 0, 0),
                    sha(item["selected"]["directory"] / "DELIVERY.json"), sha(root / "ROOT.json")))
        expected_operations = {"encode": 2, "shared": expected["two_model_actual_core_calls"],
            **{name: expected["two_model_actual_outputs"] for name in ("stop", "decoder", "emission", "delivery")},
            "target_readback": 1, "autograd": 0, "optimizer_step": 0}
        for operation, count in expected_operations.items():
            actual = [self.operations.counts.get(operation + "_" + kind, 0) - before_operations.get(operation + "_" + kind, 0)
                      for kind in ("attempt", "returned")]
            require(actual == [count, count], "Incomplete original block operation: " + operation)
        require(read(directory / "ISSUED.json") == case and array_sha(arrays) == public_sha
                and self.experiment.digest(public) == public_tensor_sha
                and self.experiment.random_identity() == rng_before,
                "The actual issue, complete public tensors or unowned RNG changed")
        for arm, model in self.models.items():
            require(self.experiment.digest(model.state_dict()) == getattr(self.proposal.bindings, arm + "_model_sha256")
                    and self.experiment.validate(model) == execution[arm]
                    and self.experiment.frozen_identity(model) == frozen[arm]
                    and all(param.grad is None for param in model.parameters()), "Qualification mutated a frozen model")
        result = {"issued_case_sha256": digest(case), "public_sha256": public_sha, "counts": expected_operations,
                  "root_receipts": {arm: [record.complete_root_receipt_sha256 for record in rows] for arm, rows in records.items()},
                  "target_receipt_sha256": sha(directory / "TARGETS.json"), "actual_complete_roots": 8,
                  "unchanged_execution": execution, "unchanged_frozen_identity": frozen,
                  "wall_seconds": time.perf_counter() - start, "cpu_seconds": time.process_time() - cpu,
                  "native_sampled_text_and_full_Q": True, "surrogate_or_RB_student_score_used": False}
        write(directory / "ACTUAL_BLOCK.json", result)
        self.completed.append({"block_index": case["block_index"], "receipt_sha256": sha(directory / "ACTUAL_BLOCK.json")})
        self.actual_counts["input_blocks"] += 1
        self.actual_counts["roots"] += 8
        self.actual_counts["encode"] += 2
        self.actual_counts["shared"] += expected["two_model_actual_core_calls"]
        self.actual_counts["delivery"] += expected["two_model_actual_outputs"]
        self.actual_counts["media_files"] += 4 * expected["two_model_actual_outputs"]
        self.context["phase"] = "complete_native_block_awaiting_capital"
        return Block(self.proposal.bindings, digest(case), public_sha, tuple(records["incumbent"]),
                     tuple(records["candidate"]), tuple(targets), tuple(weights))
