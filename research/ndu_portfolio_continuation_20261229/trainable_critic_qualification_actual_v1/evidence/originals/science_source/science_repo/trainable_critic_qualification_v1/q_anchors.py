"""Predeclared rational anchors; no candidate or reference calls."""

from fractions import Fraction as F

from .q_contract import POSITIVE_IDS


def hand_anchors(probe, name, result, reference):
    if name == POSITIVE_IDS[0]:
        probe.check("HAND_FIXED_CRITIC_COMPATIBILITY", all(
            row["critic_mass_polynomial"] == row["fixed_critic_mass_polynomial"]
            and row["critic_mass_polynomial"][5] == 0
            for row in reference["branches"]))
        probe.check("HAND_FIXED_CRITIC_ZERO_EXPLICIT", all(
            row.critic_explicit_direction == 0
            and row.first_critic_direction == 0 and row.second_critic_direction == 0
            and row.first_direction == row.first_mass_direction
            and row.second_direction == row.second_mass_direction
            for row in result.branches))
        probe.check("HAND_FULL_WORK_ZERO_DC", result.work.attempts == 2934)
    elif name == POSITIVE_IDS[1]:
        probe.check("HAND_CRITIC_ONLY", (result.mean, result.second_moment, result.variance,
                    result.mean_direction, result.second_moment_direction,
                    result.variance_direction) == (F(-2), F(4), F(0), F(1, 2), F(-2), F(0)))
    elif name == POSITIVE_IDS[2]:
        probe.check("HAND_NONSYMMETRIC_GRADIENT",
                    result.branches[0].belief_gradient == (F(-7, 2), F(-13, 2)))
    elif name == POSITIVE_IDS[3]:
        row, polynomial = result.branches[1], reference["branches"][1]
        probe.check("HAND_FIRST_ORDER_BIRTH",
                    row.birth_posterior == (F(1, 4), F(3, 4))
                    and row.birth_critic_value == F(-1, 16)
                    and row.first_direction == F(-1, 32)
                    and row.second_direction == F(1, 512))
        probe.check("HAND_FIRST_ORDER_A", polynomial["critic_mass_polynomial"]
                    == (F(0), F(0), F(-1, 64), F(-1, 8), F(0), F(0)))
        probe.check("HAND_FIRST_ORDER_TOTALS",
                    (result.mean, result.second_moment, result.mean_direction,
                     result.second_moment_direction, result.variance_direction)
                    == (F(-1, 2), F(1, 4), F(15, 32), F(-191, 512), F(49, 512)))
    elif name == POSITIVE_IDS[4]:
        row, polynomial = result.branches[1], reference["branches"][1]
        probe.check("HAND_SECOND_ORDER_Q",
                    polynomial["probability_polynomial"] == (F(0), F(0), F(1)))
        probe.check("HAND_SECOND_ORDER_A",
                    polynomial["critic_mass_polynomial"]
                    == (F(0), F(0), F(0), F(0), F(-1), F(1, 2)))
        probe.check("HAND_SECOND_ORDER_VALUE",
                    row.kind == "ZERO_FIRST_ORDER_MASS"
                    and row.first_direction == 0 and row.second_direction == 0)
    elif name == POSITIVE_IDS[5]:
        probe.check("HAND_RARE_POSITIVE", result.branches[0].kind == "POSITIVE_MASS"
                    and result.branches[0].probability == F(1, 1 << 63))
    elif name == POSITIVE_IDS[6]:
        probe.check("HAND_FULL_WORK_MOVING_DC", result.work.attempts == 2934)
    elif name == POSITIVE_IDS[7]:
        row, polynomial = result.branches[0], reference["branches"][0]
        probe.check("HAND_GENUINE_DEGREE_FIVE",
                    polynomial["critic_mass_polynomial"]
                    == (F(-1), F(1, 8), F(1, 8), F(-1, 32), F(-1, 32), F(1, 128)))
        probe.check("HAND_DEGREE_FIVE_FIXED", polynomial["fixed_critic_mass_polynomial"]
                    == (F(-1), F(0), F(0), F(0), F(0), F(0)))
        probe.check("HAND_DEGREE_FIVE_SPLIT",
                    row.first_mass_direction == 0 and row.second_mass_direction == 0
                    and row.first_critic_direction == F(1, 8)
                    and row.second_critic_direction == F(-1, 4)
                    and result.variance == 0 and result.variance_direction == 0)
    elif name == POSITIVE_IDS[8]:
        probe.check("HAND_ANTISYMMETRIC_DIRECTION", result.mean_direction == 0
                    and result.second_moment_direction == 0
                    and reference["branches"][0]["critic_mass_polynomial"]
                    == (F(-2), F(0), F(0), F(0), F(0), F(0)))
    elif name == POSITIVE_IDS[9]:
        large = F((1 << 64) - 1)
        probe.check("HAND_FULL_INPUT_WIDTH", result.mean_direction == large
                    and result.second_moment_direction == -4 * large
                    and result.variance_direction == 0)
    else:
        raise AssertionError("UNREGISTERED_ANCHOR")
