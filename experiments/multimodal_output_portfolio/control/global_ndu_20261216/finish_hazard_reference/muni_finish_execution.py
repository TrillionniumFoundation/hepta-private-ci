"""Real paid-field execution; online actions and offline candidates have separate ledgers."""
from dataclasses import asdict
from fractions import Fraction
import math

import torch

from .finish_budget import checked_topology, fee_vector
from .muni_euler_field import checked_hash, digest, tensor


class ExecutionFailure(RuntimeError):
    def __init__(self, report, partial):
        super().__init__("FINISH execution failed; inspect retained report and partial tensors")
        self.report, self.partial = report, partial


def _begin(session, topology, fees, scope):
    checked_topology(topology)
    if session.closed or session.report["scope"] != scope:
        raise ValueError("fresh session of the declared execution scope required")
    if session.steps != topology.budget.grid_steps or any(session.report["actual"].values()):
        raise ValueError("fresh session and the exact budget grid required")
    online_fees = fee_vector(topology, fees)
    prices = fees.exact()
    report = session.report
    report.update(execution_events=[], execution_errors=[], work_spent=topology.budget.init,
                  work_by_kind={"init": topology.budget.init, "policy": 0, "field": 0, "output": 0},
                  fee_spent=str(prices["init"]), fee_prices={k: str(v) for k, v in prices.items()},
                  budget=asdict(topology.budget), declared_upstream_init=topology.budget.init,
                  init_receipt_manifest=session.input_pins["manifest"],
                  online_terminal_plans=[asdict(row) for row in topology.terminals],
                  online_terminal_fees=[str(x) for x in online_fees],
                  cost_basis="per-input declared logical work and fees; not measured MAC/time",
                  audit_overhead_in_integer_plan=False,
                  policy_fee_scope="admitted feature computation, callback and action selection",
                  feature_operations_independently_metered=False)
    return prices, {"initial_state": session.initial.clone(), "context": session.context.clone(),
                    "observations": [], "prefix_states": [], "terminal_standardized": [],
                    "terminal_raw": [], "report": report}


def _charge(session, budget, prices, kind):
    report = session.report
    work = getattr(budget, kind)
    report["work_spent"] += work
    report["work_by_kind"][kind] += work
    report["fee_spent"] = str(Fraction(report["fee_spent"]) + prices[kind])


def _field(session, budget, prices, state, index):
    session.validate_query(state, index)
    if index == session.steps:
        raise ValueError("u=1 has no paid field query")
    _charge(session, budget, prices, "field")
    return session.query(state, index)


def _close(session, partial, error):
    if error is not None:
        session.report["execution_errors"].append(type(error).__name__ + ": " + str(error))
    try:
        session.seal()
    except Exception as exc:
        session.report["execution_errors"].append("seal: " + str(exc))
    session.report["batch_sum_declared_work"] = session.batch * session.report["work_spent"]
    session.report["batch_sum_declared_fees"] = str(session.batch * Fraction(session.report["fee_spent"]))
    failed = bool(session.report["execution_errors"] or session.report["integrity_errors"])
    session.report["status"] = "failed" if failed else "complete"
    if failed:
        raise ExecutionFailure(session.report, partial) from error
    return partial


def build_bank(session, topology, fees):
    """Enumerate all admitted stop positions; no policy, scorer or future-feature callback."""
    prices, partial = _begin(session, topology, fees, "offline_bank")
    b, state, error = topology.budget, session.initial.clone(), None
    remaining = b.total - b.init - b.field - b.output
    try:
        for row in topology.terminals:
            k = row.prefix_steps
            partial["prefix_states"].append(state.clone())
            if row.voluntary:
                partial["observations"].append(session.observe(state, k, remaining))
            paid = _field(session, b, prices, state, k)
            finished = paid.at("finish")
            partial["terminal_standardized"].append(finished.squeeze(1).clone())
            _charge(session, b, prices, "output")
            partial["terminal_raw"].append(session.transform(finished))
            session.report["execution_events"].append({
                "prefix": k, "operation": "offline_candidates", "field_reused_for_next": row.voluntary,
                "terminal_state_sha256": digest(finished),
                "counterfactual_online_remaining": row.planned_remaining})
            if row.voluntary:
                state = paid.at("next")
                remaining -= b.policy + b.field
        session.report.update(offline_policy_work_executed=0, inference_budget_caps_bank=False,
                              actual_bank_field_queries=len(topology.terminals),
                              expected_bank_batch_nfe=2 * len(topology.terminals),
                              expected_bank_sample_nfe=2 * session.batch * len(topology.terminals))
    except Exception as exc:
        error = exc
    return _close(session, partial, error)


def rollout(session, topology, fees, finish_probability, uniforms, policy_admission_sha256):
    """One online request with explicit uniforms; the callback only sees current observations."""
    checked_topology(topology)
    if session.batch != 1 or not callable(finish_probability):
        raise ValueError("online version requires batch one and an admitted probability callback")
    checked_hash(policy_admission_sha256)
    if (type(uniforms) not in (list, tuple) or len(uniforms) != topology.decisions
            or any(type(u) is not float or not math.isfinite(u) or not 0 <= u < 1
                   for u in uniforms)):
        raise ValueError("one explicit finite [0,1) Python float per potential decision")
    prices, partial = _begin(session, topology, fees, "online")
    b, state, error = topology.budget, session.initial.clone(), None
    reserve, remaining, log_probability = b.field + b.output, b.total - b.init - b.field - b.output, 0.0
    session.report.update(policy_admission_sha256=policy_admission_sha256,
                          policy_phase_includes_feature_construction=True,
                          uniforms=list(uniforms), forced_action_probability_added=False)
    try:
        for row in topology.terminals:
            k = row.prefix_steps
            partial["prefix_states"].append(state.clone())
            event = {"prefix": k, "spendable_before_policy": remaining,
                     "reserved_before": reserve, "forced_causes": list(row.forced_causes)}
            session.report["execution_events"].append(event)
            finish = not row.voluntary
            if row.voluntary:
                observation = session.observe(state, k, remaining)
                partial["observations"].append(observation)
                observed = [digest(observation.state), digest(observation.context)]
                event["observation_sha256"] = observed
                _charge(session, b, prices, "policy")
                remaining -= b.policy
                session.report["actual"]["policy_callbacks"] += 1
                with torch.no_grad():
                    probability = finish_probability(observation)
                tensor(observation.state, state.shape, session.device)
                tensor(observation.context, session.context.shape, session.device)
                if observed != [digest(observation.state), digest(observation.context)]:
                    raise ValueError("policy mutated its supplied observation")
                if isinstance(probability, torch.Tensor):
                    if probability.ndim or probability.dtype not in (torch.float32, torch.float64):
                        raise ValueError("probability must be a finite floating scalar")
                    probability = probability.item()
                if (type(probability) is not float or not math.isfinite(probability)
                        or not 0 <= probability <= 1):
                    raise ValueError("FINISH probability must lie in [0,1]")
                finish = uniforms[k] < probability
                selected = probability if finish else 1 - probability
                log_probability += math.log(selected)
                event.update(probability_finish=probability, uniform=uniforms[k],
                             action="finish" if finish else "continue",
                             selected_log_probability=math.log(selected))
            else:
                event["action"] = "forced_finish"
            paid = _field(session, b, prices, state, k)
            if finish:
                reserve -= b.field
            else:
                remaining -= b.field
            state = paid.at("finish" if finish else "next")
            event.update(spendable_after=remaining, reserved_after_field=reserve,
                         resulting_state_sha256=digest(state))
            if finish:
                _charge(session, b, prices, "output")
                reserve -= b.output
                partial["terminal_standardized"].append(state.squeeze(1).clone())
                partial["terminal_raw"].append(session.transform(state))
                if session.report["work_spent"] != row.planned_spent or reserve != 0:
                    raise ValueError("executed terminal work disagrees with the canonical ledger")
                session.report.update(terminal_index=k, terminal_reason=event["action"],
                    work_remaining=b.total - session.report["work_spent"],
                    joint_policy_log_probability=log_probability)
                break
    except Exception as exc:
        error = exc
    return _close(session, partial, error)


def fixed_plan(session, topology, fees, finish_index):
    """A declared complete Euler plan bypasses policy and pays no invented policy fee."""
    checked_topology(topology)
    b = topology.budget
    if (type(finish_index) is not int or not 0 <= finish_index < b.grid_steps
            or b.init + (finish_index + 1) * b.field + b.output > b.total):
        raise ValueError("fixed plan must be a complete affordable prefix/FINISH program")
    fee_vector(topology, fees)
    prices = fees.exact()
    if prices["init"] + (finish_index + 1) * prices["field"] + prices["output"] > 1:
        raise ValueError("fixed plan fee must share the admitted total-fee bound one")
    prices, partial = _begin(session, topology, fees, "online")
    state, error = session.initial.clone(), None
    try:
        for k in range(finish_index + 1):
            partial["prefix_states"].append(state.clone())
            paid = _field(session, b, prices, state, k)
            state = paid.at("finish" if k == finish_index else "next")
        _charge(session, b, prices, "output")
        partial["terminal_standardized"].append(state.squeeze(1).clone())
        partial["terminal_raw"].append(session.transform(state))
        session.report.update(terminal_index=finish_index, terminal_reason="fixed_plan",
                              work_remaining=b.total - session.report["work_spent"],
                              joint_policy_log_probability=0.0, policy_bypassed=True)
    except Exception as exc:
        error = exc
    return _close(session, partial, error)
