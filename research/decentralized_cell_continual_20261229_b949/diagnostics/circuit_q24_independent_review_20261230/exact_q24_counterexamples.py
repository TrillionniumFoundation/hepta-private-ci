"""Four tiny exact arithmetic witnesses; no native or trained-model execution."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform
import time

Q = 1 << 24
LIMIT = 8 * Q


def row(weight, bias, value):
    assert max(abs(weight), abs(bias), abs(value)) <= LIMIT
    numerator = bias * Q + weight * value
    assert abs(numerator) < 1 << 63
    # Fraction.__int__ truncates toward zero without a float conversion.
    result = int(Fraction(numerator, Q))
    assert abs(result) <= LIMIT
    return result


def main():
    began = time.perf_counter()
    positive_domain = [0, 1, 2]
    positive = [row(Q // 2, 1, z) for z in positive_domain]
    positive_fixed = [z for z, output in zip(positive_domain, positive) if z == output]
    assert positive == [1, 1, 2] and positive_fixed == [1, 2]
    assert Fraction(abs(positive[2] - positive[1]), 1) > Fraction(1, 2)
    negative_domain = [0, 1]
    negative = [row(-Q // 2, 1, z) for z in negative_domain]
    assert negative == [1, 0]
    assert not any(z == output for z, output in zip(negative_domain, negative))
    states = [(a, b) for a in (1, 2) for b in (1, 2)]
    outputs = [(row(Q // 2, 1, b), row(Q // 2, 1, a)) for a, b in states]
    fixed = [state for state, output in zip(states, outputs) if state == output]
    assert all(output in states for output in outputs)
    assert fixed == [(1, 1), (2, 2)]
    assert outputs[states.index((1, 2))] == (2, 1)
    assert outputs[states.index((2, 1))] == (1, 2)
    before = row(-Q, 0, row(-Q, 0, Q))
    after = row(Q, 0, row(Q, 0, Q))
    mixed = row(-Q, 0, row(Q, 0, Q))
    assert before == after == Q and mixed == -Q
    assert Fraction((mixed - Q) ** 2, Q ** 2) == 4
    result = dict(schema="hepta.independent-q24-circuit-witnesses.v1",
        reviewed_document_commit="677e8c9b3927d1b13e2242cbf94064998193bced",
        reviewed_native_source_commit="e9920642b2f2acb6fed9d1dcb1d0e13771635294",
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        python=platform.python_version(), exact_arithmetic="int(Fraction(integer_numerator,Q))",
        positive_feedback=dict(raw_weight=Q//2, raw_bias=1, domain=positive_domain,
            outputs=positive, fixed_points=positive_fixed,
            continuous_coefficient="1/2", claimed_half_lipschitz_bound_violated=True),
        negative_feedback=dict(raw_weight=-Q//2, raw_bias=1, domain=negative_domain,
            outputs=negative, fixed_points=[], period=2, continuous_absolute_coefficient="1/2"),
        two_cell_feedback=dict(raw_weight_each=Q//2, raw_bias_each=1, domain=states,
            outputs=outputs, fixed_points=fixed, other_two_states_form_period_two=True,
            continuous_absolute_coupling=[["0", "1/2"], ["1/2", "0"]]),
        mixed_version=dict(input_raw=Q, old_weights_raw=[-Q,-Q], new_weights_raw=[Q,Q],
            mixed_weights_raw=[Q,-Q], old_output_raw=before, new_output_raw=after,
            mixed_output_raw=mixed, squared_error_raw=(mixed-Q)**2, squared_error_normalized="4"),
        cases=4, elapsed_seconds=time.perf_counter()-began,
        model_training=False, original_12288_controls_repeated=False,
        native_host_or_shared_encoder_execution=False,
        scope="Exact arithmetic witnesses on the legal numerical row domain; not end-to-end native or model-quality evidence")
    Path(__file__).with_name("EXACT_RESULTS.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
