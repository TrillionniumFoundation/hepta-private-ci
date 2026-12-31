"""Post-seal comparisons, using polynomial coefficients and Euler identities."""

from fractions import Fraction as F

from .q_anchors import hand_anchors
from .q_contract import POSITIVE_IDS, REFERENCE_LIMIT, REFERENCE_STEPS


def _form(posterior, coefficients):
    return sum((left * coefficients[i][j] * right
                for i, left in enumerate(posterior)
                for j, right in enumerate(posterior)), F(0))


def _positive(probe, prefix, row, oracle, fields, index):
    q, dq = oracle["probability_polynomial"][:2]
    full = oracle["critic_mass_polynomial"]
    fixed = oracle["fixed_critic_mass_polynomial"]
    posterior = tuple(p[0] / q for p in oracle["mass_polynomials"])
    value = full[0] / (q * q)
    coefficients = fields["critics"][index]
    direction = fields["critic_direction"][index]
    gradient = tuple(sum(((coefficients[i][j] + coefficients[j][i]) * weight
                          for j, weight in enumerate(posterior)), F(0))
                     for i in range(len(posterior)))
    # Euler's degree-two identities avoid reusing candidate centering code.
    psi1 = tuple(g - value for g in gradient)
    psi2 = tuple(2 * value * g - 3 * value * value for g in gradient)
    explicit = (full[1] - fixed[1]) / (q * q)
    mass_first = (fixed[1] * q - fixed[0] * dq) / (q * q)
    mass_second = (2 * fixed[0] * fixed[1] * q
                   - 3 * fixed[0] * fixed[0] * dq) / (q ** 4)
    critic_first = (full[1] - fixed[1]) / q
    critic_second = 2 * value * critic_first
    probe.check(prefix + "POSTERIOR", row.posterior == posterior)
    probe.check(prefix + "CRITIC", row.critic_value == value
                and value == _form(posterior, coefficients))
    probe.check(prefix + "BELIEF_GRADIENT", row.belief_gradient == gradient)
    probe.check(prefix + "FIRST_ADJOINT", row.mass_adjoint_first == psi1)
    probe.check(prefix + "SECOND_ADJOINT", row.mass_adjoint_second == psi2)
    probe.check(prefix + "EXPLICIT_CRITIC", row.critic_explicit_direction == explicit
                and explicit == _form(posterior, direction))
    probe.check(prefix + "MASS_FIRST", row.first_mass_direction == mass_first)
    probe.check(prefix + "MASS_SECOND", row.second_mass_direction == mass_second)
    probe.check(prefix + "CRITIC_FIRST", row.first_critic_direction == critic_first)
    probe.check(prefix + "CRITIC_SECOND", row.second_critic_direction == critic_second)
    probe.check(prefix + "DIRECTION_SPLIT",
                row.first_direction == mass_first + critic_first
                and row.second_direction == mass_second + critic_second)


def _boundary(probe, prefix, row, oracle, fields, index):
    fixed = oracle["fixed_critic_mass_polynomial"]
    probe.check(prefix + "BOUNDARY_EXPLICIT_NULL",
                row.critic_explicit_direction is None)
    probe.check(prefix + "BOUNDARY_CRITIC_ZERO",
                row.first_critic_direction == 0 and row.second_critic_direction == 0)
    probe.check(prefix + "BOUNDARY_MASS_DIRECTION",
                row.first_mass_direction == oracle["first_direction"]
                and row.second_mass_direction == oracle["second_direction"])
    if row.kind == "FIRST_ORDER_SUPPORT_BIRTH":
        dq = oracle["probability_polynomial"][1]
        posterior = tuple(p[1] / dq for p in oracle["mass_polynomials"])
        value = fixed[2] / (dq * dq)
        probe.check(prefix + "BIRTH_POSTERIOR", row.birth_posterior == posterior)
        probe.check(prefix + "BIRTH_VALUE", row.birth_critic_value == value
                    and value == _form(posterior, fields["critics"][index]))
        probe.check(prefix + "BIRTH_FIRST_ORDER_CRITIC",
                    oracle["critic_mass_polynomial"][2] == fixed[2])
    else:
        probe.check(prefix + "SECOND_ORDER_NULL",
                    row.birth_posterior is None and row.birth_critic_value is None)


def reference_comparison(probe, name, result, reference, fields):
    probe.check("REFERENCE_SCOPE", reference["execution_authority"] == "DENY_ALL")
    steps = reference["arithmetic_steps"]
    expected = REFERENCE_STEPS[POSITIVE_IDS.index(name)]
    probe.check("REFERENCE_STEPS", type(steps) is int
                and steps == expected and steps <= REFERENCE_LIMIT)
    probe.check("REFERENCE_BRANCH_COUNT",
                type(reference["branches"]) is tuple
                and len(reference["branches"]) == len(result.branches))
    for index, (candidate, oracle) in enumerate(zip(result.branches, reference["branches"])):
        prefix = "ORACLE_" + str(index) + "_"
        full = oracle["critic_mass_polynomial"]
        fixed = oracle["fixed_critic_mass_polynomial"]
        probe.check(prefix + "POLYNOMIAL_SHAPES",
                    type(full) is tuple and len(full) == 6
                    and type(fixed) is tuple and len(fixed) == 6
                    and all(type(x) is F for x in full + fixed)
                    and type(oracle["probability_polynomial"]) is tuple
                    and len(oracle["probability_polynomial"]) == 3
                    and all(type(x) is F for x in oracle["probability_polynomial"])
                    and len(oracle["mass_polynomials"]) == len(fields["belief"])
                    and type(oracle["mass_polynomials"]) is tuple
                    and all(type(p) is tuple and len(p) == 3
                            and all(type(x) is F for x in p)
                            for p in oracle["mass_polynomials"]))
        probe.check(prefix + "FIXED_CONSTANT", full[0] == fixed[0] and fixed[5] == 0)
        probe.check(prefix + "KIND", candidate.kind == oracle["kind"])
        probe.check(prefix + "MASS",
                    candidate.mass == tuple(p[0] for p in oracle["mass_polynomials"]))
        probe.check(prefix + "D_MASS",
                    candidate.mass_direction == tuple(p[1] for p in oracle["mass_polynomials"]))
        probe.check(prefix + "Q_DQ", (candidate.probability, candidate.probability_direction)
                    == oracle["probability_polynomial"][:2])
        for field in ("first", "second", "first_direction", "second_direction"):
            probe.check(prefix + field, getattr(candidate, field) == oracle[field])
        if candidate.kind == "POSITIVE_MASS":
            _positive(probe, prefix, candidate, oracle, fields, index)
        else:
            _boundary(probe, prefix, candidate, oracle, fields, index)
    for field in ("mean", "second_moment", "variance", "mean_direction",
                  "second_moment_direction", "variance_direction"):
        probe.check("ORACLE_TOTAL_" + field, type(reference[field]) is F
                    and getattr(result, field) == reference[field])
    hand_anchors(probe, name, result, reference)
