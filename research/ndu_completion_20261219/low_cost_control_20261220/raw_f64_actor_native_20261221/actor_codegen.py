"""Diagnostic and retained-profile raw-F64 actor Core; no loading or execution."""
import hashlib
import json

from core_templates import (ARMS, INPUT_BYTES, Ops, SCALES, WIDTH, block,
                            function, require, ret, validation_blocks)
from rne_codegen import convert_vector, rne_function

DIAGNOSTIC_EXPORT = "ndu_raw_f64_quantize96"
ACTOR_EXPORT = "ndu_raw_f64_actor96x3"
PREPARED_MANIFEST_SHA = "2f55ad79e5ee1e7c11560d33c258198a2874728923061e29775c745928b20aba"
ACCUMULATOR_LIMIT = (1 << 62) - 1


def retained_profile(raw, prepared_manifest_raw):
    """Bind the entire old prepared file, including scale, errors, and thresholds."""
    require(type(raw) is bytes and type(prepared_manifest_raw) is bytes, "Exact source bytes required")
    require(hashlib.sha256(prepared_manifest_raw).hexdigest() == PREPARED_MANIFEST_SHA,
            "Not the fixed 18-profile preparation manifest")
    prepared, profile = json.loads(prepared_manifest_raw), json.loads(raw)
    require(prepared["schema"] == "hepta.quantized-actor.profiles.v1" and prepared["passed"] is True,
            "Prepared profiles did not pass")
    require(profile["schema"] == "hepta.quantized-actor.profile.v1", "Profile schema")
    identity = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    require(prepared["profiles"].get(profile["actor_id"] + ".json") == identity, "Retained profile identity")
    family, seed, arm = profile["actor_id"].split("_")
    require(family in ("raw", "pre") and seed in ("1103", "2207", "3301")
            and arm in ARMS and profile["arm"] == arm, "Retained profile identifier")
    scale, weight_scale = profile["input_exponent"], profile["weight_exponent"]
    require(type(scale) is int and scale in SCALES and type(weight_scale) is int
            and 0 <= weight_scale <= 30, "Fixed retained scales")
    require(type(profile["score_denominator"]) is int
            and profile["score_denominator"] == 1 << (scale + weight_scale), "Common score scale")
    require(profile["remaining_fast_domain"] == [-1024, 1024]
            and profile["accumulator_limit"] == ACCUMULATOR_LIMIT, "Fixed arithmetic domain")
    upper = [1] * WIDTH
    upper[92] = 1024
    if arm != "confidence":
        upper[93:] = [0] * 3
    if arm == "blind":
        upper[:90] = [0] * 90
    limits = [value * (1 << scale) for value in upper]
    require(profile["input_abs_limits"] == limits, "Raw field domain and integer box disagree")
    weight, bias = profile["integer_weight"], profile["integer_bias"]
    require(len(weight) == WIDTH and all(len(row) == 3 for row in weight) and len(bias) == 3,
            "Expected signed 96 by 3 actor")
    require(all(type(v) is int and -(1 << 63) <= v < (1 << 63)
                for v in [*bias, *[v for row in weight for v in row]]), "Signed coefficients")
    bounds = [abs(bias[j]) + sum(limits[i] * abs(weight[i][j]) for i in range(WIDTH)) for j in range(3)]
    require(bounds == profile["accumulator_abs_bounds"] and max(bounds) <= ACCUMULATOR_LIMIT,
            "Every checked product and prefix must fit the retained bound")
    thresholds = profile["strict_gap_thresholds"]
    require(len(thresholds) == 3 and all(len(row) == 3 for row in thresholds)
            and all(type(v) is int and v >= 1 for row in thresholds for v in row),
            "Retained strict action thresholds")
    return profile, identity["sha256"]


def _document(arm, scale, name, module, ops, output_bytes):
    blocks = validation_blocks(arm, output_bytes)
    success = ops.constant("u32", 0)
    blocks.append(block("compute", [("cs", "readbuf"), ("cd", "mutbuf")], ops.ops, ret(success)))
    entry = function(name, [("source", "readbuf"), ("destination", "mutbuf")],
                     ["u32"], ["read", "write", "trap"], blocks)
    return dict(schema="hepta.hia.program.v9", module=module,
                functions=[rne_function(scale), entry])


def diagnostic_program(arm, scale):
    require(arm in ARMS and type(scale) is int and scale in SCALES, "Diagnostic arm/scale")
    ops = Ops("q")
    integers = convert_vector(ops, "cs", scale)
    for index, value in enumerate(integers):
        ops.store("cd", index, value)
    return _document(arm, scale, DIAGNOSTIC_EXPORT,
                     "ndu_raw_quantize96_" + arm + "_s" + str(scale), ops, INPUT_BYTES)


def actor_program(profile_raw, prepared_manifest_raw):
    profile, profile_sha = retained_profile(profile_raw, prepared_manifest_raw)
    ops = Ops("q")
    integers = convert_vector(ops, "cs", profile["input_exponent"])
    answers = []
    for j in range(3):
        total = ops.constant("i64", profile["integer_bias"][j])
        for i in range(WIDTH):
            coefficient = ops.constant("i64", profile["integer_weight"][i][j])
            product = ops.emit("int.mul.checked", [integers[i], coefficient], "i64")
            total = ops.emit("int.add.checked", [total, product], "i64")
        answers.append(total)
    for j, value in enumerate(answers):
        ops.store("cd", j, value)
    return _document(profile["arm"], profile["input_exponent"], ACTOR_EXPORT,
                     "ndu_raw_f64_actor_" + profile_sha, ops, 24)


def foreign_exports(kind):
    require(kind in ("diagnostic", "actor"), "Unknown raw-F64 entry kind")
    name = DIAGNOSTIC_EXPORT if kind == "diagnostic" else ACTOR_EXPORT
    return ((name, INPUT_BYTES),)
