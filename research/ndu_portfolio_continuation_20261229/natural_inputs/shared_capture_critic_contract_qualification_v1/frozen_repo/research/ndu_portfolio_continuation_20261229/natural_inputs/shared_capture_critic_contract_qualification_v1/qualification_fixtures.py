"""Explicit metadata fixtures, plus one byte-pinned original 21-row bank."""
from copy import deepcopy
from dataclasses import asdict, replace
import hashlib
import json
from types import SimpleNamespace

from shared_capture_conditional_ndu_v1.decision_types import BindingSet
from shared_capture_conditional_selector_v1.portfolio_catalog import PaidQuery
from shared_capture_critic_contract_v1._wire import float_word
from shared_capture_critic_contract_v1.task_contract import (
    CATALOG_DIGEST, FEATURE_DIGEST, SCORE_DIGEST, TaskPreferenceManifest)
from shared_capture_critic_contract_v1.artifact_contract import (
    CriticArtifact, LawBankManifest, VersionBundle, execution_objective_digest, target_for)
from shared_capture_critic_contract_v1.query_contract import (
    MEMBERS, CriticResponse, OwnerVersion, PlanPrediction, make_query)
from shared_capture_critic_contract_v1.transition_contract import ModelUpdateRecord


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def sha(value):
    return hashlib.sha256(value).hexdigest()


def marker(label):
    return sha(("METADATA_FIXTURE_NOT_AN_EXECUTION:" + label).encode("ascii"))


def anchor(owners):
    return sha(canonical({v.process_id: asdict(v) for v in owners}))


def request_context(paid):
    return sha(canonical(dict(schema="hepta.critic-past-request-context.v1",
        capture_id=paid.capture_id, past_rgb_sha256=paid.past_rgb_sha256,
        feature_schema_digest=FEATURE_DIGEST, features=paid.features)))


def response_for(scenario, query=None):
    query = scenario.query if query is None else query
    return CriticResponse(query.identity(), scenario.critic.generation(),
        scenario.critic.target.identity(),
        tuple(PlanPrediction(k, float_word(-1.0)) for k in query.plan_keys))


def assemble(task, bank, *, tag, capture, past, features, critic=None,
             source_generation=None, remaining=None, owners=None):
    critic = critic or CriticArtifact(target_for(task, bank), marker(tag+"/weights"),
        marker("critic-source"), marker(tag+"/critic-training"))
    source_generation = source_generation or marker("execution-source")
    owner_binding = marker(tag+"/four-member-bindings")
    owners = owners or tuple(OwnerVersion("metadata-fixture-run", kind, 0,
        1 if kind in ("controller", "decision") else 0, marker(kind+"/state"))
        for kind in MEMBERS)
    paid = PaidQuery(owners[0].run_id, capture, past, deepcopy(features),
        bank.model_generation, marker("temporary-objective"), owner_binding,
        marker(tag+"/admitted-batch"), anchor(owners),
        (10_000_000, 32, 10_000, 1_000_000) if remaining is None else remaining, 3, 32)
    objective = execution_objective_digest(task, bank, critic, source_generation)
    bindings = BindingSet(bank.model_generation, objective, task.resource_profile_digest,
        marker("capture-support"), request_context(paid), bank.generation(),
        critic.generation(), FEATURE_DIGEST, task.profile_digest(), SCORE_DIGEST)
    bundle = VersionBundle(task, bank, critic, source_generation, owner_binding, bindings)
    paid = replace(paid, objective_digest=objective)
    query = make_query(bundle, paid, owners)
    result = SimpleNamespace(task=task, bank=bank, critic=critic, bundle=bundle,
        paid=paid, owners=owners, query=query, tag=tag)
    result.response = response_for(result)
    return result


def original_fixture(raw, input_locations):
    # The entry pins the original bytes before this function is imported/called.
    bank_json = json.loads(raw)
    locations = {r["relative_path"]: r for r in input_locations["files"]}
    task = TaskPreferenceManifest.from_frozen_catalog(marker("resource-profile"))
    bank = LawBankManifest(task.identity(), bank_json["model_family_generation"],
        sha(raw), len(raw), sha(canonical(bank_json)),
        bank_json["dataset_manifest_sha256"],
        tuple(r["capture_id"] for r in bank_json["rows"]),
        bank_json["collector_source_freeze_sha256"],
        bank_json["scorer_source_freeze_sha256"],
        locations["original_collection/COLLECTOR_RECEIPT.json"]["sha256"],
        locations["original_scoring/SCORER_RECEIPT.json"]["sha256"])
    first = bank_json["rows"][0]
    s = assemble(task, bank, tag="old", capture=first["capture_id"],
        past=first["past_rgb_sha256"], features=first["features"])
    s.raw, s.bank_json = raw, bank_json
    return s


def rebuild(s, *, tag="changed", task=None, bank=None, critic=None):
    task = s.task if task is None else task
    bank = s.bank if bank is None else bank
    if bank.task_preference_digest != task.identity():
        bank = replace(bank, task_preference_digest=task.identity())
    if critic is None:
        critic = replace(s.critic, target=target_for(task, bank),
            weights_sha256=marker(tag+"/weights"),
            training_receipt_sha256=marker(tag+"/critic-training"))
    return assemble(task, bank, tag=tag, capture=s.paid.capture_id,
        past=s.paid.past_rgb_sha256, features=s.paid.features, critic=critic,
        source_generation=s.bundle.source_generation)


def model_update_fixture(old):
    bank = replace(old.bank, model_generation=marker("new/model"),
        bank_raw_sha256=marker("new/bank-raw"),
        bank_canonical_digest=marker("new/bank-canonical"),
        collector_receipt_sha256=marker("new/collector-receipt"),
        scorer_receipt_sha256=marker("new/scorer-receipt"))
    new = rebuild(old, tag="new", bank=bank)
    record = ModelUpdateRecord(old.task.identity(), old.bank.model_generation,
        bank.model_generation, marker("new/model-training"),
        marker("new/model-training-inputs"), 1)
    return new, record


def serial(s):
    return dict(scope="METADATA_FIXTURE; no actual paid owner or learned critic",
        task=asdict(s.task), bank=asdict(s.bank), critic=asdict(s.critic),
        bundle=asdict(s.bundle), paid=asdict(s.paid),
        owners=[asdict(v) for v in s.owners], query=asdict(s.query),
        response=asdict(s.response))


def bank_mutation(s, mutate):
    value = deepcopy(s.bank_json)
    mutate(value)
    raw = canonical(value)
    manifest = replace(s.bank, bank_raw_sha256=sha(raw), bank_raw_bytes=len(raw),
                       bank_canonical_digest=sha(canonical(value)))
    return manifest, raw


def live_owner_change(s, field, value):
    owners = tuple(replace(v, **{field: value}) if v.process_id == "image" else v
                   for v in s.owners)
    return replace(s.paid, owner_anchor_digest=anchor(owners)), owners
