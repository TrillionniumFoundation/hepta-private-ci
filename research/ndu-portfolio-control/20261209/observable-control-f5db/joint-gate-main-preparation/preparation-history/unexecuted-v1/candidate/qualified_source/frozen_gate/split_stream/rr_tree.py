"""Variable exogenous geometry with the original complete live Hepta state."""

from pathlib import Path

import torch

from admission import require, sha, write
from split_stream.live_tree import LiveTree
from plan import identity, seed
from rr.positive_rr import validate_shape
from experiments.multimodal_output_portfolio.joint_hepta_20261029.budget_v3 import ServiceBudget
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
from experiments.multimodal_output_portfolio.joint_hepta_20261029.recursive_hepta_worker_v1 import save_tensors


class RRTree(LiveTree):
    def encode_case(self, public, mask, directory):
        initial = ServiceBudget(self.protocol["initial_service_credits"])
        account = initial.charge("encode")
        state = self.measured("encode", lambda: self.model.encode(public), directory, [mask],
                              initial.receipt(), account.receipt())
        require(state.steps == state.core_transition_count == 0, "Not the original encoder state")
        return state, account

    def build_rr(self, public, mask, output, bindings, p, shape, encoded):
        require(not self.leaves and not self.edge_scores, "A prior live RR root remains attached")
        counts = validate_shape(shape, p)
        root = Path(output)
        root.mkdir()
        public_before = tensor_digest(public)
        state, account = encoded
        save_tensors(root / "ENCODED_STATE.pt", state.tensors())
        write(root / "AUXILIARY_SHAPE.json", shape)
        leaves = []

        def visit(current, budget, geometry, directory, parent_hash=None):
            address, depth = tuple(geometry["address"]), geometry["depth"]
            current_pin = tensor_digest(current.tensors())
            node = {"bindings": bindings, "depth": depth, "address": list(address),
                    "state_sha256": current_pin, "status": "complete_prefix", "children": []}
            if depth:
                node["parent_state_sha256"] = parent_hash
            for child_geometry in geometry["children"]:
                following = tuple(child_geometry["address"])
                child_dir = directory / f"child-{following[-1]:02d}"
                child_dir.mkdir()
                prior = self.clone(current)
                before = tensor_digest(prior.tensors())
                save_tensors(child_dir / "BEFORE_STATE.pt", prior.tensors())
                value = self.protocol["issued_core_seeds"][".".join(map(str, following))]
                generator = torch.Generator(device="cpu").manual_seed(value)
                rng_before = generator.get_state().clone()
                paid = budget.charge("shared")
                advanced, auxiliary = self.measured("shared",
                    lambda: self.model.advance(prior, "shared", public, core_generator=generator),
                    child_dir, [mask, *following], budget.receipt(), paid.receipt())
                require(tensor_digest(prior.tensors()) == before == current_pin
                        and tensor_digest(current.tensors()) == current_pin, "A branch mutated its actual parent")
                require(advanced.core_transition_count == depth + 1
                        and auxiliary["sampled_receipt"]["sampled_core_executed"]
                        and len(auxiliary["trace"]) == self.model.config["depth"], "Incomplete sampled core edge")
                save_tensors(child_dir / "CORE.pt", {"before_state": prior.tensors(), "after_state": advanced.tensors(),
                    "auxiliary": auxiliary, "rng_before": rng_before, "rng_after": generator.get_state()})
                write(child_dir / "EDGE.json", {"seed": value, "address": list(following),
                    "before_state_sha256": before, "after_state_sha256": tensor_digest(advanced.tensors()),
                    "sampled_receipt": auxiliary["sampled_receipt"], "raw_packet_sha256": sha(child_dir / "CORE.pt")})
                score = auxiliary["kernel_log_mass"].sum()
                require(score.ndim == 0 and bool(torch.isfinite(score)), "Missing live Hepta event-H score")
                self.edge_scores.append({"subtree": following, "family": "core_H", "log_factor": score,
                                         "edge_id": "core_H:" + ".".join(map(str, following))})
                advanced = self.clone(advanced)
                if depth + 1 < p.horizon:
                    child = visit(advanced, paid, child_geometry, child_dir, current_pin)
                else:
                    child, observed, receipt, factors = self.deliver(advanced, paid, public, mask, following,
                                                                    child_dir, bindings, current_pin)
                    child["address"] = list(following)
                    leaves.append({"node": child, "observation": observed, "receipt": receipt,
                                   "address": following, "directory": child_dir, **factors})
                node["children"].append(child)
            require(tensor_digest(current.tensors()) == current_pin, "Siblings changed the retained parent")
            write(directory / "PREFIX.json", {"depth": depth, "state_sha256": current_pin,
                  "service_account": budget.receipt(), "children": len(node["children"]),
                  "shape_sha256": identity(geometry), "all_complete_parent_clones_verified": True,
                  "all_state_clone_ancestor_derivatives_preserved": True})
            return node

        tree = visit(self.clone(state), account, shape, root)
        require(tensor_digest(public) == public_before and len(leaves) == counts["leaf_callbacks"]
                and len(self.edge_scores) == counts["core_callbacks"], "Incomplete registered RR geometry")
        self.leaves.extend(leaves)
        return tree, leaves
