"""First-order real-model partials at a live accepted forward tape.

All original multiplication parentheses are retained. No finite-difference,
root re-solve, model evaluation or source-law optimization occurs in backward.
"""
import math
from .identity import backward_charge, digest, finite, hex_words, scale_call_bound, word


def backward(owner, tape, seed, *, expected_forward_id):
    owner._locate_tape(tape, expected_forward_id)
    finite(seed, "cotangent")
    count = len(tape._inputs.probabilities)
    tape._consumed = True
    result = None
    with owner._stage("backward", backward_charge(count)) as row:
        owner._check_content(tape)
        row.update(input_id=tape._record["input_id"], forward_id=tape.forward_id,
                   seed_hex=f"{word(seed):016x}", forward_record=tape._record)
        node, saved = tape._inputs, tape._saved
        p, y, value = node.probabilities, node.continuations, saved.value
        t = math.tanh(value)
        hprime_reference = saved.a+saved.b*t
        hprime, = owner._call(row, "slope", (saved.a, saved.b, t),
                             (hprime_reference,), "accepted-root-slope")
        row.update(hprime_hex=f"{word(hprime):016x}", tanh_witness_hex=f"{word(t):016x}")
        if not hprime > 0:
            raise ArithmeticError("nonpositive accepted-root slope")
        multiplier, = owner._call(row, "division", (seed, hprime),
                                 (seed/hprime,), "direct-cotangent-over-hprime")
        mean, scale, ell = saved.mean, saved.scale, saved.ell
        minus = saved.scale_minus_one
        weights = tuple(pi*(1.0-node.beta*(yi-mean)/scale) for pi, yi in zip(p, y))
        if any(v < 0 or not math.isfinite(v) for v in weights):
            raise ArithmeticError("invalid complete-law monotonicity weights")
        law_numerators = tuple(yi-node.beta*(yi-mean)**2/(2.0*scale) for yi in y)
        law_mean = math.fsum(pi*bi for pi, bi in zip(p, law_numerators))
        delta_numerator = (-node.rho*value-node.lam*ell
                           -node.beta*minus**2/(2.0*scale))
        scale_calls = 0

        def scale7(common, items, label):
            nonlocal scale_calls
            if not 1 <= len(items) <= 7:
                raise ValueError("one to seven ordered channels required")
            padded = tuple(items)+(0.0,)*(7-len(items))
            expected = tuple(common*item for item in padded)
            output = owner._call(row, "scale7", (common,)+padded, expected, label)
            scale_calls += 1
            return output[:len(items)]

        def scale_vector(common, items, label):
            output = []
            for start in range(0, len(items), 7):
                output.extend(scale7(common, items[start:start+7], label+":"+str(start)))
            return tuple(output)

        continuations = scale_vector(multiplier, weights, "continuation")
        law_tangent = scale_vector(multiplier, law_numerators, "law-tangent")
        multiplied_p = scale_vector(multiplier, p, "logits-first-product")
        logits = tuple(scale7(mp, (bi-law_mean,), "logits-second-product:"+str(i))[0]
                       for i, (mp, bi) in enumerate(zip(multiplied_p, law_numerators)))
        delta_partial, = scale7(multiplier, (delta_numerator,), "delta-direct")
        negative_multiplier_delta, = scale7(-multiplier, (node.delta,), "negative-multiplier-delta")
        rho_partial, lam_partial, beta_partial = scale7(
            negative_multiplier_delta, (value, ell, minus), "rho-lambda-beta")
        if scale_calls != scale_call_bound(count):
            raise AssertionError("fixed scale7 inventory changed")
        partials = {"continuations": continuations, "probability_tangent": law_tangent,
                    "probability_logits": logits, "additive_reward": multiplier,
                    "delta": delta_partial, "rho": rho_partial,
                    "lambda": lam_partial, "beta": beta_partial}
        row["partial_words"] = {name: hex_words(v if type(v) is tuple else (v,))
                                for name, v in partials.items()}
        row["ordered_scale7_calls"] = scale_calls
        row["law_gradient_exposed"] = tape._context.law_role == "known_conditional_law"
        row["pullback_id"] = digest("ndu.node.actual-pullback.v1", {
            "forward_id": tape.forward_id, "seed": row["seed_hex"],
            "hprime": row["hprime_hex"], "tanh": row["tanh_witness_hex"],
            "partials": row["partial_words"], "native_receipts": [s["receipt"] for s in row["steps"]]})
        exposed = dict(partials)
        if not row["law_gradient_exposed"]:
            exposed["probability_tangent"] = None
            exposed["probability_logits"] = None
        result = {"forward_id": tape.forward_id, "pullback_id": row["pullback_id"],
                  "partials": exposed, "law_gradient_exposed": row["law_gradient_exposed"],
                  "observed": {"law_mass": saved.mass, "mean": mean,
                               "variance": saved.variance, "scale": scale,
                               "root_residual": saved.residual, "root_slope": hprime,
                               "weight_mass": math.fsum(weights)},
                  "same_forward_content_binding": True,
                  "scope": "host moments/transcendentals/loop; HIA residual/slope/division/products",
                  "numerical_error_certificate": False,
                  "upstream_model_training_or_environment_admission": False}
    row["published"] = True
    return result
