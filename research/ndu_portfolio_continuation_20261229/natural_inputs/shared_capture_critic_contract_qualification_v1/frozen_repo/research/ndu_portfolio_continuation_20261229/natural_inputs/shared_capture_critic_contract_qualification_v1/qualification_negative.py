"""Forty-four fixed rejections, each matched to its actual final raise site."""
from copy import deepcopy
from dataclasses import asdict, replace

from shared_capture_conditional_selector_v1.portfolio_catalog import PaidQuery
from shared_capture_critic_contract_v1._wire import float_word
from shared_capture_critic_contract_v1.artifact_contract import CriticArtifact
from shared_capture_critic_contract_v1.query_contract import (
    CriticResponse, PlanPrediction, make_query, validate_response)
from shared_capture_critic_contract_v1.transition_contract import validate_transition

from .qualification_evidence import need, reject_at
from .qualification_fixtures import (
    bank_mutation, live_owner_change, marker, model_update_fixture, rebuild)


def run_negative(journal, old):
    def reject(number, file, function, message, mutation, invoke):
        journal.run("N%02d" % number, "negative",
            dict(base="original_fixture", mutation=mutation,
                 call_target=file+":"+function), invoke,
            expected=reject_at(file, function, message))
    def profile(index, word):
        words = list(old.task.profile_words)
        words[index] = word
        return replace(old.task, profile_words=tuple(words))
    def response(**changes):
        changed = replace(old.response, **changes)
        return validate_response(old.bundle, old.query, changed, old.paid, old.owners)
    def bank_call(mutate):
        manifest, raw = bank_mutation(old, mutate)
        return manifest.verify_supplied_bytes(raw)

    reject(1, "_wire.py", "f64", "finite profile word",
        {"profile_words[3]": "7ff8000000000000"},
        lambda _r: profile(3, "7ff8000000000000"))
    reject(2, "task_contract.py", "__post_init__", "unsupported shared-capture profile",
        {"profile_words[3]": "3fd0000000000001"},
        lambda _r: profile(3, "3fd0000000000001"))
    reject(3, "task_contract.py", "__post_init__", "unsupported shared-capture profile",
        {"rho": "equal to original lambda"}, lambda _r: profile(1, old.task.profile_words[2]))
    reject(4, "task_contract.py", "__post_init__", "unsupported shared-capture profile",
        {"delta": "4000000000000000"}, lambda _r: profile(0, "4000000000000000"))
    reject(5, "_wire.py", "integer", "resource price",
        {"first_resource_price": True},
        lambda _r: replace(old.task, resource_ticks_per_unit=(True,)+old.task.resource_ticks_per_unit[1:]))
    reject(6, "task_contract.py", "__post_init__", "declared price/profile rate domain",
        {"selector_fixed_ticks": 312_500_001},
        lambda _r: replace(old.task, selector_fixed_ticks=312_500_001))

    def changed_preference(kind):
        task = profile(3, float_word(0.2)) if kind == "beta" else replace(
            old.task, owner_operation_ticks=old.task.owner_operation_ticks+1)
        new = rebuild(old, task=task, tag="preference-"+kind)
        return validate_transition(old.bundle, new.bundle, "critic_only")
    for n, kind in ((7, "beta"), (8, "price")):
        reject(n, "transition_contract.py", "validate_transition",
            "different task preference is not the same problem",
            {"preference": kind, "dependent_target_and_bindings": "rebuilt to legal new task"},
            lambda _r, kind=kind: changed_preference(kind))

    reject(9, "artifact_contract.py", "verify_supplied_bytes", "bank raw identity",
        {"bank_raw_sha256": marker("wrong-raw")},
        lambda _r: replace(old.bank, bank_raw_sha256=marker("wrong-raw")).verify_supplied_bytes(old.raw))
    reject(10, "artifact_contract.py", "verify_supplied_bytes", "bank canonical identity",
        {"bank_canonical_digest": marker("wrong-canonical")},
        lambda _r: replace(old.bank, bank_canonical_digest=marker("wrong-canonical")).verify_supplied_bytes(old.raw))
    reject(11, "return_contract.py", "validate_training_bank", "original dataset and common frozen model family",
        {"model_generation": marker("wrong-model")},
        lambda _r: replace(old.bank, model_generation=marker("wrong-model")).verify_supplied_bytes(old.raw))
    reject(12, "return_contract.py", "validate_training_bank",
        "fixed ordered train split without label leakage or model mixing",
        {"rows[0].split": "validation", "raw_and_canonical_hashes": "recomputed from this mutation"},
        lambda _r: bank_call(lambda b: b["rows"][0].__setitem__("split", "validation")))
    reject(13, "return_contract.py", "validate_training_bank",
        "fixed ordered train split without label leakage or model mixing",
        {"manifest_capture_ids": "reversed original immutable order"},
        lambda _r: replace(old.bank, capture_ids=tuple(reversed(old.bank.capture_ids))).verify_supplied_bytes(old.raw))
    reject(14, "artifact_contract.py", "verify_supplied_bytes", "bank collector/scorer/source chain",
        {"collector_source_sha256": marker("wrong-collector")},
        lambda _r: replace(old.bank, collector_source_sha256=marker("wrong-collector")).verify_supplied_bytes(old.raw))

    def stale_target(field):
        target = replace(old.critic.target, **{field: marker("stale-"+field)})
        critic = replace(old.critic, target=target)
        return replace(old.bundle, critic=critic)
    for n, field in ((15, "task_preference_digest"), (16, "model_generation"),
                     (17, "bank_generation"), (18, "training_split_digest")):
        reject(n, "artifact_contract.py", "__post_init__",
            "critic is stale for task/model/rebuilt law or train split",
            {"target_field": field, "value": marker("stale-"+field)},
            lambda _r, field=field: stale_target(field))
    reject(19, "artifact_contract.py", "__post_init__",
        "unchanged BindingSet fields do not match this exact version bundle",
        {"scientific_bindings.conditional_law_digest": marker("stale-binding-law")},
        lambda _r: replace(old.bundle, scientific_bindings=replace(
            old.bundle.scientific_bindings, conditional_law_digest=marker("stale-binding-law"))))
    reject(20, "artifact_contract.py", "__post_init__",
        "no proved uniform error accepted by this first interface",
        {"critic.uniform_error_bound": 0.0},
        lambda _r: replace(old.critic, uniform_error_bound=0.0))

    stale_message = "stale query, including epoch even when revision is unchanged"
    def changed_live(field, value):
        paid, owners = live_owner_change(old, field, value)
        return validate_response(old.bundle, old.query, old.response, paid, owners)
    for n, field, value in ((21, "epoch", 1), (22, "revision", 1),
                            (23, "state_digest", marker("different-committed-state"))):
        reject(n, "query_contract.py", "validate_response", stale_message,
            {"image_owner_field": field, "new_value": value,
             "anchor": "recomputed from changed complete owner snapshot"},
            lambda _r, field=field, value=value: changed_live(field, value))
    reject(24, "query_contract.py", "make_query",
        "actual paid query uses a different objective/model",
        {"binding_set_digest": marker("different-four-member-bindings")},
        lambda _r: make_query(old.bundle, replace(old.paid,
            binding_set_digest=marker("different-four-member-bindings")), old.owners))
    reject(25, "query_contract.py", "make_query",
        "actual paid query uses a different objective/model",
        {"past_rgb_sha256": marker("different-past-context")},
        lambda _r: make_query(old.bundle, replace(old.paid,
            past_rgb_sha256=marker("different-past-context")), old.owners))
    reject(26, "portfolio_catalog.py", "__post_init__",
        "fresh setup plus one two-ticket decision; no future labels",
        {"future_targets_exposed": True},
        lambda _r: replace(old.paid, future_targets_exposed=True))
    reject(27, "query_contract.py", "validate_response", stale_message,
        {"remaining[0]": old.paid.remaining[0]-1, "all_other_live_fields": "unchanged"},
        lambda _r: validate_response(old.bundle, old.query, old.response,
            replace(old.paid, remaining=(old.paid.remaining[0]-1,)+old.paid.remaining[1:]),
            old.owners))

    def mutable_features(record):
        before = deepcopy(old.paid.features)
        frozen = old.query.paid_query_json
        record["mutable_features_before"] = deepcopy(before)
        try:
            value = before["last_rgb_sum"]
            old.paid.features["last_rgb_sum"] = value-1 if value else 1
            old.paid.features["cell"] = (
                2*int(old.paid.features["last_rgb_sum"] >= 393216)
                + int(old.paid.features["temporal_abs_sum"] >= 73728))
            record["mutable_features_after"] = deepcopy(old.paid.features)
            record["query_string_unchanged_during_mutation"] = old.query.paid_query_json == frozen
            need(record["query_string_unchanged_during_mutation"], "query must own detached canonical bytes")
            return validate_response(old.bundle, old.query, old.response, old.paid, old.owners)
        finally:
            old.paid.features.clear()
            old.paid.features.update(before)
            record["mutable_features_restored"] = deepcopy(old.paid.features)
            need(old.paid.features == before and old.query.paid_query_json == frozen,
                 "restore the fixture without changing its frozen query")
    reject(28, "query_contract.py", "make_query",
        "actual paid query uses a different objective/model",
        {"mutation": "valid live feature edit after the immutable query snapshot",
         "restore": "finally, exact original dict contents"}, mutable_features)

    response_message = "response belongs to different query/critic/target/catalog"
    for n, field in ((29, "query_digest"), (30, "critic_generation"), (31, "target_digest")):
        reject(n, "query_contract.py", "validate_response", response_message,
            {"response_field": field, "value": marker("wrong-response-"+field)},
            lambda _r, field=field: response(**{field: marker("wrong-response-"+field)}))
    reject(32, "query_contract.py", "validate_response", response_message,
        {"predictions": "omit last feasible plan"},
        lambda _r: response(predictions=old.response.predictions[:-1]))
    reject(33, "query_contract.py", "__post_init__", "one immutable prediction per explicit plan",
        {"predictions": "duplicate first key in second position"},
        lambda _r: response(predictions=(old.response.predictions[0],)*2+old.response.predictions[2:]))
    reject(34, "query_contract.py", "validate_response", response_message,
        {"predictions": "reverse canonical order"},
        lambda _r: response(predictions=tuple(reversed(old.response.predictions))))
    reject(35, "_wire.py", "f64", "finite F64 predicted generation value",
        {"generation_value_bits": "7ff0000000000000"},
        lambda _r: PlanPrediction(old.query.plan_keys[0], "7ff0000000000000"))
    reject(36, "query_contract.py", "validate_response",
        "predicted value outside the fixed invariant box",
        {"first_generation_value_bits": float_word(0.01)},
        lambda _r: response(predictions=(replace(old.response.predictions[0],
            generation_value_bits=float_word(0.01)),)+old.response.predictions[1:]))
    for n, changes in ((37, {"authority": "EXECUTE"}), (38, {"uniform_error_bound": 0.0})):
        reject(n, "query_contract.py", "__post_init__",
            "no execution authority or unproved error bound", changes,
            lambda _r, changes=changes: response(**changes))

    def reused_update(field, record):
        new, update = model_update_fixture(old)
        record["synthetic_model_update"] = asdict(update)
        if field == "critic.training_receipt_sha256":
            critic = replace(new.critic, training_receipt_sha256=old.critic.training_receipt_sha256)
            changed = rebuild(new, tag="reuse-critic-training", critic=critic)
        else:
            bank = replace(new.bank, **{field: getattr(old.bank, field)})
            changed = rebuild(new, tag="reuse-"+field, bank=bank)
        return validate_transition(old.bundle, changed.bundle, "model_rebuild", update)
    for n, field in ((39, "bank_raw_sha256"), (40, "collector_receipt_sha256"),
                     (41, "scorer_receipt_sha256"), (42, "critic.training_receipt_sha256")):
        reject(n, "transition_contract.py", "validate_transition",
            "bind distinct rebuilt outputs/law and new critic training",
            {"reused_old_identity": field, "all_other_changed_version_fields": "legal metadata fixture"},
            lambda record, field=field: reused_update(field, record))

    def wrong_parent(record):
        new, update = model_update_fixture(old)
        update = replace(update, parent_model_generation=marker("unrelated-model-parent"))
        record["synthetic_model_update"] = asdict(update)
        return validate_transition(old.bundle, new.bundle, "model_rebuild", update)
    reject(43, "transition_contract.py", "validate_transition", "model update parent/child/task chain",
        {"model_update.parent_model_generation": marker("unrelated-model-parent")}, wrong_parent)
    reject(44, "transition_contract.py", "validate_transition",
        "only critic_only or model_rebuild is supported",
        {"mode": "active_run_rebind"},
        lambda _r: validate_transition(old.bundle, rebuild(old, tag="fresh-critic").bundle,
                                       "active_run_rebind"))
