"""Retained NumPy evidence is read, never executed as an online policy or model."""
import math
import struct
from floor400_io import PROFILE, npy_words

TOLERANCE = 1e-10


def values(words):
    if any(type(x) is not int or not 0 <= x < 2**64 for x in words):
        raise ValueError("invalid F64 word framing")
    return struct.unpack("<" + "d" * len(words), struct.pack("<" + "Q" * len(words), *words))


def compare_words(actual, expected, stats):
    actual = values(actual)
    expected = struct.unpack("<" + "d" * (len(expected) // 8), expected)
    if len(actual) != len(expected):
        raise AssertionError("array length differs")
    for a, b in zip(actual, expected):
        if not math.isfinite(a) or not math.isfinite(b):
            raise AssertionError("nonfinite compared coordinate")
        scaled = abs(a-b) / max(1., abs(a), abs(b))
        stats["coordinates"] += 1
        stats["maximum_scaled_error"] = max(stats["maximum_scaled_error"], scaled)
        if scaled > TOLERANCE:
            raise AssertionError("retained physical coordinate exceeds frozen tolerance")


def check_positive(row, records, receipt, reference, old, request):
    case = row["old_case"]
    result = [r for r in records if r.get("kind") == "complete"]
    if (receipt["exit_code"] != 0 or len(result) != 1
            or any(r.get("kind") == "failure" for r in records)):
        raise AssertionError("positive physical request failed")
    result = result[0]
    depth, context, number = len(case["path"]), case["context"], case["case_index"]
    visits = result["visits"]
    if (result["profile"] != PROFILE or len(visits) != depth+1
            or receipt["actual_native_started"] != depth+1
            or receipt["actual_native_completed"] != depth+1
            or result["committed_ticks"] != 16*depth
            or result["charged_units"] != 4+18*depth or result["remaining_units"] != 36-18*depth
            or result["inner_base_units"] != 3+16*depth
            or result["legacy_actor_calls"] != 0 or result["learned_policy"] or result["target_law_consumed"]):
        raise AssertionError("native ownership, actual calls or distinct cap40 fee differs")
    counts = result["calls"]
    for key, count in (("initialization", 1), ("ticks", 16*depth), ("paired_head", 1),
                       ("controller_reply", depth+1), ("innovation", depth)):
        if counts[key] != {"attempted": count, "completed": count}:
            raise AssertionError("actual Rust call ledger differs: " + key)
    if counts["attempted_units"] != 4+18*depth or counts["completed_units"] != 4+18*depth:
        raise AssertionError("complete paid ledger differs")
    if (result["initial_state_words"] != visits[0]["challenge"]["state_words"]
            or result["state_words"] != visits[-1]["challenge"]["state_words"]):
        raise AssertionError("same-carry initial/final word identity differs")
    stats = {"coordinates": 0, "maximum_scaled_error": 0.0, "minimum_innovation_cdf_margin": 1.0}
    mass = 1.
    for generation, visit in enumerate(visits):
        c = visit["challenge"]
        if (not visit["reply_accepted"] or not visit["quote_reconciled"]
                or c["generation"] != generation or c["pre_controller_remaining"] != 39-18*generation
                or c["input_code"] != case["native_input_codes"][generation]
                or visit["returned_word"] != case["native_expected_words"][generation]):
            raise AssertionError("actual HIA quote and committed Rust action differ")
        raw = npy_words(reference.read(f"c{context}_r{number}_g{generation}_state.npy"), (1, 400))
        compare_words(c["state_words"], raw, stats)
        if generation < 2:
            mass /= 16
        if generation < depth:
            action, sign = case["path"][generation]
            plus = visit["probability_plus"]
            prior_plus = old["actual_visits"][generation]["actual_probability_plus"]
            uniform = case["result_uniforms"][generation]
            margin = abs(uniform - (1-plus))
            if (visit["action"] != action or visit["sign"] != sign
                    or not 1/16 <= plus <= 15/16 or abs(plus-prior_plus) > TOLERANCE
                    or margin <= 1e-6 or ((uniform < 1-plus) != (sign == -1))):
                raise AssertionError("selected innovation law or robust midpoint branch differs")
            stats["minimum_innovation_cdf_margin"] = min(stats["minimum_innovation_cdf_margin"], margin)
            mass *= plus if sign == 1 else 1-plus
        elif visit["action"] != 0 or visit["sign"] is not None or visit["probability_plus"] is not None:
            raise AssertionError("terminal branch executed a future innovation")
    raw = npy_words(reference.read(f"c{context}_r{number}_outputs.npy"), (1, 42))
    compare_words(result["logit_words"], raw, stats)
    # New paired decoding is checked from the retained logits; no old model runs.
    logits = struct.unpack("<42d", raw)
    maximum = max(logits[:10])
    unnormalized = [math.exp(x-maximum) for x in logits[:10]]
    normalizer = sum(unnormalized)
    probabilities = [x/normalizer for x in unnormalized]
    if (len(result["token_probability_words"]) != 10
            or max(abs(a-b) for a, b in zip(values(result["token_probability_words"]), probabilities)) > TOLERANCE):
        raise AssertionError("paired token probability differs")
    cumulative, token = 0., 9
    for index, probability in enumerate(probabilities):
        cumulative += probability
        if .375 < cumulative:
            token = index
            break
    if result["sampled_token"] != token:
        raise AssertionError("paired token sampling differs")
    image = list(struct.unpack("<64d", request[112:624]))
    missing = 0
    for index in range(64):
        if (index//8 + index%8) % 2:
            logit = logits[10+missing]
            e = math.exp(-abs(logit))
            image[index] = 1/(1+e) if logit >= 0 else e/(1+e)
            missing += 1
    if (len(result["image_words"]) != 64
            or max(abs(a-b) for a, b in zip(values(result["image_words"]), image)) > TOLERANCE
            or result["image_u8"] != [round(255*x) for x in image]):
        raise AssertionError("paired decoded image differs")
    if abs(mass-case["expected_mass"]) > 2e-10:
        raise AssertionError("complete consumed-prefix path mass differs")
    stats.update(name=row["name"], context=context, case_index=number, depth=depth,
                 mass=mass, work=4+18*depth, actual_native_calls=depth+1, passed=True)
    return stats


def check_negative(row, records, receipt):
    name = row["name"].removeprefix("negative_")
    expected = {"cap38": (0, 0, 0), "uniform_nan": (0, 0, 0), "cross_model": (0, 0, 0),
                "unknown_context": (2, 0, 0), "invalid_return": (2, 1, 0),
                "stale_reply": (20, 2, 16), "transport_eof": (2, 0, 0), "wrong_artifact": (2, 1, 0)}
    work, native, ticks = expected[name]
    if (receipt["exit_code"] == 0 or receipt["actual_native_started"] != native
            or receipt["actual_native_completed"] != native
            or any(r.get("kind") == "complete" for r in records)):
        raise AssertionError("negative case did not fail with the frozen native prefix")
    failures = [r for r in records if r.get("kind") == "failure"]
    if name in ("cap38", "uniform_nan"):
        if records or failures:
            raise AssertionError("decode rejection reached initialized execution")
    else:
        if len(failures) != 1:
            raise AssertionError("missing original structured failure prefix")
        failure = failures[0]
        if failure["calls"]["attempted_units"] != work or failure["committed_ticks"] != ticks:
            raise AssertionError("failed physical attempt lost cost or committed state")
        expected_calls = {"initialization": int(work > 0), "ticks": ticks, "paired_head": 0,
                          "innovation": int(name == "stale_reply"),
                          "controller_reply": 2 if name == "stale_reply" else int(work > 0)}
        for key, count in expected_calls.items():
            if failure["calls"][key]["attempted"] != count:
                raise AssertionError("negative case entered unexpected physical work: " + key)
        if work and len(failure["last_committed_state_words"]) != 400:
            raise AssertionError("failed physical prefix lost its full carry")
    return {"name": row["name"], "passed": True, "work": work, "actual_native_calls": native,
            "committed_ticks": ticks, "native_execution_failure_claim": False}
