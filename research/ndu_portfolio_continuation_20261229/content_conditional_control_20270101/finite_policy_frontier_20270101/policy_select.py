"""Root comparison: strict enclosures, proved rational ties, otherwise a hull."""
from fractions import Fraction as F
import math
import time

from directed_decimal import I,FLOOR
from exact_law import fraction_json


def select_root(candidates,alphabets,work):
    started=time.perf_counter()
    work.root_selection_calls+=1
    try:
        if not candidates:
            raise ValueError("a complete nonempty root frontier is required")
        def cid(candidate):
            return candidate.plan.identity
        envelope=I(max(c.value.lo for c in candidates),max(c.value.hi for c in candidates))
        best_lower=max(c.value.lo for c in candidates)
        possible=[c for c in candidates if c.value.hi>=best_lower]
        result={"frontier_complete":True,"candidate_count":len(candidates),
            "possible_active":[cid(c) for c in possible],
            "global_max_value_enclosure":envelope.json(),
            "selected_candidate":None,"selected_witness":None,
            "exact_point_tie_proved":False,"unique_complete_global_policy":False,
            "point_value_equality_used_as_tie_evidence":False}
        strict=[c for c in candidates
                if all(c is other or c.value.lo>other.value.hi for other in candidates)]
        if len(strict)>1:
            raise ArithmeticError("inconsistent strict interval ordering")
        if strict:
            winner=strict[0]
            witness=dict(winner.plan.witness)
            unbound=sorted(set(alphabets)-set(witness))
            extensions=math.prod(len(alphabets[key]) for key in unbound)
            result.update(status="UNIQUE_GLOBAL_BRANCH",
                selected_candidate=cid(winner),selected_witness=witness,
                value_interval=winner.value.json(),jvp_interval=winner.tangent.json(),
                right_directional_derivative_kind="selected_smooth_policy_branch",
                strict_gaps=[{"other":cid(c),
                    "lower_bound":str(FLOOR.subtract(winner.value.lo,c.value.hi))}
                    for c in candidates if c is not winner],
                unbound_decision_keys=unbound,policy_extension_count=extensions,
                unique_complete_global_policy=extensions==1)
            return result
        q=possible[0].exact_value
        possible_ids={id(c) for c in possible}
        outsiders=[c for c in candidates if id(c) not in possible_ids]
        tied=(len(possible)>1 and type(q) is F
              and all(type(c.exact_value) is F and c.exact_value==q for c in possible)
              and all(F(c.value.hi)<q for c in outsiders))
        if tied:
            derivative=I(max(c.tangent.lo for c in possible),
                         max(c.tangent.hi for c in possible))
            directional=[c for c in possible
                if all(c is other or c.tangent.lo>other.tangent.hi for other in possible)]
            zfloor=max(c.tangent.lo for c in possible)
            result.update(status="EXACT_POINT_TIE_DIRECTIONAL_MAX",
                exact_point_tie_proved=True,exact_value=fraction_json(q),
                value_interval=I.rational(q).json(),jvp_interval=derivative.json(),
                right_directional_derivative_kind="maximum_of_proved_active_branch_derivatives",
                active_value_proofs=[{"candidate":cid(c),"value":fraction_json(c.exact_value),
                    "proof":"original_leaf_or_recursive_rational_shadow"} for c in possible],
                strict_outsider_gaps=[{"other":cid(c),
                    "lower_bound":fraction_json(q-F(c.value.hi))} for c in outsiders],
                possible_directional_maximizers=[cid(c) for c in possible if c.tangent.hi>=zfloor],
                unique_directional_candidate=None if len(directional)!=1 else cid(directional[0]),
                global_value_branch_remains_tied=True)
            return result
        hull=I(min(c.tangent.lo for c in possible),max(c.tangent.hi for c in possible))
        result.update(status="UNSEPARATED_ACTIVE_HULL",value_interval=envelope.json(),
            jvp_interval=hull.json(),
            right_directional_derivative_kind="hull_of_possibly_active_policy_derivatives",
            single_active_policy_or_exact_tie_not_proved=True)
        return result
    finally:
        work.selection_seconds+=time.perf_counter()-started
