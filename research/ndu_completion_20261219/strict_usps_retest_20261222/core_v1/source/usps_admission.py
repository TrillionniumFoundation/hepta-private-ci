"""Admit the fixed three strict training selections before any USPS example is decoded."""
import hashlib
from pathlib import Path
import numpy as np
import torch
from bias_edit import BiasEdit, KEY
from forward_ledger import need
from pinned_inputs import arrays, identity_file, load_model, model_identity, read_json, raw
from usps_upstream import SEEDS, contract_pins, load_reports, validate_reports, strict_slot


def pins(bindings):
    return contract_pins(bindings)


def snapshot(bindings):
    observed = {}
    for role, pin in pins(bindings).items():
        path = Path(pin["path"])
        actual = identity_file(path)
        need(path.stat().st_nlink == 1 and actual == {k: pin[k] for k in ("bytes", "sha256")},
             "unchanged_single_link_input:" + role)
        observed[role] = dict(path=pin["path"], **actual)
    need(len(observed) == 33, "thirty_three_input_roles")
    return observed


def parent_reports(bindings):
    return validate_reports(bindings, load_reports(bindings))


class PinnedRoles:
    def __init__(self, model, original, values, saved_roles, proposal):
        candidate = saved_roles["candidate_identity"]
        need(saved_roles["original_identity"] == saved_roles["current_identity"] == original
             and set(candidate) == set(original) and saved_roles["optimizer_steps"] == 0
             and saved_roles["analytic_proposals"] == 1
             and {k: v for k, v in candidate.items() if k != KEY} == {k: v for k, v in original.items() if k != KEY},
             "complete_parent_model_roles")
        slot = strict_slot(proposal)
        need(values.shape == (64,) and values.dtype == np.float64 and np.isfinite(values).all()
             and [float(v).hex() for v in values] == slot["proposed_bias_hex"], "actual_saved_bias")
        identity = dict(shape=[64], dtype="torch.float64", sha256=hashlib.sha256(raw(values)).hexdigest())
        old_bias = dict(model.named_parameters())["theta.image_refiner__2__bias"].detach()
        need(identity == candidate[KEY] and identity["sha256"] == slot["candidate_bias_sha256"]
             and [float(v).hex() for v in old_bias] == slot["original_bias_hex"],
             "candidate_byte_identity_before_usps_decode")
        self.impl = BiasEdit(model, original, tuple(float(v) for v in values))
        self.expected = {"baseline": original, "candidate": candidate}

    def __call__(self, role):
        result = self.impl(role)
        need(result == self.expected[role], "exact_frozen_parent_role")
        return result

    def report(self):
        result = self.impl.report()
        result.update(analytic_proposals=0, source_proposals=1, fit_calls=0,
                      expected_parent_roles=self.expected, candidate_from_frozen_parent=True)
        return result


def admit(bindings, records, checkpoint, state):
    parent = parent_reports(bindings)
    admitted = {}
    for seed in SEEDS:
        checkpoint()
        tag = str(seed)
        model, original, metadata = load_model(bindings["models"][tag], seed, records)
        state["models"][seed], state["originals"][seed] = model, original
        state["linear_bindings"][seed] = ("linear" in vars(model), vars(model).get("linear"))
        candidate = bindings["candidates"][tag]
        proposal, roles = read_json(candidate["proposal"], 1 << 24), read_json(candidate["roles"], 1 << 24)
        need(proposal["seed"] == seed, "actual_candidate_seed")
        values = arrays(candidate["bias"], records, tag + ":fixed_candidate_bias",
                        ("image_refiner_2_bias",), ("image_refiner_2_bias",))["image_refiner_2_bias"]
        edit = PinnedRoles(model, original, values, roles, proposal)
        state["edits"][seed] = edit
        need(model_identity(model) == original, "admission_made_no_parameter_edit")
        admitted[tag] = dict(original=original, candidate=edit.expected["candidate"],
                             STEP600_schema=metadata["schema"], bias=bindings["candidates"][tag]["bias"])
    need(len(admitted) == 3 and len(records) == 12 and all(r["opened"] and r["returned"] for r in records)
         and len({r["path"] for r in records}) == 12, "all_candidates_before_first_example")
    return dict(parent=parent, admitted=admitted, first_example_decode_not_started=True)
