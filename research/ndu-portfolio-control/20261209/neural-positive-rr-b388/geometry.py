"""Pre-draw all owned auxiliary shapes before any encoder or generator call."""

import random

from admission import require
from plan import identity, seed
from rr.positive_rr import draw_shape, validate_shape


def shape_for(p, declared, namespace):
    mode = declared["shape_mode"]

    def coin(address, trial, probability):
        if mode != "registered_auxiliary_law":
            outcome = mode == "forced_maximum"
            require(mode in ("forced_one", "forced_maximum"), "Unknown control geometry")
            return outcome, {"control": mode, "scientific_random_draw": False}
        value = seed(namespace, declared["mask"], "shape", (*address, trial))
        generator = random.Random(value)
        before = identity(generator.getstate())
        integer = generator.randrange(probability.denominator)
        after = identity(generator.getstate())
        return integer < probability.numerator, {
            "seed": value, "owned_generator": "Python random.Random MT19937 randrange with rejection",
            "denominator": probability.denominator, "numerator": probability.numerator,
            "sampled_integer": integer, "state_before_sha256": before, "state_after_sha256": after,
            "generator_parameter_or_output_access": False}

    shape = draw_shape(p, coin)
    counts = validate_shape(shape, p)
    return {"namespace": namespace, "mode": mode, "shape": shape, "counts": counts,
            "shape_sha256": identity(shape)}


def predraw(p, rows):
    return [{"case_id": row["case_id"], "role": row["role"], "mask": row["mask"],
             "roots": [shape_for(p, row, namespace) for namespace in row["root_namespaces"]]}
            for row in rows]


def realized_counts(shapes):
    roots = [root for case in shapes for root in case["roots"]]
    parity_references = sum(row["role"] == "PARITY" for row in shapes)
    outputs = sum(row["counts"]["leaf_callbacks"] for row in roots) + parity_references
    cores = sum(row["counts"]["core_callbacks"] for row in roots) + 3 * parity_references
    encoders = len(shapes) + parity_references
    differentiated = sum(row["role"] != "PARITY" for row in shapes)
    return {"RR_candidate_roots": len(roots), "original_whole_path_references": parity_references,
            "encode": encoders, "shared": cores, "stop": outputs, "decoder": outputs,
            "emission": outputs, "delivery": outputs, "target_readback": differentiated,
            "autograd": 3 * differentiated, "optimizer_step": 0, "media_files": 4 * outputs,
            "actual_tariff_credits": 10 * encoders + 40 * cores + 55 * outputs,
            "auxiliary_coin_records": sum(row["counts"]["auxiliary_coin_draws"] for row in roots),
            "primary_owned_auxiliary_coin_draws": sum(root["counts"]["auxiliary_coin_draws"]
                for row in shapes if row["role"] == "PRIMARY" for root in row["roots"])}
