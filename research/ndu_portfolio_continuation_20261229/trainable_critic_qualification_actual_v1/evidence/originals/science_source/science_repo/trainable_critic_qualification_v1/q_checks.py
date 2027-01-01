"""Exact nominal and failure checks for the frozen trainable-critic run."""

from fractions import Fraction as F

from .q_contract import CALL_NS, CANDIDATE_LIMIT, CHECK_NAME_CAP


class Probe:
    def __init__(self, target, limit, clock):
        self.rows, self.limit, self.clock = target, limit, clock

    def check(self, name, condition):
        if (type(name) is not str or not name.isascii()
                or len(name) > CHECK_NAME_CAP
                or any(not (c.isalnum() or c in "_:.") for c in name)
                or len(self.rows) >= self.limit):
            raise ValueError("CHECK_RECORD_DOMAIN")
        row = {"check": name, "passed": condition is True}
        self.rows.append(row)
        self.clock.check()
        if not row["passed"]:
            raise AssertionError(name)


def check_work(probe, api, work, requested_deadline, limit, completed, success):
    probe.check("WORK_NOMINAL", type(work) is api.WorkSnapshot)
    probe.check("WORK_COUNT_TYPE", type(work.attempts) is int and work.attempts > 0)
    probe.check("WORK_KINDS_TUPLE", type(work.by_kind) is tuple)
    allowed = {"require", "input_fraction", "add", "sub", "mul", "div", "compare", "finish"}
    probe.check("WORK_KINDS", all(type(row) is tuple and len(row) == 2
                and row[0] in allowed and type(row[1]) is int and row[1] > 0
                for row in work.by_kind))
    probe.check("WORK_KINDS_UNIQUE", len({x[0] for x in work.by_kind}) == len(work.by_kind))
    probe.check("WORK_SUM", sum(x[1] for x in work.by_kind) == work.attempts)
    probe.check("WORK_LIMIT", work.operation_limit == limit)
    probe.check("WORK_DEADLINE_BINDING", work.deadline_ns == requested_deadline)
    probe.check("WORK_COMPLETED", work.completed_branches == completed)
    probe.check("WORK_ELAPSED", type(work.elapsed_ns) is int and work.elapsed_ns >= 0)
    if success:
        probe.check("WORK_SUCCESS_BOUNDS", work.attempts <= limit
                    and work.elapsed_ns < CALL_NS and work.expired is False)


def positive_structure(probe, api, result, spec, deadline):
    probe.check("RESULT_NOMINAL", type(result) is api.SensitivityResult)
    probe.check("RESULT_BRANCH_TUPLE", type(result.branches) is tuple
                and len(result.branches) == len(spec.outcome_ids))
    probe.check("AGGREGATE_FRACTIONS", all(type(getattr(result, field)) is F
                for field in ("mean", "second_moment", "variance", "mean_direction",
                              "second_moment_direction", "variance_direction")))
    probe.check("RESULT_SCOPE", result.execution_authority == "DENY_ALL"
                and result.physical_calibration is None and result.full_host_cost is None
                and result.scope == "FINITE_AFFINE_QUADRATIC_CRITIC_ONLY")
    check_work(probe, api, result.work, deadline, CANDIDATE_LIMIT,
               len(spec.outcome_ids), True)
    for index, row in enumerate(result.branches):
        prefix = "BRANCH_" + str(index) + "_"
        probe.check(prefix + "NOMINAL", type(row) is api.BranchResult)
        probe.check(prefix + "IDENTITY", row.outcome_id == spec.outcome_ids[index])
        probe.check(prefix + "MASS_SHAPE", type(row.mass) is tuple
                    and type(row.mass_direction) is tuple
                    and len(row.mass) == len(spec.belief)
                    and len(row.mass_direction) == len(spec.belief))
        probe.check(prefix + "FRACTIONS", all(type(v) is F for v in
                    (*row.mass, *row.mass_direction, row.probability,
                     row.probability_direction, row.first, row.second,
                     row.first_direction, row.second_direction,
                     row.first_mass_direction, row.second_mass_direction,
                     row.first_critic_direction, row.second_critic_direction)))
        probe.check(prefix + "MASS_SUM", sum(row.mass, F(0)) == row.probability
                    and sum(row.mass_direction, F(0)) == row.probability_direction)
        if row.kind == "POSITIVE_MASS":
            probe.check(prefix + "POSITIVE", row.probability > 0 and type(row.critic_value) is F
                        and type(row.critic_explicit_direction) is F)
            probe.check(prefix + "POSTERIOR", type(row.posterior) is tuple
                        and all(type(x) is F for x in row.posterior)
                        and row.posterior == tuple(x / row.probability for x in row.mass))
            probe.check(prefix + "ADJOINTS", all(type(v) is tuple and len(v) == len(row.mass)
                        and all(type(x) is F for x in v)
                        for v in (row.belief_gradient, row.mass_adjoint_first,
                                  row.mass_adjoint_second)))
            probe.check(prefix + "NO_BIRTH_FIELDS", row.birth_posterior is None
                        and row.birth_critic_value is None)
        else:
            probe.check(prefix + "ZERO_KIND", row.kind in
                        {"FIRST_ORDER_SUPPORT_BIRTH", "ZERO_FIRST_ORDER_MASS"})
            probe.check(prefix + "ZERO_AND_NULL", row.probability == 0
                        and row.first == 0 and row.second == 0
                        and all(v is None for v in
                            (row.posterior, row.critic_value, row.belief_gradient,
                             row.mass_adjoint_first, row.mass_adjoint_second,
                             row.critic_explicit_direction)))
            if row.kind == "FIRST_ORDER_SUPPORT_BIRTH":
                probe.check(prefix + "BIRTH", row.probability_direction > 0
                            and row.birth_posterior == tuple(
                                x / row.probability_direction for x in row.mass_direction)
                            and type(row.birth_critic_value) is F)
            else:
                probe.check(prefix + "FIRST_ORDER_ZERO", row.probability_direction == 0
                            and row.first_direction == 0 and row.second_direction == 0
                            and row.birth_posterior is None and row.birth_critic_value is None)
    probe.check("JOINT_NORMALIZATION", sum((r.probability for r in result.branches), F(0)) == 1)
    probe.check("JOINT_TANGENT", sum((r.probability_direction for r in result.branches), F(0)) == 0)
    probe.check("AGGREGATE_DOMAIN", -4 <= result.mean <= 0 and result.variance >= 0)


def expected_rejection(probe, api, error, name, code, deadline, limit):
    expected_type = api.SensitivityDeadline if code == "DEADLINE" else api.SensitivityError
    probe.check("EXACT_REJECTION_TYPE", type(error) is expected_type)
    probe.check("EXACT_REJECTION_CODE", error.code == code and error.args == (code,))
    probe.check("NO_PARTIAL_RESULT", not hasattr(error, "result")
                and not hasattr(error, "partial") and not hasattr(error, "branches"))
    completed = 1 if name == "R21_mid_second_branch_budget" else 0
    check_work(probe, api, error.work, deadline, limit, completed, False)
    if code == "WORK_LIMIT":
        probe.check("MID_SECOND_BRANCH_LIMIT", error.work.attempts == 2101
                    and error.work.completed_branches == 1 and error.work.expired is False)
    elif code == "DEADLINE":
        probe.check("PREEXPIRED_ONLY", deadline == 0 and error.work.attempts == 1
                    and error.work.completed_branches == 0 and error.work.expired is True)
    else:
        probe.check("ADMISSION_ONLY", error.work.completed_branches == 0
                    and error.work.attempts <= CANDIDATE_LIMIT and error.work.expired is False)

