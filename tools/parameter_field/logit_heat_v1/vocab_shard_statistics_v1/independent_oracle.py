"""Independent full-column Decimal oracle; does not import production core.

KL is evaluated directly from full normalized probabilities, rather than via the
production log-normalizer / expected-delta identity.
"""
from decimal import Decimal, localcontext
import struct


def reference(parent_bytes, candidate_bytes, dtype, rows, vocabulary, labels):
    code = "f" if dtype == "<f4" else "d"
    count = rows * vocabulary
    parent = struct.unpack("<" + str(count) + code, parent_bytes)
    candidate = struct.unpack("<" + str(count) + code, candidate_bytes)
    output = []
    with localcontext() as context:
        context.prec = 100
        for index in range(rows):
            a = [Decimal.from_float(float(x)) for x in parent[index*vocabulary:(index+1)*vocabulary]]
            b = [Decimal.from_float(float(x)) for x in candidate[index*vocabulary:(index+1)*vocabulary]]
            ma, mb = max(a), max(b)
            ea, eb = [(x-ma).exp() for x in a], [(x-mb).exp() for x in b]
            za, zb = sum(ea, Decimal(0)), sum(eb, Decimal(0))
            p, q = [x/za for x in ea], [x/zb for x in eb]
            delta = [y-x for x, y in zip(a, b)]
            expected = sum((weight*change for weight, change in zip(p, delta)), Decimal(0))
            kl = sum((pi*(pi.ln()-qi.ln()) for pi, qi in zip(p, q)), Decimal(0))
            item = {
                "parent_logz": ma+za.ln(), "candidate_logz": mb+zb.ln(),
                "parent_argmax": a.index(max(a)), "candidate_argmax": b.index(max(b)),
                "parent_expected_delta": expected, "kl_parent_candidate": kl,
            }
            if labels is not None:
                label = labels[index]
                rival_a = max(value for token, value in enumerate(a) if token != label)
                rival_b = max(value for token, value in enumerate(b) if token != label)
                nll_a, nll_b = -p[label].ln(), -q[label].ln()
                item.update(
                    label=label, parent_label_logit=a[label], candidate_label_logit=b[label],
                    parent_nll=nll_a, candidate_nll=nll_b, label_delta=delta[label],
                    direction_at_zero=expected-delta[label], nll_change=nll_b-nll_a,
                    parent_rival_logit=rival_a, candidate_rival_logit=rival_b,
                    parent_rival_token=next(i for i, value in enumerate(a) if i != label and value == rival_a),
                    candidate_rival_token=next(i for i, value in enumerate(b) if i != label and value == rival_b),
                    parent_target_margin=a[label]-rival_a, candidate_target_margin=b[label]-rival_b,
                )
            output.append(item)
    return output


def compare(merged_rows, expected, absolute_tolerance):
    tolerance = Decimal(absolute_tolerance)
    maximum = Decimal(0)
    comparisons = 0
    exact_fields = {"parent_argmax", "candidate_argmax", "label",
                    "parent_rival_token", "candidate_rival_token"}
    with localcontext() as context:
        context.prec = 100
        for actual, truth in zip(merged_rows, expected):
            for key, value in truth.items():
                comparisons += 1
                if key in exact_fields:
                    if actual[key] != value:
                        raise AssertionError((key, actual[key], value))
                    continue
                error = abs(Decimal.from_float(float(actual[key])) - value)
                maximum = max(maximum, error)
                if error > tolerance:
                    raise AssertionError((key, str(error), str(tolerance)))
    if len(merged_rows) != len(expected):
        raise AssertionError("oracle row count")
    return {"comparisons": comparisons, "maximum_absolute_error": str(maximum),
            "absolute_tolerance": str(tolerance), "decimal_precision": 100,
            "oracle": "full-column probabilities and direct sum p*log(p/q), no shard statistics"}
