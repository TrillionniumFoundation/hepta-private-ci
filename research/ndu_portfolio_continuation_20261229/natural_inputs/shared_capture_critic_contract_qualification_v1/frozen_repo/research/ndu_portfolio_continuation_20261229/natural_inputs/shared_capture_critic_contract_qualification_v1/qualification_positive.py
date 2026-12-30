"""The eight fixed positive metadata cases; no value fitting or model calls."""
from dataclasses import asdict, replace

from shared_capture_critic_contract_v1.artifact_contract import VersionBundle, target_for
from shared_capture_critic_contract_v1.query_contract import make_query, validate_response
from shared_capture_critic_contract_v1.task_contract import TaskPreferenceManifest
from shared_capture_critic_contract_v1.transition_contract import validate_transition

from .qualification_evidence import need
from .qualification_fixtures import anchor, assemble, model_update_fixture, rebuild, response_for


def response_checks(value, _record):
    need(value["authority"] == "DENY_ALL", "response authority")
    need(value["uniform_error_bound"] is None and value["full_setup_value"] is None, "unknown response bounds")
    need(value["selected_action"] is None, "metadata result selects no action")
    need(value["actual_owner_admission_verified_by_this_module"] is False, "owner admission remains external")
    need(value["model_execution_performed"] is False, "response performs no model work")
    return dict(authority_denied=True, unknown_error=True, no_action=True)


def transition_checks(value, _record):
    need(value["authority"] == "DENY_ALL", "transition authority")
    need(value["new_request_required"] and not value["existing_run_rebinding_authorized"], "no active-run migration")
    need(not value["external_receipt_truth_verified"], "receipt truth remains external")
    need(not value["actual_bank_recollection_performed"] and not value["critic_training_performed"], "no invented learning")
    for key in ("old_uniform_error_bound", "new_uniform_error_bound", "true_regret_bound",
                "output_improvement", "full_setup_value"):
        need(value[key] is None, "unknown transition quantity: "+key)
    return dict(authority_denied=True, new_request_only=True, unknown_error_and_improvement=True)


def run_positive(journal, old):
    def p01(_record):
        task = TaskPreferenceManifest.from_frozen_catalog(old.task.resource_profile_digest)
        before = task.identity()
        descriptor = task.descriptor()
        descriptor["score_rule"]["semantic_alignment_claim"] = True
        descriptor["prices"]["owner_operation_ticks"] += 1
        descriptor["catalog"]["physical_actions"][0][2][0] += 1
        need(task == old.task and before == task.identity(), "detached descriptor and exact frozen catalog")
        return dict(task_digest=before, descriptor_detached=True)
    journal.run("P01", "positive", dict(call="TaskPreferenceManifest.from_frozen_catalog/descriptor"), p01)

    def p02(_record):
        result = old.bank.verify_supplied_bytes(old.raw)
        need(result["rows"] == 21 and result["authority"] == "DENY_ALL", "original train bank")
        need(result["statistical_error_bound"] is None, "training bank has no claimed confidence bound")
        return result
    journal.run("P02", "positive", dict(call="LawBankManifest.verify_supplied_bytes",
        bank_source="original byte-pinned 21-row input; no tensor load"), p02)

    def p03(_record):
        expected = target_for(old.task, old.bank)
        bundle = VersionBundle(old.task, old.bank, old.critic, old.bundle.source_generation,
                               old.bundle.owner_binding_set_digest, old.bundle.scientific_bindings)
        need(expected == old.critic.target and bundle == old.bundle, "exact nominal target chain")
        return dict(target_digest=expected.identity(), bundle_digest=bundle.identity(),
                    critic_fit_performed=False)
    journal.run("P03", "positive", dict(call="target_for/VersionBundle"), p03)
    journal.run("P04", "positive", dict(call="validate_response", expected_plans=10),
        lambda _r: validate_response(old.bundle, old.query, old.response, old.paid, old.owners),
        check=lambda value, record: (
            need(value["predictions"] == 10, "complete ten-plan response"), response_checks(value, record))[1])

    def p05(_record):
        new = rebuild(old, tag="critic-refresh")
        return validate_transition(old.bundle, new.bundle, "critic_only")
    journal.run("P05", "positive", dict(call="validate_transition", mode="critic_only",
        versions="METADATA_FIXTURE, not actual training"), p05, check=transition_checks)

    def p06(record):
        new, update = model_update_fixture(old)
        record["synthetic_model_update"] = asdict(update)
        return validate_transition(old.bundle, new.bundle, "model_rebuild", update)
    journal.run("P06", "positive", dict(call="validate_transition", mode="model_rebuild",
        versions="METADATA_FIXTURE; no actual outputs/law/weights exist for new generation"),
        p06, check=transition_checks)

    def p07(record):
        owners = tuple(replace(v, epoch=v.epoch+1) for v in old.owners)
        paid = replace(old.paid, owner_anchor_digest=anchor(owners))
        query = make_query(old.bundle, paid, owners)
        response = response_for(old, query)
        need(query != old.query, "new epoch creates a distinct metadata request")
        need(tuple(v.revision for v in owners) == tuple(v.revision for v in old.owners),
             "epoch change with unchanged revision")
        record["fresh_fixture_owners"] = [asdict(v) for v in owners]
        return validate_response(old.bundle, query, response, paid, owners)
    journal.run("P07", "positive", dict(call="make_query/validate_response",
        scope="new independent metadata query, no active-run upgrade"), p07, check=response_checks)

    def p08(_record):
        one = assemble(old.task, old.bank, tag="no-resource", capture=old.paid.capture_id,
            past=old.paid.past_rgb_sha256, features=old.paid.features,
            critic=old.critic, remaining=(0, 0, 0, 0))
        need(one.query.plan_keys == ("image0_video0",), "only no-output plan remains")
        result = validate_response(one.bundle, one.query, one.response, one.paid, one.owners)
        need(result["predictions"] == 1, "single feasible response")
        return result
    journal.run("P08", "positive", dict(call="make_query/validate_response",
        remaining=[0, 0, 0, 0], expected_plans=["image0_video0"]), p08, check=response_checks)
