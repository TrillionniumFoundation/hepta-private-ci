"""Fixed at-node control. No model, RNG, file I/O or forged compiler table.

Caller must bind the original mean600 model/refiner and input, execute the
original at network, and account for the controller separately. This helper
consumes the original at ticket; its conditional uniformity remains external.
It is not yet wired into single_path_generate.py or physically qualified.
"""
PROFILE = "hepta.mean600.at-token-halves.q52-ceil.v1"
Q52 = 1 << 52
CONTINUE_I = 3473414407891
EMIT = 4500126212962605


def counts_for_refined_token(refined_token):
    if type(refined_token) is not int or not 0 <= refined_token < 10:
        raise ValueError("at_control_observed_token")
    return (EMIT, 0, CONTINUE_I) if refined_token < 5 else (Q52, 0, 0)


def select_existing_at_ticket(refined_token, ticket):
    counts = counts_for_refined_token(refined_token)
    if type(ticket) is not int or not 0 <= ticket < Q52:
        raise ValueError("at_control_uint52_ticket")
    action = 0 if ticket < counts[0] else 2
    if counts[action] <= 0:
        raise ValueError("at_control_zero_support")
    return action


def decision_record(refined_token, ticket):
    action = select_existing_at_ticket(refined_token, ticket)
    return dict(profile=PROFILE, refined_token=refined_token,
                counts=counts_for_refined_token(refined_token), ticket=ticket,
                selected=action, original_at_forward_required=True,
                original_at_ticket_reused=True, physical_selector_cost=None)

