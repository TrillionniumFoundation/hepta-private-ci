"""Compare only explicitly named numerical fields; preserve each full identity."""
import io
from pathlib import Path
import re

import torch

from four_modal_joint_v1 import four_contract as contract
from four_modal_joint_v1.qualification_common import same_tree
from four_modal_ndu_joint_v1.controller_state import need
from state_codec import clone_tree, tree_digest

from .inputs import read

FIELDS = {
    "text": ("schema","kind","phase","action_index","states","logits","pending","history","rng_state"),
    "image": ("schema","kind","phase","action_index","states","logits","pending","history","rng_state"),
    "speech": ("schema","kind","phase","action_index","states","logits","pending","history","rng_state"),
    "video": ("schema","kind","phase","action_index","state","pending","history")}


def load_private(path, expected):
    raw,identity = read(path,4194304)
    need(identity == expected,"actual private original tensor identity")
    return clone_tree(torch.load(io.BytesIO(raw),weights_only=True,map_location="cpu"))


class PrefixComparisons:
    def __init__(self, original, registry):
        self.original,self.registry = original,registry
        self.cache,self.records = {},[]
        p = original["controller"]["progress"]
        for kind,progress in zip(contract.KINDS,p):
            payload = original["payloads"][kind]
            self._register("ndu",kind,progress,payload)

    def _register(self, policy, kind, progress, payload):
        need(set(payload) == {*FIELDS[kind],"adapter_digest"}, "explicit old model payload schema")
        projection = {key:clone_tree(payload[key]) for key in FIELDS[kind]}
        key = (kind,progress,payload["phase"],payload["action_index"])
        comparable = key in self.cache
        previous_policy = self.cache[key][0] if comparable else None
        state_passed = not comparable or same_tree(self.cache[key][1],projection)
        base = self.original["payloads"][kind]
        count = min(len(base["history"]),len(payload["history"]))
        output_passed = same_tree(base["history"][:count],payload["history"][:count])
        rng_compared = kind == "text" and len(base["history"]) == len(payload["history"])
        rng_passed = not rng_compared or torch.equal(base["rng_state"],payload["rng_state"])
        row = dict(policy=policy,reference_seed=policy == "ndu",kind=kind,service_progress=progress,phase=payload["phase"],
            action_index=payload["action_index"],full_adapter_digest_preserved=payload["adapter_digest"],
            numerical_projection_sha256=tree_digest(projection),previous_policy=previous_policy,
            actual_equal_state_prefix_available=comparable,equal_state_prefix_passed=state_passed,
            original_A_output_prefix_count=count,original_A_output_prefix_passed=output_passed,
            original_A_rng_at_equal_readout_count_compared=rng_compared,rng_passed=rng_passed,
            passed=state_passed and output_passed and rng_passed)
        self.records.append(row)
        if not comparable:
            self.cache[key] = policy,projection
        return row

    def consume(self, root, result):
        root = Path(root)
        adapters = self.registry.adapters(contract.digest(result["objective"]))
        new = []
        for row in result["prefixes"]:
            need(re.fullmatch(r"prefixes/(text|image|speech|video)-[0-9]{2}\.pt",row["path"]) is not None,
                 "bounded exact child prefix artifact path")
            payload = load_private(root/row["path"],{k:row[k] for k in ("bytes","sha256")})
            kind = row["kind"]; adapters[kind][0].validate(payload)
            need(payload["phase"] == row["phase"] and payload["action_index"] == row["action_index"],
                 "private prefix metadata identity")
            new.append(self._register(result["policy"],kind,row["progress"],payload))
        actual = load_private(root/"FINAL_STATES.pt",result["private_final_states"])
        for kind,p in zip(contract.KINDS,actual["controller"]["progress"]):
            payload = actual["payloads"][kind]; adapters[kind][0].validate(payload)
            new.append(self._register(result["policy"],kind,p,payload))
        return dict(rows=new,passed=all(x["passed"] for x in new),
            full_payload_bitwise_identity_claim=False,
            A_intermediate_hidden_states_not_reconstructed=True,
            unmatched_state_prefixes_reported_as_unavailable=True)
