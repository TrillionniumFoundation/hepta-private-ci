"""v2 actual-hard cache admission; no old Tree factory or model replay.

Original failed G plus successful complete independent readback evidence is mandatory.  These ordinary
provenance fields are not unforgeable capabilities.  Only the actor's 72 words
may vary after preparation; all targets, physical states and hard moments stay
fixed.  Preparing this cache never calls a codec, target source, C0, or head.
"""
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import json
import math
import numpy as np
import natural400_adaptive_actor_core as core
import natural400_terminal as terminal
from natural400_common import owned, seal
from actor72_support import PROFILE, array, digest, finite, fraction, same_words, sha, Trace

ACTOR_SHAPES = {"actor_w": (15, 3), "actor_b": (3,), "actor_mass": (8, 3)}
PATHS = ((),) + tuple(((a, s),) for a in (1, 2) for s in (-1, 1)) + tuple(
    ((a, s), (b, t)) for a in (1, 2) for s in (-1, 1) for b in (1, 2) for t in (-1, 1))
ACTIVE = tuple(p for p in PATHS if len(p) < 2)
PSI_SHA = "12ac94cab9321c63c553d930e0962def3068386294599b066e7791bf96e7f4fd"
TARGET_SCOPE = "singleton_original_target_quartet_per_row"
FEE_SCOPE = "frozen_exact_path_tariff_plus_fixed_root_extra_research_not_measured"


def actor_values(owner):
    if type(owner) is not core.Owner:
        raise TypeError("Exact published actor24 owner")
    owner.validate()
    return {k: owned(array(getattr(owner, k), shape, k, bound=16))
            for k, shape in ACTOR_SHAPES.items()}


def nonactor_identity(owner):
    if type(owner) is not core.Owner:
        raise TypeError("Exact published actor24 owner")
    owner.validate()
    prefix = (PROFILE + ":nonactor:" + owner.input_weights.identity + ":"
              + owner.head_owner.identity + ":" + owner.initial_weights.identity
              + ":" + owner.initial_weights.mode + ":" + owner.readout_weights.identity)
    return seal(prefix, ((k, getattr(owner, k)) for k in ("body", "adapter", "driver_raw")))


def retained_hard_projection(tree, emitted, scored):
    """Full hard return content, not a digest of a scalar alone."""
    if type(tree) is not core.Tree:
        raise TypeError("Exact new actor24 Tree, never an old re-sealed Tree")
    tree.validate()
    if type(emitted) is not dict or type(scored) is not dict:
        raise TypeError("Actual original emission and score_tree returns")
    return {"tree_identity": tree.identity, "owner_identity": tree.owner.identity,
            "nonactor_identity": nonactor_identity(tree.owner),
            "input_identity": tree.input_tape.identity, "kernel_identity": tree.kernel.source_id,
            "initial_mode": tree.owner.initial_weights.mode, "static": tree.static,
            "extra_initial_fee": tree.qualification_initial_fee,
            "emissions": emitted, "hard_scores": scored}


def retained_hard_projection_digest(tree, emitted, scored):
    return digest(retained_hard_projection(tree, emitted, scored))


def _admission(raw, expected_sha, tree, emitted, scored):
    if type(raw) is not bytes or not 0 < len(raw) <= 262144:
        raise ValueError("Complete bounded post-normal hard admission bytes")
    sha(expected_sha)
    if sha256(raw).hexdigest() != expected_sha:
        raise ValueError("Actual hard admission SHA differs")
    a = json.loads(raw)
    required = {"schema", "profile", "core_profile", "source_manifest_sha256", "source_pins_sha256",
        "psi_source_sha256", "environment_identity_sha256", "split", "context_ids",
        "target_law_scope", "fee_scope", "uniform_context_prior", "nonactor_identity",
        "initial_mode", "tree_identity", "hard_projection_sha256", "captures", "normal_job_id",
        "normal_status_sha256", "archive_sha256", "archive_manifest_sha256",
        "original_G_status", "original_G_exit_code", "readonly_job_id",
        "readonly_normal_status_sha256", "readonly_source_manifest_sha256",
        "readonly_result_sha256", "readonly_archive_sha256", "readonly_complete_exit0",
        "complete_archive_verified", "all_source_words_verified",
        "all_generation_before_targets_verified", "all_target_sources_verified",
        "all_actual_return_captures_verified", "hardware_cost_calibrated"}
    if type(a) is not dict or set(a) != required:
        raise ValueError("Exact complete composed-recovery admission fields")
    if (a["schema"] != "ndu.actor72.composed-hard-admission.v1" or a["profile"] != PROFILE
            or a["core_profile"] != core.PROFILE or a["split"] != "train"
            or a["context_ids"] != ["original-bank-train-8", "original-bank-train-9"]
            or a["target_law_scope"] != TARGET_SCOPE or a["fee_scope"] != FEE_SCOPE
            or a["uniform_context_prior"] is not True or a["hardware_cost_calibrated"] is not False
            or a["psi_source_sha256"] != PSI_SHA):
        raise ValueError("Actual source, law, context and normative fee scopes")
    if (a["original_G_status"] != "FAILED" or a["original_G_exit_code"] != 1
            or a["readonly_job_id"] == a["normal_job_id"]):
        raise ValueError("Original producer failure and distinct successful readback")
    for k in ("readonly_complete_exit0", "complete_archive_verified", "all_source_words_verified",
              "all_generation_before_targets_verified", "all_target_sources_verified",
              "all_actual_return_captures_verified"):
        if a[k] is not True:
            raise ValueError("Uncompleted composed evidence: " + k)
    for k in ("source_manifest_sha256", "source_pins_sha256", "psi_source_sha256",
              "environment_identity_sha256", "normal_status_sha256", "archive_sha256",
              "archive_manifest_sha256", "hard_projection_sha256", "readonly_normal_status_sha256",
              "readonly_source_manifest_sha256", "readonly_result_sha256", "readonly_archive_sha256"):
        sha(a[k], k)
    if type(a["normal_job_id"]) is not str or not a["normal_job_id"] or len(a["normal_job_id"]) > 128:
        raise ValueError("Actual original producer normal job")
    if (type(a["readonly_job_id"]) is not str or not a["readonly_job_id"]
            or len(a["readonly_job_id"]) > 128):
        raise ValueError("Actual successful independent readback normal job")
    if (a["tree_identity"] != tree.identity or a["nonactor_identity"] != nonactor_identity(tree.owner)
            or a["initial_mode"] != tree.owner.initial_weights.mode
            or a["hard_projection_sha256"] != retained_hard_projection_digest(tree, emitted, scored)):
        raise ValueError("Actual complete hard words are not the admitted producer")
    if type(a["captures"]) is not dict or set(a["captures"]) != {"tree", "emissions", "scores", "generation_seal", "target_release"}:
        raise ValueError("Five exact retained-source locators required")
    for key, row in a["captures"].items():
        if type(row) is not dict or set(row) != {"name", "manifest_sha256"}:
            raise ValueError("Complete capture locator: " + key)
        if type(row["name"]) is not str or not row["name"] or len(row["name"]) > 160:
            raise ValueError("Bounded capture name")
        sha(row["manifest_sha256"], key)
    return a


def _hard_rows(tree, emitted, scored):
    if tree.static or len(tree.packets) != 2 or set(tree.nodes) != set(PATHS):
        raise ValueError("One complete N2 dynamic21 source is required")
    if set(emitted) != set(PATHS) or set(scored) != {"tree_binding", "exact_hard_scores",
            "gross_quality_f64", "singleton_target_external_moments", "target_law_scope",
            "c0_backup_performed", "physical_path_probabilities_applied"}:
        raise ValueError("Complete actual original score_tree schema")
    binding = {"core_tree_identity": tree.identity, "owner_identity": tree.owner.identity,
        "input_identity": tree.input_tape.identity,
        "nodes": tuple((p, tree.nodes[p].identity) for p in PATHS)}
    if (scored["tree_binding"] != binding or scored["c0_backup_performed"] is not False
            or scored["physical_path_probabilities_applied"] is not False
            or scored["target_law_scope"] != "supplied_scoring_targets_not_learned_posterior"):
        raise ValueError("Original actual hard scope and full tree binding")
    for field in ("exact_hard_scores", "gross_quality_f64", "singleton_target_external_moments"):
        if type(scored[field]) is not dict or set(scored[field]) != set(PATHS):
            raise ValueError("All twenty-one scored paths: " + field)
    target_ids = [None, None]
    moments, log_moments, gross, fees = {}, {}, {}, {}
    for p in PATHS:
        out, rows, cm = emitted[p], scored["exact_hard_scores"][p], scored["singleton_target_external_moments"][p]
        if any(type(x) is not tuple or len(x) != 2 for x in (out, rows, cm)):
            raise ValueError("Complete two-row original returns")
        g = array(scored["gross_quality_f64"][p], (2,), "saved gross", bound=1)
        ms, ls, gs, fs = [], [], [], []
        for i, (packet, e, r, m) in enumerate(zip(tree.packets, out, rows, cm)):
            if (type(e) is not dict or e.get("target_accesses") != 0
                    or e.get("complete_heads_consumed") != 4 or e.get("proposal_identity") is not None
                    or e.get("observation_identity") != packet.identity
                    or type(e.get("payloads")) is not tuple or len(e["payloads"]) != 4
                    or any(type(b) is not bytes or len(b) > 32768 for b in e["payloads"])):
                raise ValueError("Four actual original hard output payloads")
            if (r["observation_identity"] != packet.identity
                    or r["emission_identity"] != terminal._emission_id(packet, e)
                    or r["is_ndu_value"] is not False or r["hard_codec_gradient_claimed"] is not False
                    or r["proposal_identity"] is not None or r["proposal_sign"] is not None):
                raise ValueError("No soft/continuous/proposal terminal substituted")
            q = r["quality"]
            if (q["quality_is_exact_rational"] is not True or q["soft_gradient_claimed"] is not False
                    or type(q["per_modality"]) is not tuple or len(q["per_modality"]) != 4):
                raise ValueError("Original four-modality exact hard reward")
            qualities = tuple(fraction(x) for x in q["per_modality"])
            if any(not 0 <= x <= 1 for x in qualities):
                raise ValueError("Actual per-modality quality domain")
            joint = sum(qualities, Fraction()) / 8 + min(qualities) / 2
            tariff = terminal.fees(packet, mode="dynamic", depth=len(p))
            if (q["joint"] != joint or r["gross_quality"] != joint or r["fees"] != tariff
                    or r["external_net_reward"] != joint - tariff["external_total_fee"]
                    or float(joint).hex() != float(g[i]).hex()):
                raise ValueError("Exact original quality and once-only path fee")
            tid = sha(r["target_identity"], "fixed singleton target identity")
            if target_ids[i] is None:
                target_ids[i] = tid
            elif target_ids[i] != tid:
                raise ValueError("Target law changed across conditional paths")
            if (m["probabilities_exact"] != (Fraction(1),) or m["eta_exact"] != Fraction(4)
                    or m["gross_quality_mean_exact"] != joint
                    or m["probability_mass_after_f64_conversion"] != 1.0
                    or m["moment_is_outward_interval"] is not False or m["is_ndu_leaf_definition"] is not False):
                raise ValueError("Actual original singleton moment, not continuous leaf M")
            value = finite(m["external_moment_f64"], "actual positive moment")
            logvalue = finite(m["external_log_moment_f64"], "actual saved log moment")
            if (not 0 < value < 64 or m["exponential_terms_f64"] != (value,)
                    or m["weighted_terms_f64"] != (value,)):
                raise ValueError("Complete original singleton exp/product return")
            ms.append(value); ls.append(logvalue); gs.append(joint); fs.append(tariff)
        moments[p] = owned(np.asarray(ms, dtype="<f8"))
        log_moments[p] = owned(np.asarray(ls, dtype="<f8"))
        gross[p], fees[p] = tuple(gs), tuple(fs)
    return moments, log_moments, gross, fees, tuple(target_ids)


@dataclass(frozen=True)
class HardCache:
    tree: object
    records: dict
    identity: str

    def validate(self):
        if type(self.tree) is not core.Tree or type(self.records) is not dict:
            raise TypeError("Actual source Tree and complete cache words")
        self.tree.validate()
        if (self.records["source_tree_identity"] != self.tree.identity
                or self.records["nonactor_identity"] != nonactor_identity(self.tree.owner)
                or self.records["initial_mode"] != self.tree.owner.initial_weights.mode
                or digest(self.records) != self.identity):
            raise ValueError("Hard cache source or retained words changed")
        return self

    def record(self):
        self.validate()
        return {"schema": PROFILE + ":cache", "identity": self.identity, **self.records}


def prepare_hard_cache(tree, emitted, hard_score, *, admission_bytes,
                       expected_admission_sha256, retain):
    """New v2 single-N2 API. Completion evidence is external to this function."""
    trace = Trace(retain)
    if type(tree) is not core.Tree:
        raise TypeError("Exact source actor24 Tree")
    tree.validate()
    admission = _admission(admission_bytes, expected_admission_sha256, tree, emitted, hard_score)
    moments, log_moments, gross, fees, target_ids = _hard_rows(tree, emitted, hard_score)
    nodes, branch_weights, branch_logs = {}, {}, {}
    for p in PATHS:
        node = tree.nodes[p]
        feature = node.readout_tape.output
        nodes[p] = {"boundary": owned(feature[:, :8]), "mass": owned(feature[:, 8:]),
                    "actor_features": owned(node.actor_features),
                    "saved_policy": owned(node.policy), "saved_soft": owned(node.soft_policy),
                    "saved_logits": owned(node.actor_logits), "saved_logs": owned(node.log_policy),
                    "saved_reach": owned(node.log_reach), "node_identity": node.identity,
                    "state_identity": node.state_identity, "readout_identity": node.readout_tape.identity,
                    "head_identity": node.head_tape.identity}
        if p not in ACTIVE:
            continue
        for action in (1, 2):
            plus = array(node.signals[action].probability_plus, (2,), "frozen event p")
            minus = 1.0 - plus
            for sign, mass in ((-1, minus), (1, plus)):
                if np.any(mass <= 0) or np.any(mass >= 1):
                    raise ValueError("Positive fixed branch support")
                key = p, action, sign
                branch_weights[key] = owned(mass)
                logmass = trace.call("fixed_event_log", np.log, mass)
                branch_logs[key] = owned(array(logmass, (2,), "fixed event log"))
                expected = node.log_reach + node.log_policy[:, action] + logmass
                same_words(expected, tree.nodes[p + ((action, sign),)].log_reach,
                           "Original event/actor path arithmetic")
    records = {"source_tree_identity": tree.identity, "source_owner_identity": tree.owner.identity,
        "nonactor_identity": nonactor_identity(tree.owner), "initial_mode": tree.owner.initial_weights.mode,
        "input_identity": tree.input_tape.identity, "kernel_identity": tree.kernel.source_id,
        "admission_sha256": expected_admission_sha256, "admission": admission,
        "context_ids": tuple(admission["context_ids"]), "uniform_context_weights": (Fraction(1, 2),) * 2,
        "paths": PATHS, "active_paths": ACTIVE, "encoded": owned(tree.input_tape.output),
        "nodes": nodes, "branch_weights": branch_weights, "branch_logs": branch_logs,
        "moments": moments, "saved_log_moments": log_moments, "gross_exact": gross,
        "path_fees": fees, "extra_fee": owned(tree.qualification_initial_fee),
        "target_identities": target_ids, "source_actor": actor_values(tree.owner),
        "fixed_event_log_counts": trace.counts,
        "raw_F64_path_law_not_outward_normalization": True,
        "new_target_codec_head_physics_C0_calls": 0}
    result = HardCache(tree, records, digest(records)).validate()
    retain({"operation": "prepare_hard_cache", "phase": "returned", "value": result.record()})
    return result


def bind_actor_owner(cache, owner):
    if type(cache) is not HardCache:
        raise TypeError("Actual-hard v2 cache")
    cache.validate()
    if (type(owner) is not core.Owner or nonactor_identity(owner) != cache.records["nonactor_identity"]
            or owner.initial_weights.mode != cache.records["initial_mode"]):
        raise ValueError("All twenty nonactor blocks and initial mode must be unchanged")
    actor_values(owner)
    return owner


def owner_with_actor(cache, values):
    cache.validate()
    if type(values) is not dict or set(values) != set(ACTOR_SHAPES):
        raise ValueError("Exactly the three actor blocks, 72 words")
    for k, shape in ACTOR_SHAPES.items():
        array(values[k], shape, k, bound=16)
    old = cache.tree.owner
    owner = core.make_owner(old.input_weights, old.head_owner, old.initial_weights, old.readout_weights,
        old.body, old.adapter, old.driver_raw, values["actor_w"], values["actor_b"],
        actor_mass=values["actor_mass"])
    return bind_actor_owner(cache, owner)
