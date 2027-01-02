"""R5 live binding around an explicitly non-executable dominance evaluation."""
from copy import deepcopy
from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation
import math
import time

from shared_capture_conditional_selector_v1.portfolio_catalog import catalog
from shared_capture_conditional_selector_v1.return_contract import canonical, digest, sha
from shared_capture_critic_contract_v1.artifact_contract import LawBankManifest, target_for
from shared_capture_critic_contract_v1.query_contract import (
    CriticQuery, OwnerVersion, MEMBERS, paid_snapshot, request_context_digest, unpack_paid)
from shared_capture_critic_contract_v1.task_contract import TaskPreferenceManifest
from evaluation import COST_RULE, validate_evaluation
from law_witness import restore_law

MAX_VALUE_BYTES = 65_536
VALIDATION_TOTALS = dict(calls=0, successes=0, failures=0, host_seconds=0.0,
                         inverse_solves=0, residual_evaluations=0)


def objective(task, bank, source):
    return digest(dict(schema="hepta.live-content-dominance-objective.v1",
        generation_task=task.descriptor(), bank_generation=bank.generation(),
        source_generation=source, selector="exact paired-atom finite-catalog dominance",
        evaluation="selected eight generation roots plus one priced setup root",
        setup_cost=COST_RULE, calibrated_error_bound=None))


@dataclass(frozen=True)
class DominanceVersion:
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
            raise ValueError("dominance backend supports only the original frozen profile and prices")
        target_for(self.task, self.bank)
        if self.objective_digest != objective(self.task, self.bank, self.source_generation):
            raise ValueError("new live dominance objective differs")

    def identity(self):
        return digest(dict(schema="hepta.live-dominance-version.v1", **asdict(self)))

    def predictor_generation(self):
        return digest(dict(schema="hepta.live-nine-root-predictor.v1",
            source_generation=self.source_generation, target=asdict(target_for(self.task, self.bank)),
            precision=90, selection="strict rational dominance; no discarded-plan values",
            completed_roots=9, setup_cost=COST_RULE, neural_critic=False,
            fitted_weights=None, native_identity=None, statistical_error_bound=None))


@dataclass(frozen=True)
class DominanceResponse:
    query_digest: str
    predictor_generation: str
    target_digest: str
    witness_digest: str
    evaluation_digest: str
    schema: str = "hepta.live-dominance-response.v1"
    authority: str = "DENY_ALL"

    def __post_init__(self):
        for key in ("query_digest", "predictor_generation", "target_digest", "witness_digest", "evaluation_digest"):
            sha(getattr(self, key), key)
        if self.schema != "hepta.live-dominance-response.v1" or self.authority != "DENY_ALL":
            raise ValueError("new metadata response without execution authority")

    def identity(self):
        return digest(asdict(self))


def query_for(version, paid, versions, *, observation_kind="initial_past_cell"):
    if type(version) is not DominanceVersion or observation_kind != "initial_past_cell":
        raise ValueError("unsupported generated-prefix or pending-duration conditioning")
    text = paid_snapshot(paid)
    current = unpack_paid(text)
    if (current.objective_digest != version.objective_digest
            or current.model_family_generation != version.bank.model_generation
            or current.binding_set_digest != version.binding_set_digest
            or request_context_digest(current) != version.context_digest):
        raise ValueError("query task/model/bindings/content differ")
    return CriticQuery(version.identity(), text, versions, tuple(p["key"] for p in catalog(current)))


def snapshot(joint):
    view = joint.owner.inspect(joint.frontier.run_id)
    rows = {r["process_id"]: r for r in view["processes"]}
    if set(rows) != set(MEMBERS) or set(joint.members) != set(MEMBERS) - {"controller"}:
        raise ValueError("complete four-member live owner")
    pending = {} if joint.pending is None else {t.frontier.process_id: t.frontier for t in joint.pending[1]}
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


def decimal_word(word):
    if type(word) is not str or len(word) > 256:
        raise ValueError("bounded Decimal string")
    try:
        value = Decimal(word)
    except InvalidOperation as error:
        raise ValueError("valid Decimal string") from error
    if not value.is_finite():
        raise ValueError("finite Decimal value")
    return value


def _validate_value(version, value):
    keys = {"schema", "authority", "version_digest", "admitted_batch_id", "query", "response",
        "law_witness", "evaluation", "selected_key", "selected_plan", "law", "setup_fee_ticks",
        "setup_cost_rule", "selected_generation_value", "full_setup_ndu_value",
        "uncomputed_plan_values_omitted", "generated_prefix_conditioning",
        "pending_survival_observation", "no_new_content_observation_after_initial_query"}
    if (type(version) is not DominanceVersion or type(value) is not dict or set(value) != keys
            or len(canonical(value)) > MAX_VALUE_BYTES
            or any(type(value[k]) is not dict for k in ("query","response","evaluation","law_witness"))
            or value["schema"] != "hepta.content-dominance-value.v1"
            or value["authority"] != "DENY_ALL" or value["version_digest"] != version.identity()
            or value["uncomputed_plan_values_omitted"] is not True
            or value["generated_prefix_conditioning"] is not False
            or value["pending_survival_observation"] is not False
            or value["no_new_content_observation_after_initial_query"] is not True
            or value["admitted_batch_id"] != "conditional.plan"):
        raise ValueError("new bounded dominance response, no inherited all-plan predictions")
    row = dict(value["query"])
    row["owner_versions"] = tuple(OwnerVersion.from_mapping(x) for x in row["owner_versions"])
    row["plan_keys"] = tuple(row["plan_keys"])
    query = CriticQuery(**row)
    paid = unpack_paid(query.paid_query_json)
    if query != query_for(version, paid, query.owner_versions):
        raise ValueError("saved query version")
    law = restore_law(version, paid, value["law_witness"])
    evaluation = value["evaluation"]
    if type(evaluation) is not dict:
        raise ValueError("separate inner evaluation object")
    numeric = evaluation["numerical"]
    if (any(type(numeric[k]) is not int for k in ("precision", "completed_roots", "residual_evaluations"))
            or type(numeric["roots"]) is not list or len(numeric["roots"]) != 9
            or type(evaluation["setup_fee_ticks"]) is not int
            or type(evaluation["host_seconds"]) not in (int, float)
            or not math.isfinite(evaluation["host_seconds"]) or evaluation["host_seconds"] < 0):
        raise ValueError("exact finite nine-root work and measured time")
    for key in ("selected_generation_value", "full_setup_ndu_value"):
        if not Decimal(-4) <= decimal_word(evaluation[key]) <= 0:
            raise ValueError("selected value outside invariant domain")
    for root in numeric["roots"]:
        if type(root["iterations"]) is not int or root["iterations"] != 280:
            raise ValueError("fixed inverse iterations")
        if (not Decimal(-4) <= decimal_word(root["value"]) <= 0
                or not Decimal(-4) <= decimal_word(root["argument"]) <= 0
                or not Decimal(0) <= decimal_word(root["residual"]) <= Decimal("1e-70")):
            raise ValueError("finite retained root domain and residual")
    for key in ("maximum_residual", "termination_residual_tolerance"):
        decimal_word(numeric[key])
    validate_evaluation(evaluation, paid, law, version.source_generation,
                        version.bank.bank_raw_sha256, query.identity())
    for key in ("selected_key", "selected_plan", "law", "setup_fee_ticks",
                "selected_generation_value", "full_setup_ndu_value"):
        if canonical(value[key]) != canonical(evaluation[key]):
            raise ValueError("live projection differs from inner evaluation: "+key)
    if value["setup_cost_rule"] != COST_RULE or type(value["setup_fee_ticks"]) is not int:
        raise ValueError("new setup cost rule")
    response = DominanceResponse(**value["response"])
    expected = DominanceResponse(query.identity(), version.predictor_generation(),
        target_for(version.task, version.bank).identity(), digest(value["law_witness"]), digest(evaluation))
    if response != expected:
        raise ValueError("response does not bind query, paired witness and complete evaluation")
    return query, response, paid


def validate_value(version, value):
    started = time.perf_counter()
    VALIDATION_TOTALS["calls"] += 1
    try:
        result = _validate_value(version, value)
        VALIDATION_TOTALS["successes"] += 1
        return result
    except BaseException:
        VALIDATION_TOTALS["failures"] += 1
        raise
    finally:
        VALIDATION_TOTALS["host_seconds"] += time.perf_counter()-started


def semantic_value(value):
    """Only one declared audit-time exclusion; all other scientific fields remain."""
    result = deepcopy(value)
    result["evaluation"].pop("host_seconds")
    result["response"]["evaluation_digest"] = digest(result["evaluation"])
    return result


def require_live_versions(query, live_versions):
    if query.owner_versions != live_versions:
        raise ValueError("stale response for actual owner versions")


def require_fresh(version, query, live_paid, live_versions):
    require_live_versions(query, live_versions)
    if query != query_for(version, live_paid, live_versions):
        raise ValueError("stale response for actual live paid query")


def committed_policy(joint, version):
    joint.verify_local()
    versions, view = snapshot(joint)
    from shared_capture_conditional_selector_v1.paid_decision import strict_json
    value = strict_json(joint.members["decision"].payload["value_json"])
    query, response, paid = validate_value(version, value)
    batch = joint.owner.inspect_batch(joint.frontier.run_id, value["admitted_batch_id"])
    if batch["outcome"] != "committed" or digest(dict(batch, outcome="pending")) != paid.admitted_batch_digest:
        raise ValueError("policy is not linked to a committed actual decision")
    work = strict_json(joint.control["paid_work_receipt_json"])
    times = work["past_query_host_seconds"]
    if (work["action"] != "plan" or work["completed"] is not True
            or any(type(work[k]) is not int for k in ("past_query_read_attempts","past_query_read_completions"))
            or work["past_query_read_attempts"] != 2 or work["past_query_read_completions"] != 2
            or type(times) is not list or len(times) != 2
            or any(type(t) not in (int,float) or not math.isfinite(t) or t < 0 for t in times)
            or work["query"] != query.identity() or work["response"] != response.identity()
            or work["actual_two_ticket_admission_verified"] is not True
            or work["complete_owner_freshness_verified"] is not True):
        raise ValueError("committed completed paid-read receipt differs")
    predictions = work["predictor_history"]
    if type(predictions) is not list or len(predictions) != 1:
        raise ValueError("one retained paid prediction work receipt")
    recorded = predictions[0]
    if (recorded["completed"] is not True or recorded["evaluation_started"] is not True
            or recorded["returned_evaluation"] is not True or recorded["automatic_retry"] is not False
            or recorded["full_scan_fallback"] is not False
            or recorded["completed_roots"] != 9 or recorded["residual_evaluations"] != 2547
            or recorded["setup_fee_ticks"] != value["setup_fee_ticks"]
            or recorded["query_digest"] != query.identity() or recorded["value_digest"] != digest(value)
            or recorded["bank_raw_sha256"] != version.bank.bank_raw_sha256
            or recorded["bank_bytes_read"] != version.bank.bank_raw_bytes
            or recorded["native_calls"] != 0 or recorded["neural_calls"] != 0):
        raise ValueError("retained successful nine-root work differs from committed response")
    expected = dict(version=version.identity(), query=query.identity(),
                    response=response.identity(), decision_batch=batch["batch_id"],
                    paid_work_digest=digest(work))
    if joint.control.get("content_response_receipt") != expected:
        raise ValueError("controller and decision were not committed together")
    return value, versions, view
