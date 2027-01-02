"""Versioned initial-content empirical replies; no execution capability in metadata."""
from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation
import struct

from shared_capture_conditional_selector_v1.portfolio_catalog import catalog
from shared_capture_conditional_selector_v1.return_contract import canonical, digest, sha
from shared_capture_critic_contract_v1.artifact_contract import LawBankManifest, target_for
from shared_capture_critic_contract_v1.query_contract import (
    CriticQuery, CriticResponse, OwnerVersion, PlanPrediction, MEMBERS,
    paid_snapshot, request_context_digest, unpack_paid)
from shared_capture_critic_contract_v1.task_contract import TaskPreferenceManifest

COST_RULE = dict(schema="hepta.decimal-empirical-setup-cost.v1",
    fixed_ticks=1_000_000, completed_residual_evaluation_ticks=1,
    setup_and_decision_owner_operations=3, owner_operation_ticks=100_000,
    native_calls=0, host_seconds_and_storage_additional=True)


def objective(task, bank, source):
    return digest(dict(schema="hepta.live-content-decimal-objective.v1",
        generation_task=task.descriptor(), bank_generation=bank.generation(),
        source_generation=source, predictor="frozen Decimal reference at precision 90",
        setup_cost=COST_RULE, calibrated_error_bound=None))


@dataclass(frozen=True)
class EmpiricalVersion:
    source_generation: str
    task: TaskPreferenceManifest
    bank: LawBankManifest
    objective_digest: str
    binding_set_digest: str
    context_digest: str

    def __post_init__(self):
        for key in ("source_generation", "objective_digest", "binding_set_digest", "context_digest"):
            sha(getattr(self, key), key)
        if type(self.task) is not TaskPreferenceManifest or type(self.bank) is not LawBankManifest:
            raise ValueError("exact task and empirical bank manifests")
        if self.task != TaskPreferenceManifest.from_frozen_catalog(self.task.resource_profile_digest):
            raise ValueError("Decimal backend supports only the original frozen profile and prices")
        target_for(self.task, self.bank)
        if self.objective_digest != objective(self.task, self.bank, self.source_generation):
            raise ValueError("empirical execution objective differs")

    def identity(self):
        return digest(dict(schema="hepta.live-empirical-version.v1", **asdict(self)))

    def predictor_generation(self):
        return digest(dict(schema="hepta.decimal-empirical-predictor.v1",
            source_generation=self.source_generation, target=asdict(target_for(self.task, self.bank)),
            precision=90, point_rounding="Decimal to binary64 nearest",
            neural_critic=False, fitted_weights=None, training_receipt=None,
            native_identity=None, statistical_error_bound=None))


def query_for(version, paid, versions, *, observation_kind="initial_past_cell"):
    if type(version) is not EmpiricalVersion or observation_kind != "initial_past_cell":
        raise ValueError("unsupported generated-prefix or pending-duration conditioning")
    text = paid_snapshot(paid)
    current = unpack_paid(text)
    if (current.objective_digest != version.objective_digest
            or current.model_family_generation != version.bank.model_generation
            or current.binding_set_digest != version.binding_set_digest
            or request_context_digest(current) != version.context_digest):
        raise ValueError("query task/model/bindings/content differ")
    return CriticQuery(version.identity(), text, versions,
                       tuple(p["key"] for p in catalog(current)))


def snapshot(joint):
    """Re-read every live owner member; pending tickets have incremented revisions."""
    view = joint.owner.inspect(joint.frontier.run_id)
    rows = {r["process_id"]: r for r in view["processes"]}
    if set(rows) != set(MEMBERS) or set(joint.members) != set(MEMBERS) - {"controller"}:
        raise ValueError("complete four-member live owner")
    pending = {} if joint.pending is None else {
        t.frontier.process_id: t.frontier for t in joint.pending[1]}
    versions = []
    for name in MEMBERS:
        member = joint.members.get(name)
        frontier = pending.get(name, joint.frontier if member is None else member.frontier)
        binding = joint.binding if member is None else member.binding
        phase = joint.control["phase"] if member is None else member.payload["phase"]
        status = "pending" if name in pending else ("stopped" if phase == "TERMINAL" else "active")
        row = rows[name]
        if (row["epoch"], row["revision"], row["state_digest"], row["binding"], row["status"]) != (
                frontier.epoch, frontier.revision, frontier.state_digest, asdict(binding), status):
            raise ValueError("stale actual owner version or binding")
        versions.append(OwnerVersion.from_mapping(asdict(frontier)))
    return tuple(versions), view


def chosen(response):
    return max(response.predictions,
        key=lambda p: struct.unpack(">d", bytes.fromhex(p.generation_value_bits))[0]).plan_key


def validate_value(version, value):
    if (type(value) is not dict or value.get("schema") != "hepta.content-empirical-value.v1"
            or value.get("authority") != "DENY_ALL" or value.get("version_digest") != version.identity()
            or value.get("true_conditional_error_bound") is not None
            or value.get("numerical_certified_interval") is not None
            or type(value.get("native_calls")) is not int or value["native_calls"] != 0
            or value.get("generated_prefix_conditioning") is not False
            or value.get("pending_survival_observation") is not False
            or value.get("no_new_content_observation_after_initial_query") is not True):
        raise ValueError("versioned empirical point prediction only")
    row = dict(value["query"])
    row["owner_versions"] = tuple(OwnerVersion.from_mapping(x) for x in row["owner_versions"])
    row["plan_keys"] = tuple(row["plan_keys"])
    query = CriticQuery(**row)
    paid = unpack_paid(query.paid_query_json)
    if query != query_for(version, paid, query.owner_versions):
        raise ValueError("saved query version")
    row = dict(value["response"])
    row["predictions"] = tuple(PlanPrediction(**x) for x in row["predictions"])
    response = CriticResponse(**row)
    plans = catalog(paid)
    if type(value["decimal_values"]) is not dict or set(value["decimal_values"]) != set(query.plan_keys):
        raise ValueError("complete decimal plan values")
    def decimal_word(word):
        if type(word) is not str or len(word) > 256:
            raise ValueError("bounded Decimal string")
        try:
            result = Decimal(word)
        except InvalidOperation as error:
            raise ValueError("valid Decimal string") from error
        if not result.is_finite():
            raise ValueError("finite Decimal prediction and residual")
        return result
    if any(not Decimal(-4) <= decimal_word(x) <= 0 for x in value["decimal_values"].values()):
        raise ValueError("prediction outside invariant domain")
    if not Decimal(-4) <= decimal_word(value["full_setup_ndu_value"]) <= 0:
        raise ValueError("full setup prediction domain")
    numeric = value["numerical"]
    roots = 8 * len(plans) + 1
    if (any(type(numeric[k]) is not int for k in ("precision", "completed_roots", "residual_evaluations"))
            or numeric["precision"] != 90 or numeric["completed_roots"] != roots
            or numeric["residual_evaluations"] != roots*283
            or not Decimal(0) <= decimal_word(numeric["maximum_residual"]) <= Decimal("1e-70")
            or decimal_word(numeric["termination_residual_tolerance"]) != Decimal("1e-70")
            or value["setup_cost_rule"] != COST_RULE
            or type(value["setup_fee_ticks"]) is not int
            or value["setup_fee_ticks"] != 1_300_000 + roots*283):
        raise ValueError("reference work, residual or setup cost differs")
    if (value["law"]["query_capture_id"] != paid.capture_id
            or paid.capture_id in value["law"]["support_captures"]
            or value["law"]["cell"] != paid.features["cell"]):
        raise ValueError("empirical support or self-exclusion differs")
    expected = CriticResponse(query.identity(), version.predictor_generation(),
        target_for(version.task, version.bank).identity(),
        tuple(PlanPrediction(p["key"], struct.pack(">d", float(value["decimal_values"][p["key"]])).hex())
              for p in plans))
    if response != expected or value["selected_key"] != chosen(response):
        raise ValueError("response/target/catalog/numeric ranking mismatch")
    plan = next(p for p in plans if p["key"] == chosen(response))
    if canonical(value["selected_plan"]) != canonical(plan):
        raise ValueError("selected executable plan differs")
    return query, response, paid


def require_live_versions(query, live_versions):
    if query.owner_versions != live_versions:
        raise ValueError("stale response for actual owner versions")


def require_fresh(version, query, live_paid, live_versions):
    require_live_versions(query, live_versions)
    if query != query_for(version, live_paid, live_versions):
        raise ValueError("stale response for actual live paid query")


def committed_policy(joint, version):
    """Committed policy survives fencing; a stale uncommitted reply does not."""
    joint.verify_local()
    versions, view = snapshot(joint)
    from shared_capture_conditional_selector_v1.paid_decision import strict_json
    value = strict_json(joint.members["decision"].payload["value_json"])
    query, response, paid = validate_value(version, value)
    batch = joint.owner.inspect_batch(joint.frontier.run_id, value["admitted_batch_id"])
    if batch["outcome"] != "committed" or digest(dict(batch, outcome="pending")) != paid.admitted_batch_digest:
        raise ValueError("policy is not linked to a committed actual decision")
    expected = dict(version=version.identity(), query=query.identity(),
                    response=response.identity(), decision_batch=batch["batch_id"])
    if joint.control.get("content_response_receipt") != expected:
        raise ValueError("controller and decision were not committed together")
    return value, versions, view

