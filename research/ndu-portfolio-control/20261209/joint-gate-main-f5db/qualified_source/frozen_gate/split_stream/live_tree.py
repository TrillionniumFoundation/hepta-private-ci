"""Explicit live-graph fork of the sealed complete-state value-tree adapter."""

from collections import Counter
import hashlib
import json
from pathlib import Path
import time

import torch

from experiments.multimodal_output_portfolio.joint_hepta_20261029.budget_v3 import ServiceBudget
from experiments.multimodal_output_portfolio.joint_hepta_20261029.kernel_control_variate_v4 import registered_emission_particle
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
from experiments.multimodal_output_portfolio.joint_hepta_20261029.observable_codec_v3 import write_observation
from experiments.multimodal_output_portfolio.joint_hepta_20261029.recursive_hepta_worker_v1 import save_tensors
from proper_joint_data_v1.contract import array_key, array_sha
from plan import seed


def require(condition, message):
    if not condition:
        raise ValueError(message)


def write(path, value):
    with Path(path).open("x") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def live_copy(value):
    if torch.is_tensor(value):
        return value.clone()
    if isinstance(value, dict):
        return {key: live_copy(item) for key, item in value.items()}
    if isinstance(value, list):
        return [live_copy(item) for item in value]
    if isinstance(value, tuple):
        return tuple(live_copy(item) for item in value)
    require(value is None or type(value) in (str, int, float, bool), "Unknown complete-state field")
    return value


class LiveTree:
    def __init__(self, model, protocol, operations):
        self.model, self.protocol, self.operations = model, protocol, operations
        self.counts = Counter()
        self.leaves = []
        self.edge_scores = []
        self.last = None

    def clone(self, state):
        before = tensor_digest(state.tensors())
        result = self.model.state_from_tensors(live_copy(state.tensors()))
        require(tensor_digest(result.tensors()) == before, "Complete-state clone changed values or metadata")
        require(tensor_digest(state.tensors()) == before, "State clone mutated the retained prefix")
        self.counts["complete_state_clones"] += 1
        return result

    def measured(self, name, function, directory, address, before=None, after=None):
        self.last = {"operation": name, "address": address, "directory": str(directory),
                     "service_before": before, "service_after": after}
        write(directory / (name + "-STARTED.json"), self.last)
        self.operations.record(name, "attempt", tuple(address))
        start, cpu = time.perf_counter(), time.process_time()
        value = function()
        self.operations.record(name, "returned", tuple(address))
        self.counts[name] += 1
        write(directory / (name + "-RETURNED.json"), {**self.last, "wall_seconds": time.perf_counter() - start,
                                                      "cpu_seconds": time.process_time() - cpu})
        return value

    def build(self, public, mask, output, bindings):
        require(not self.leaves and not self.edge_scores, "The previous complete tree must be released explicitly")
        root = Path(output)
        root.mkdir()
        public_before = tensor_digest(public)
        initial = ServiceBudget(self.protocol["initial_service_credits"])
        charged = initial.charge("encode")
        state = self.measured("encode", lambda: self.model.encode(public), root, [mask],
                              initial.receipt(), charged.receipt())
        require(state.steps == state.core_transition_count == 0, "Tree did not start at the encoder state")
        save_tensors(root / "ENCODED_STATE.pt", state.tensors())
        state = self.clone(state)
        leaves = []

        def visit(current, account, address, directory, parent_hash=None):
            depth = len(address)
            identity = tensor_digest(current.tensors())
            node = {"bindings": bindings, "depth": depth, "state_sha256": identity,
                    "status": "complete_prefix", "children": []}
            if depth:
                node.update(parent_state_sha256=parent_hash,
                            innovation_address=self.protocol["schema"] + f"/mask-{mask}/" + "/".join(map(str, address)))
            for index in range(self.protocol["branching"][depth]):
                following_address = (*address, index)
                child_dir = directory / f"child-{index:02d}"
                child_dir.mkdir()
                prior = self.clone(current)
                before = tensor_digest(prior.tensors())
                save_tensors(child_dir / "BEFORE_STATE.pt", prior.tensors())
                core_seed = seed(self.protocol["schema"], mask, "core", following_address)
                generator = torch.Generator(device="cpu").manual_seed(core_seed)
                rng_before = generator.get_state().clone()
                paid = account.charge("shared")
                advanced, auxiliary = self.measured("shared",
                    lambda: self.model.advance(prior, "shared", public, core_generator=generator),
                    child_dir, [mask, *following_address], account.receipt(), paid.receipt())
                require(tensor_digest(prior.tensors()) == before == identity
                        and tensor_digest(current.tensors()) == identity, "A branch mutated its complete parent")
                require(advanced.core_transition_count == depth + 1
                        and auxiliary["sampled_receipt"]["sampled_core_executed"]
                        and len(auxiliary["trace"]) == self.model.config["depth"], "Incomplete sampled edge")
                save_tensors(child_dir / "CORE.pt", {"before_state": prior.tensors(), "after_state": advanced.tensors(),
                    "auxiliary": auxiliary, "rng_before": rng_before, "rng_after": generator.get_state()})
                write(child_dir / "EDGE.json", {"seed": core_seed, "address": list(following_address),
                    "before_state_sha256": before, "after_state_sha256": tensor_digest(advanced.tensors()),
                    "sampled_receipt": auxiliary["sampled_receipt"], "raw_packet_sha256": sha(child_dir / "CORE.pt")})
                score = auxiliary["kernel_log_mass"].sum()
                require(score.ndim == 0 and bool(torch.isfinite(score)),
                        "The complete live Hepta event score is missing")
                self.edge_scores.append({"address": following_address, "family": "core_H",
                                         "log_factor": score, "edge_id": "core/" + "/".join(map(str, following_address))})
                advanced = self.clone(advanced)
                if depth + 1 < len(self.protocol["branching"]):
                    child = visit(advanced, paid, following_address, child_dir, identity)
                else:
                    child, observed, receipt, factors = self.deliver(advanced, paid, public, mask, following_address,
                                                           child_dir, bindings, identity)
                    leaves.append({"node": child, "observation": observed, "receipt": receipt,
                                   "address": following_address, "directory": child_dir, **factors})
                node["children"].append(child)
                del advanced, auxiliary
            require(tensor_digest(current.tensors()) == identity, "Sibling branching changed the prefix")
            write(directory / "PREFIX.json", {"depth": depth, "state_sha256": identity,
                  "service_account": account.receipt(), "children": len(node["children"]),
                  "all_parent_clones_verified": True})
            return node

        tree = visit(state, charged, (), root)
        require(tensor_digest(public) == public_before and len(leaves) == 128, "Incomplete tree or changed public input")
        self.leaves.extend(leaves)
        return tree, leaves

    def deliver(self, state, account, public, mask, address, directory, bindings, parent_hash):
        paid = account.charge("stop")
        before = tensor_digest(state.tensors())
        stopped, auxiliary = self.measured("stop", lambda: self.model.advance(state, "stop", public),
            directory, [mask, *address], account.receipt(), paid.receipt())
        require(tensor_digest(state.tensors()) == before and stopped.stopped
                and stopped.core_transition_count == 3 and not auxiliary["trace"]
                and not auxiliary["sampled_receipt"]["sampled_core_executed"], "STOP altered the core path")
        save_tensors(directory / "STOPPED_STATE.pt", {"state": stopped.tensors(), "auxiliary": auxiliary})
        emission_seed = self.protocol["issued_emission_seeds"][".".join(map(str, address))]
        generator = torch.Generator(device="cpu").manual_seed(emission_seed)
        rng_before = generator.get_state().clone()
        raw = self.measured("decoder", lambda: self.model.outputs(stopped), directory, [mask, *address])
        save_tensors(directory / "RAW_DECODER.pt", raw)
        emitted = self.measured("emission", lambda: registered_emission_particle(raw, generator), directory, [mask, *address])
        save_tensors(directory / "RAW_EMISSION.pt", {"raw_latents": emitted["raw_latents"],
            "sampled": emitted["sampled"], "text_probabilities": emitted["text_probabilities"],
            "rng_before": rng_before, "rng_after": generator.get_state(), "seed": emission_seed})
        delivered = paid.charge("delivery")
        recovered, media = self.measured("delivery", lambda: write_observation(emitted["observation"], directory / "media"),
            directory, [mask, *address], paid.receipt(), delivered.receipt())
        require(array_key(recovered) == array_key(emitted["observation"])
                and delivered.spent == 185 and delivered.remaining == 5 and delivered.phase == "delivered",
                "Complete native media or branch service accounting changed")
        terminal = tensor_digest({"stopped_state": stopped.tensors(), "raw_latents": emitted["raw_latents"],
                                  "observation_sha256": array_sha(recovered)})
        node = {"bindings": bindings, "depth": 3, "state_sha256": terminal, "parent_state_sha256": parent_hash,
                "innovation_address": self.protocol["schema"] + f"/mask-{mask}/" + "/".join(map(str, address)), "status": "delivered",
                "complete_media_sha256": media}
        receipt = {"status": "delivered", "address": list(address), "observation_sha256": array_sha(recovered),
                   "media_sha256": media, "emission_seed": emission_seed, "service_account": delivered.receipt(),
                   "prefixes_reused_for_research_branching": True, "all_three_core_edges_recorded": True}
        write(directory / "DELIVERY.json", receipt)
        factors = {"means": {name: raw[name] for name in ("image", "audio", "video")},
                   "latents": emitted["raw_latents"], "head_logits": tuple(raw["text"]),
                   "head_probabilities": emitted["text_probabilities"],
                   "media_score": emitted["media_gaussian_log_probability"],
                   "text_score": emitted["full_raw_log_probability"] - emitted["media_gaussian_log_probability"]}
        require(factors["media_score"].requires_grad and factors["text_score"].requires_grad,
                "Missing live terminal conditional score")
        return node, recovered, receipt, factors
