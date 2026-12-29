"""Two fixed supervised head proposals; one bounded solve apiece, never a search."""
from collections.abc import Mapping
import numpy as np
import natural400_adaptive_actor_core as core
import natural400_heads as heads
from natural400_common import owned, seal
from actor72_support import digest, same_words
from missing_text_proposal import (aligned_text_proposal, separator_problem,
                                  exact_separator_certificate, text_head_patch)
from mth_contract import PATHS, MODELS, LP_METHOD, LP_OPTIONS


def fixed_nontext_identity(owner):
    """Includes every actor word, unlike the earlier actor72 nonactor identity."""
    if type(owner) is not core.Owner:
        raise TypeError("Original actor24 owner type")
    owner.validate()
    prefix = "ndu.text-only.fixed.v1:" + ":".join((owner.input_weights.identity,
        owner.initial_weights.identity, owner.initial_weights.mode, owner.readout_weights.identity))
    arrays = list(owner.arrays())
    for m in (1,2,3):
        arrays.extend((("w"+str(m), owner.head_owner.weights[m]),
                       ("b"+str(m), owner.head_owner.biases[m])))
    return seal(prefix, arrays)


def _plain_solver_return(value):
    # OptimizeResult is a Mapping subclass whose __dict__ can be empty.
    # Preserve EVERY mapping item before the generic typed recorder sees it.
    if isinstance(value, Mapping):
        return {str(k): _plain_solver_return(v) for k, v in value.items()}
    if type(value) in (list,tuple):
        return type(value)(_plain_solver_return(x) for x in value)
    if value is None or type(value) in (bool,int,float,str) or isinstance(value, (np.ndarray,np.generic)):
        return value
    raise TypeError("Unexpected unretained solver return type: " + str(type(value)))


def _solve(problem):
    from scipy.optimize import linprog
    raw = linprog(np.asarray(problem["objective"], dtype="<f8"),
        A_ub=np.asarray(problem["A_ub"], dtype="<f8"),
        b_ub=np.asarray(problem["b_ub"], dtype="<f8"), bounds=problem["bounds"],
        method=LP_METHOD, options=dict(LP_OPTIONS))
    return {"raw_class": type(raw).__module__ + "." + type(raw).__qualname__,
            "all_mapping_fields": _plain_solver_return(raw), "method": LP_METHOD,
            "options": dict(LP_OPTIONS), "real_optimality_claimed": False}


def build_owner(original, patch):
    """Only declared ASCII text rows may change; preserve the initial mode."""
    before = fixed_nontext_identity(original)
    w, b = original.head_owner.weights[0].copy(), original.head_owner.biases[0].copy()
    indices = []
    for row in patch["rows"]:
        j = row["flat_text_output_index"]
        if (type(j) is not int or not 0 <= j < 64*257 or not 33 <= j % 257 <= 126
                or j in indices or len(row["weights"]) != 16):
            raise ValueError("Distinct complete original ASCII output rows")
        indices.append(j); w[j] = row["weights"]; b[j] = row["bias"]
    outside = np.ones(64*257, dtype=bool); outside[indices] = False
    same_words(w[outside], original.head_owner.weights[0][outside], "all unedited text weights")
    same_words(b[outside], original.head_owner.biases[0][outside], "all unedited text biases")
    head = heads.make_owner((owned(w),) + original.head_owner.weights[1:],
                            (owned(b),) + original.head_owner.biases[1:])
    candidate = core.make_owner(original.input_weights, head, original.initial_weights,
        original.readout_weights, *(getattr(original,k) for k in
          ("body", "adapter", "driver_raw", "actor_w", "actor_b")), actor_mass=original.actor_mass)
    if fixed_nontext_identity(candidate) != before:
        raise AssertionError("A nontext/actor/state/preference parameter changed")
    changed = int(np.count_nonzero(w.view(np.uint64) != original.head_owner.weights[0].view(np.uint64))
                  + np.count_nonzero(b.view(np.uint64) != original.head_owner.biases[0].view(np.uint64)))
    return {"owner": candidate, "fixed_nontext_identity": before,
            "edited_output_rows": tuple(indices), "changed_F64_words": changed,
            "parameters_total": 829287, "head_box": (-4,4), "deployed": False}


def proposals(reference, training_text, meter):
    dynamic, static = reference["dynamic_tree"], reference["static_tree"]
    proposed = []
    for i, packet in enumerate(dynamic.packets):
        observed = packet.memories[0]
        incumbent = reference["static_emissions"][()][i]["payloads"][0]
        proposed.append(meter.call("text_alignment", lambda a,b,c,d:
            aligned_text_proposal(a,b,c,d,retain=meter.callback("alignment_stage")),
            observed.raw, tuple(observed.missing), incumbent, training_text[i]))
    texts = tuple(x["proposed_text_bytes"] for x in proposed)
    masks = tuple(tuple(p.memories[0].missing) for p in dynamic.packets)
    all_features = tuple(tuple(map(float, tree.nodes[path].head_tape.features[i]))
        for tree in (dynamic,static) for path in (PATHS if not tree.static else ((),)) for i in (0,1))
    root_features = tuple(tuple(map(float, static.nodes[()].head_tape.features[i])) for i in (0,1))
    result = {}
    for label, features in zip(MODELS, (all_features, root_features)):
        contexts = tuple(i % 2 for i in range(len(features)))
        problem = separator_problem(features, contexts)
        returned = meter.call("lp_solve", _solve, problem)
        raw = returned["all_mapping_fields"]
        status_ok = raw.get("status") == 0 and raw.get("success") is True
        v = (0.0,) * 17
        reason = "solver_did_not_return_success"
        vector_valid = False
        if status_ok:
            x = raw.get("x")
            if type(x) is not np.ndarray or x.shape != (18,) or not np.isfinite(x).all():
                reason = "invalid_returned_finite_vector"
            elif np.any(np.abs(x[:17]) > 4):
                reason = "returned_word_outside_exact_head_box"
            else:
                v = tuple(map(float,x[:17]))
                vector_valid = True
        certificate = meter.call("separator_certificate",exact_separator_certificate,features,contexts,v)
        if vector_valid:
            reason = "positive_stored_word_margin" if certificate["strictly_separates_stored_features"] else "no_positive_stored_word_margin"
        chosen = reason == "positive_stored_word_margin"
        patch = text_head_patch(masks,texts,v) if chosen else {"rows": (), "changed_slots_upper_bound": 0}
        built = meter.call("build_text_owner", build_owner, dynamic.owner, patch)
        result[label] = {"owner": built["owner"], "construction": built,
            "problem": problem, "solver_return": returned, "certificate": certificate,
            "proposal_supported": chosen, "reason": reason, "texts": texts,
            "on_refusal": "incumbent owner words; no retry, no new labels or coordinates",
            "alignment_identity": digest(proposed), "actual_hard_gain_claimed": False}
        meter.keep("proposal_"+label, result[label])
    return {"alignments": tuple(proposed), "candidates": result,
            "target_usage": "already exposed original training text only", "new_target_reads": 0}
