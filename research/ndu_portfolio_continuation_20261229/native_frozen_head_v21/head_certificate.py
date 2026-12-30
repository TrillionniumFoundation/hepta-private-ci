"""One fixed real target, one stored native head update, and exact endpoint bounds."""
from fractions import Fraction as F
from head_math import (BETA, affine, lift_bits, moments, round_binary64,
                       multiply_bits, add_bits)
from head_contract import model_words, require_head_only, require_same_features

PAYOFF = (F(0), F(-1, 2), F(-1, 2), F(-1))
WEIGHT = F(1, 6)
ALPHA_BITS = "3f80000000000000"
LIPSCHITZ = F(17, 64)


def base_gradient(raw_model, records, work):
    words = model_words(raw_model)
    head = [lift_bits(w) for w in words[76:]]
    lower, upper, cases = [F(0)]*90, [F(0)]*90, []
    for record in records:
        features = [lift_bits(w) for w in record["features_bits"]]
        logits = affine(head, features)
        m = moments(logits, PAYOFF, True, work)
        rlo, rhi = m["inverse_root_interval"]
        for k in range(90):
            out, factor = (k % 10, features[k//10]) if k < 80 else (k-80, F(1))
            a = factor*m["mu_logit_gradient"][out]
            b = -BETA*factor*m["variance_logit_gradient"][out]/2
            lower[k] += WEIGHT*(a+min(b*rlo, b*rhi))
            upper[k] += WEIGHT*(a+max(b*rlo, b*rhi))
        cases.append({"case_id": record["case_id"], "features": features,
                      "affine_logits": logits, "moments": m,
                      "cfeat": 1+sum(f*f for f in features)})
    if len(cases) != 6 or any(a > b for a, b in zip(lower, upper)):
        raise ArithmeticError("six-input gradient intervals")
    return {"cases": cases, "gradient_lower": lower, "gradient_upper": upper,
            "ghat": [(a+b)/2 for a, b in zip(lower, upper)],
            "e": [(b-a)/2 for a, b in zip(lower, upper)],
            "L": F(1173, 256)*max(c["cfeat"] for c in cases),
            "L_weighted_alternative": F(1173, 256)*WEIGHT*sum(c["cfeat"] for c in cases)}


def propose_model(raw_model, baseline):
    words = model_words(raw_model)
    output, operations = list(words), []
    if lift_bits(ALPHA_BITS) != F(1, 128):
        raise ArithmeticError("fixed alpha")
    for k, g in enumerate(baseline["ghat"]):
        g64 = round_binary64(g)
        step = multiply_bits(g64, ALPHA_BITS)
        new = add_bits(words[76+k], step)
        output[76+k] = new
        operations.append({"coordinate": k, "native_index": 76+k,
                           "old_bits": words[76+k], "g64_bits": g64,
                           "alpha_bits": ALPHA_BITS, "step_bits": step, "new_bits": new})
    after = raw_model[:198]+b"".join(int(w, 16).to_bytes(8, "little") for w in output)
    require_head_only(raw_model, after)
    if len(operations) != 90:
        raise ArithmeticError("ninety update coordinates")
    return after, operations


def certify(before_model, after_model, before, after, baseline, work):
    require_head_only(before_model, after_model)
    require_same_features(before, after)
    p0 = [lift_bits(w) for w in model_words(before_model)[76:]]
    p1 = [lift_bits(w) for w in model_words(after_model)[76:]]
    delta = [new-old for old, new in zip(p0, p1)]
    dot = sum(g*d for g, d in zip(baseline["ghat"], delta))
    error = sum(e*abs(d) for e, d in zip(baseline["e"], delta))
    norm2 = sum(d*d for d in delta)
    quadratic = baseline["L"]*norm2/2
    B_head = dot-error-quadratic
    rows, epsilon_total = [], F(0)
    native_low = native_high = F(0)
    ideal_low = ideal_high = F(0)
    for old, new, base in zip(before, after, baseline["cases"]):
        f = base["features"]
        l0, l1 = base["affine_logits"], affine(p1, f)
        native0 = [lift_bits(w) for w in old["logits_bits"]]
        native1 = [lift_bits(w) for w in new["logits_bits"]]
        e0, e1 = [a-b for a, b in zip(native0, l0)], [a-b for a, b in zip(native1, l1)]
        total = sum(abs(x) for x in e0+e1)
        epsilon_total += WEIGHT*total
        m0 = base["moments"]
        m1 = moments(l1, PAYOFF, False, work)
        n0 = moments(native0, PAYOFF, False, work)
        n1 = moments(native1, PAYOFF, False, work)
        native_low += WEIGHT*(n1["risk_interval"][0]-n0["risk_interval"][1])
        native_high += WEIGHT*(n1["risk_interval"][1]-n0["risk_interval"][0])
        ideal_low += WEIGHT*(m1["risk_interval"][0]-m0["risk_interval"][1])
        ideal_high += WEIGHT*(m1["risk_interval"][1]-m0["risk_interval"][0])
        for exact, observed, eps in ((m0, n0, e0), (m1, n1, e1)):
            penalty = LIPSCHITZ*sum(abs(x) for x in eps)
            if (observed["risk_interval"][0]-exact["risk_interval"][1] > penalty
                    or exact["risk_interval"][0]-observed["risk_interval"][1] > penalty):
                raise ArithmeticError("point interval contradicts endpoint Lipschitz bound")
        rows.append({"case_id": old["case_id"], "affine_logits_after": l1,
                     "native_logits_before": native0, "native_logits_after": native1,
                     "epsilon_before": e0, "epsilon_after": e1,
                     "endpoint_l1_sum": total, "ideal_after": m1,
                     "native_before": n0, "native_after": n1})
    rounding_penalty = LIPSCHITZ*epsilon_total
    B_native = B_head-rounding_penalty
    if native_high < B_native or ideal_high < B_head:
        raise ArithmeticError("direct interval contradicts S23 lower bound")
    if work != {"integer_root_brackets": 24, "joint_law_evaluations": 24,
                "analytic_gradient_laws": 6}:
        raise ArithmeticError("fixed analytic work menu changed")
    return {"schema": "hepta.native_head.endpoint_certificate.v1",
            "status": "CERTIFIED_POSITIVE_FIXED_HEAD" if B_native > 0 else "NO_POSITIVE_CERTIFICATE",
            "actual_delta": delta, "delta_squared_norm": norm2,
            "gradient_dot_actual_delta": dot, "gradient_error_penalty": error,
            "L": baseline["L"], "quadratic_penalty": quadratic,
            "B_head": B_head, "mean_endpoint_l1_sum": epsilon_total,
            "logit_lipschitz": LIPSCHITZ, "rounding_penalty": rounding_penalty,
            "B_native": B_native, "extra_postprocess_error_assumed": F(0),
            "native_direct_gain_interval": [native_low, native_high],
            "ideal_direct_gain_interval": [ideal_low, ideal_high],
            "direct_interval_certifies_positive": native_low > 0,
            "cases": rows, "analytic_work": dict(work),
            "objective": "six-input mean conditional NDU on exact-real lifted native logits",
            "payoff": list(PAYOFF), "beta": BETA, "delta": F(1),
            "scope": "one shared trained_raw native head; frozen captured features; authored labels",
            "full_body_or_encoder_training_claim": False,
            "semantic_holdout_claim": False, "normal_provider_status": "not_observed_by_candidate"}
