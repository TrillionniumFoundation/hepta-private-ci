"""Predeclared alpha=0 reuse of the original exact checker; no proposal optimization."""
from vertex_lp_work import need
from vertex_lp_check import same
from dyadic_vertex_check import verify as verify_dyadic

PINS = {
    7103: {"bytes":269564,"sha256":"bcfeaae79fcf89153435f898248297f7696895e0a33a6d71c6b287e82fa7203c"},
    8207: {"bytes":308182,"sha256":"167255c717db960f646d4a5630956d51d2404f99a808215f49ddb1ee55e14c7f"},
    9301: {"bytes":315779,"sha256":"ab4c53dbdd50a8c1662c33969fcb2e3127db2685cbd88f807e54c367277ade17"}}


def verify(records,identifiers,coordinate_order,proposal,source_pin,checkpoint,observation):
    """The caller separately joins whole proposal bytes to the original actual H and API."""
    need(callable(checkpoint) and type(observation) is dict and not observation,
         "fresh_pure_interior_observation")
    try:
        need(type(proposal) is dict and type(proposal.get("seed")) is int
             and proposal["seed"] in PINS and same(source_pin,PINS[proposal["seed"]]),
             "same_predeclared_actual_interior_bytes")
        answer=verify_dyadic(records,identifiers,coordinate_order,None,proposal,checkpoint,observation)
        need(answer["seed"]==proposal["seed"] and answer["complete"] is True,
             "same_pure_interior_matrix_seed")
        if answer["positive_direction_verified"]:
            need(answer["selection"]=="interior_certified_only"
                 and same(answer["alpha"],{"numerator_hex":"0x0","denominator_hex":"0x1"})
                 and answer["full_candidate_scans_completed"]==1,
                 "exact_alpha_zero_no_primary_repair")
        answer.update(proposal_policy="predeclared_pure_interior_alpha_zero",
            source_interior_proposal=dict(source_pin),primary_proposal_used=False,
            copied_old_mixed_gap=False,dual_upper_scope="Original checker with all dual multipliers zero.",
            reference_optimality_claimed=False,new_model_AD_LP_calls=0)
        checkpoint()
        return answer
    except BaseException as error:
        observation.update(complete=False,status="unresolved_incomplete",
            failure={"type":type(error).__name__,"message":str(error)})
        raise
