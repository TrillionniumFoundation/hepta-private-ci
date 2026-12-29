"""Reuse the frozen 94-bias arithmetic with an explicit full94 result scope.

The parent function's full original return contains historical two-output and
144-payload labels. Preserve it as an original; do not relabel that object or
use those labels as this new endpoint's generation/acceptance gate.
"""
import bias_proposal as parent
import gc_contract as C


def propose(base, owner, control, reverse, *, source_sha, retain):
    original = parent.propose(base, owner, control, reverse,
                              source_sha=source_sha, retain=retain)
    original_receipt = C.keep(retain, 'ascii94.parent_bias_proposal.original_return', original)
    names = ('candidate', 'J_word_gradient', 'exact_F64_word_displacement',
             'exact_word_proxy_dot', 'positive_proxy_filter', 'parameter_family', 'step')
    value = {name: original[name] for name in names}
    value.update(parent_source_sha256=source_sha,
        parent_complete_return_receipt=original_receipt,
        parent_historical_two_output_labels_not_current_endpoint_gate=True,
        new_semantics='fixed full94 output-law real-expression probability VJP; only94 slot0 biases',
        new_endpoint_logical_bundles=1692, new_endpoint_payload_references=6768,
        new_endpoint_actual_serializations=1746,
        both_full94_endpoints_required_even_for_zero_direction=True,
        new_arithmetic_or_gradient_recomputation_in_wrapper=0,
        uniform_gradient_error_or_hard_gain_proved=False, automatic_adoption=False)
    C.keep(retain, 'ascii94.restricted_proposal.complete_return', value)
    return value
