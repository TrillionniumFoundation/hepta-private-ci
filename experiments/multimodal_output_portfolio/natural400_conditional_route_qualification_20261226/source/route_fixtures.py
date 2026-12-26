"""Fixed synthetic tables, unrelated to the natural bank or completed LP18."""
from fractions import Fraction as Q

def point(loss, external):
    return {"loss": Q(loss), "external": Q(external)}

def row(identity, group, weight, static, dynamic):
    return {"identity": identity, "visible_class": group, "weight": Q(weight),
            "static": static, "dynamic": dynamic}

def problem(name, ceiling, rows):
    return {"owner_identity": "synthetic-one-owner", "contract_identity": "route-qualification:"+name,
            "ceiling": Q(ceiling), "rows": tuple(rows)}

def cases():
    positive = problem("positive", Q(4,3), (
        row("a", "a", 1, point(2,1), point(1,2)),))
    negative = problem("negative", Q(4,3), (
        row("a", "a", 1, point(1,2), point(2,1)),))
    mixed = problem("mixed", Q(4,3), (
        row("a", "a", Q(1,3), point(3,1), point(1,3)),
        row("b", "b", Q(1,3), point(1,3), point(2,1)),
        row("c", "c", Q(1,3), point(2,1), point(1,1))))
    distinct = problem("distinct", 3, (
        row("a", "left", Q(1,2), point(1,1), point(4,4)),
        row("b", "right", Q(1,2), point(4,4), point(1,1))))
    collision = problem("collision", 3, (
        row("a", "same", Q(1,2), point(1,1), point(4,4)),
        row("b", "same", Q(1,2), point(4,4), point(1,1))))
    forced = problem("forced", Q(9,4), (
        row("a", "shared", Q(1,4), point(4,2), None),
        row("b", "shared", Q(1,4), point(2,2), point(1,1)),
        row("c", "only-dynamic", Q(1,4), None, point(4,2)),
        row("d", "free", Q(1,4), point(4,2), point(2,4))))
    no_free = problem("no-free", 1, (
        row("a", "a", Q(1,2), point(2,1), None),
        row("b", "b", Q(1,2), None, point(4,1))))
    infeasible = problem("infeasible", Q(3,4), (
        row("a", "a", 1, point(2,1), point(1,2)),))
    bypass = problem("unpaid-bypass", 1, (
        row("a", "a", 1, point(1,1), point(1,1)),))
    paid = problem("positive-router-fee", 1, (
        row("a", "a", 1, point(Q(3,2),Q(3,2)), point(Q(3,2),Q(3,2))),))
    ties = problem("ties", Q(7,4), (
        row("a", "a", Q(1,2), point(2,1), point(1,2)),
        row("b", "b", Q(1,2), point(2,1), point(1,2))))
    return (
      {"name":"C01_positive_active", "problems":(positive,),
       "expected":({"q":(Q(1,3),),"loss":Q(5,3),"external":Q(4,3),"lambda":Q(1)},)},
      {"name":"C02_negative_active", "problems":(negative,),
       "expected":({"q":(Q(2,3),),"loss":Q(5,3),"external":Q(4,3),"lambda":Q(1)},)},
      {"name":"C03_mixed_signs_and_zero", "problems":(mixed,),
       "expected":({"q":(Q(1,2),Q(1),Q(1)),"loss":Q(5,3),"external":Q(4,3),"lambda":Q(1)},)},
      {"name":"C04_same_visible_class", "problems":(distinct,collision),
       "expected":({"q":(Q(0),Q(1)),"loss":Q(1),"external":Q(1),"lambda":Q(0)},
                   {"q":(Q(0),),"loss":Q(5,2),"external":Q(5,2),"lambda":Q(0)})},
      {"name":"C05_forced_common_legal_modes", "problems":(forced,),
       "expected":({"q":(Q(1,2),),"loss":Q(13,4),"external":Q(9,4),"lambda":Q(1),
                    "fixed_loss":Q(5,2),"fixed_external":Q(3,2)},)},
      {"name":"C06_no_free_classes", "problems":(no_free,),
       "expected":({"q":(),"loss":Q(3),"external":Q(1),"lambda":Q(0)},)},
      {"name":"C07_exact_infeasibility", "problems":(infeasible,),
       "expected":({"feasible":False,"minimum_external":Q(1)},)},
      {"name":"C08_router_fee_breaks_inclusion", "problems":(bypass,paid),
       "expected":({"q":(Q(0),),"loss":Q(1),"external":Q(1),"lambda":Q(0)},
                   {"feasible":False,"minimum_external":Q(3,2)})},
      {"name":"C09_tied_extreme_witness", "problems":(ties,),
       "expected":({"q":(Q(1),Q(1,2)),"loss":Q(5,4),"external":Q(7,4),"lambda":Q(1)},)}
    )

CASE_NAMES = (
 "C01_positive_active","C02_negative_active","C03_mixed_signs_and_zero",
 "C04_same_visible_class","C05_forced_common_legal_modes","C06_no_free_classes",
 "C07_exact_infeasibility","C08_router_fee_breaks_inclusion","C09_tied_extreme_witness",
 "C10_two_sign_risk_safe_rounding","R01_no_common_legal_mode",
 "R02_forged_visible_row_mapping","R03_boolean_random_bit_count","R04_non_fraction_coefficient")

EXPECTED_COUNTS = {
 "groups":14,"relaxed_calls":11,"relaxed_returns":11,
 "deterministic_calls":11,"deterministic_returns":11,
 "independent_vertex_calls":11,"independent_vertex_returns":11,
 "independent_dual_checks":11,"rounding_calls":3,"rounding_returns":2,
 "explicit_verifier_calls":1,"admission_calls":2,"expected_refusals":4,
 "dual_evaluations":15,"deterministic_tables":31,
 "reference_corners":31,"reference_edge_attempts":27,
 "models":0,"bank_reads":0,"original_lp18_calls":0,"random_draws":0}
