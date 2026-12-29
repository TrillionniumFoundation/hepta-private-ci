"""One bounded, saved-data-only analysis. Never import a model or candidate."""
import time
START = time.monotonic()
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import struct
import sys
from decimal import Decimal, localcontext
from fractions import Fraction

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output_v1"
MAX_SECONDS = 60
MAX_BYTES = 8 * 1024 * 1024
MAX_OPS = 250000
MAX_BITS = 8192
ZERO = Fraction(0)
ONE = Fraction(1)
STATE = {"schema": "ndu.shared-encoder.saved-gradient-postprocess.result.v1",
         "complete": False, "first_error": None, "late_errors": [],
         "checks": [], "steps": [], "pairs": [], "final_rankings": [],
         "active_step": None,
         "input_before": None, "input_after": None, "source_before": [],
         "source_after": [], "read_bytes": 0, "written_bytes": 0,
         "fraction_operations": 0, "fraction_constructions": 0,
         "max_integer_bits": 0,
         "new_scientific_calls": {"forward": 0, "backward": 0, "solver": 0,
                                  "FD": 0, "model_import": 0, "training": 0, "H": 0},
         "scope": "exact arithmetic on saved binary64, not exact model derivatives",
         "sqrt_scope": "60-digit Decimal display only, not a certified interval"}


def checkpoint():
    if time.monotonic() - START >= MAX_SECONDS:
        raise TimeoutError("fixed local postprocess deadline")
    if STATE["fraction_operations"] > MAX_OPS:
        raise ValueError("fixed rational operation cap")


def error_row(error):
    return {"type": type(error).__name__, "message": str(error)}


def check(label, passed):
    STATE["checks"].append({"label": label, "passed": bool(passed)})
    if not passed:
        raise AssertionError(label)


def bounded(value):
    bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
    STATE["max_integer_bits"] = max(STATE["max_integer_bits"], bits)
    if bits > MAX_BITS:
        raise ValueError("rational integer bit cap")
    return value


def frac(value):
    if type(value) is not float or not math.isfinite(value):
        raise ValueError("original finite binary64 scalar required")
    STATE["fraction_constructions"] += 1
    return bounded(Fraction(*value.as_integer_ratio()))


def op(kind, left, right):
    checkpoint()
    STATE["fraction_operations"] += 1
    if kind == "+":
        return bounded(left + right)
    if kind == "-":
        return bounded(left - right)
    if kind == "*":
        return bounded(left * right)
    if kind == "/":
        if not right:
            raise ZeroDivisionError("undefined exact metric denominator")
        return bounded(left / right)
    raise ValueError("closed arithmetic operation")


def neg(value):
    return op("-", ZERO, value)


def dot(left, right):
    if len(left) != len(right):
        raise ValueError("same vector dimension")
    value = ZERO
    for a, b in zip(left, right):
        value = op("+", value, op("*", a, b))
    return value


def wire(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def decimal(value):
    return Decimal(value.numerator) / Decimal(value.denominator)


def display(value):
    with localcontext() as ctx:
        ctx.prec = 60
        return str(decimal(value))


def sqrt_display(value):
    if value < 0:
        raise ValueError("nonnegative squared norm required")
    with localcontext() as ctx:
        ctx.prec = 60
        return str(decimal(value).sqrt())


def cosine(value, norm_a2, norm_b2):
    if norm_a2 == 0 or norm_b2 == 0:
        return {"value": None, "reason": "zero saved vector; angle undefined"}
    with localcontext() as ctx:
        ctx.prec = 60
        answer = decimal(value) / (decimal(norm_a2) * decimal(norm_b2)).sqrt()
    return {"value": str(answer), "scope": STATE["sqrt_scope"]}


def vector_words(values):
    if len(values) != 80 or any(type(v) is not float or not math.isfinite(v) for v in values):
        raise ValueError("exact finite 80-coordinate saved vector required")
    return struct.pack("<80d", *values)


def vector_pin(values):
    raw = vector_words(values)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def f64word(value):
    return struct.pack("<d", value).hex()


def metadata(value):
    return [str(v) for v in (value.st_dev, value.st_ino, value.st_mode,
            value.st_uid, value.st_gid, value.st_nlink, value.st_size,
            value.st_mtime_ns, value.st_ctime_ns)]


def read(path, expected=None):
    checkpoint()
    before = path.stat()
    if STATE["read_bytes"] + before.st_size > MAX_BYTES:
        raise ValueError("local postprocess read cap")
    raw = path.read_bytes()
    STATE["read_bytes"] += len(raw)
    after = path.stat()
    if metadata(before) != metadata(after) or len(raw) != before.st_size:
        raise ValueError("input changed during read")
    pin = {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
           "metadata_decimal": metadata(after)}
    if expected is not None and any(pin[k] != expected[k] for k in ("bytes", "sha256")):
        raise ValueError("frozen input pin mismatch: " + str(path))
    return raw, pin


def dumps(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def write(name, value, append=False):
    raw = dumps(value)
    if STATE["written_bytes"] + len(raw) > MAX_BYTES:
        raise ValueError("local postprocess output cap")
    flags = os.O_WRONLY | os.O_CLOEXEC | os.O_NOFOLLOW
    flags |= os.O_APPEND if append else os.O_CREAT | os.O_EXCL
    fd = os.open(OUT / name, flags, 0o600)
    primary = None
    try:
        at = 0
        while at < len(raw):
            size = os.write(fd, raw[at:])
            if size <= 0:
                raise OSError("short local evidence write")
            at += size
            STATE["written_bytes"] += size
        os.fsync(fd)
    except BaseException as error:
        primary = error
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if primary is None:
                primary = error
            else:
                STATE["late_errors"].append({"where": "close:" + name, **error_row(error)})
    if primary is not None:
        raise primary
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def strict_load(raw):
    def unique(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise ValueError("duplicate JSON key")
            out[key] = value
        return out
    def nonfinite(value):
        raise ValueError("nonfinite JSON token: " + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=nonfinite)


def audit_step(exp_index, arm_index, step, arm, config, next_mean):
    label = f"s{step['seed']}:{arm['arm']}:{step['step']}"
    STATE["active_step"] = {"seed": step["seed"], "arm": arm["arm"], "step": step["step"],
                            "source_pointer": f"/experiment/{exp_index}/arms/{arm_index}/steps/{step['step']}"}
    vectors = {k: step[k] for k in ("parameters_before", "parameters_after",
                                  "unclipped_loss_gradient", "clipped_loss_gradient")}
    pins = {k: vector_pin(v) for k, v in vectors.items()}
    before, after, loss, clipped = ([frac(v) for v in vectors[k]] for k in vectors)
    delta = [op("-", a, b) for a, b in zip(after, before)]
    ascent = [neg(g) for g in loss]
    eta, factor = Fraction(*config["learning_rate"]), frac(step["clip_factor"])
    saved_norm = frac(step["unclipped_gradient_norm"])
    check(label + ":clip-domain", ZERO < factor <= ONE and saved_norm >= 0)
    expected_factor = 1.0 if saved_norm <= ONE else float(op("/", ONE, saved_norm))
    check(label + ":recorded-clip-rule", f64word(expected_factor) == f64word(step["clip_factor"]))
    check(label + ":complete-gradient-presence", [v["name"] for v in step["gradient_presence"]]
          == [v[0] for v in config["parameter_groups"]] and all(v["present"] for v in step["gradient_presence"]))
    clipping_residual, update_residual = [], []
    clip_words_equal, update_words_equal = True, True
    masked = set(range(52, 80)) if arm["arm"] == "z_path_only" else (
        set(range(24, 52)) if arm["arm"] == "alpha_path_only" else set())
    for i in range(80):
        scaled = op("*", factor, loss[i])
        clipping_residual.append(op("-", clipped[i], scaled))
        expected_clipped = float(scaled) if loss[i] else vectors["unclipped_loss_gradient"][i]
        clip_words_equal &= f64word(expected_clipped) == f64word(vectors["clipped_loss_gradient"][i])
        planned = op("*", eta, clipped[i])
        update_residual.append(op("+", delta[i], planned))
        if i in masked:
            check(label + ":masked-zero:" + str(i), loss[i] == clipped[i] == 0
                  and f64word(vectors["parameters_before"][i]) == f64word(vectors["parameters_after"][i]))
        else:
            # Original eta=1/4 is a power-of-two scale. Prove its exact product
            # is representable before comparing the actual rounded addition.
            check(label + ":exact-step-scale:" + str(i), frac(float(planned)) == planned)
            target = op("-", before[i], planned)
            expected = float(target) if target else (
                vectors["parameters_before"][i] - 0.25 * vectors["clipped_loss_gradient"][i])
            update_words_equal &= f64word(expected) == f64word(vectors["parameters_after"][i])
    check(label + ":clip-original-80-words", clip_words_equal)
    check(label + ":update-original-unmasked-words", update_words_equal)
    raw2, clip2, delta2 = dot(loss, loss), dot(clipped, clipped), dot(delta, delta)
    linear = dot(ascent, delta)
    gain = op("-", frac(next_mean), frac(step["train_mean_before_update"]))
    result = {"seed": step["seed"], "arm": arm["arm"], "step": step["step"],
        "source_pointer": f"/experiment/{exp_index}/arms/{arm_index}/steps/{step['step']}",
        "vector_pins": pins, "clip_factor": step["clip_factor"],
        "raw_loss_gradient_norm2": wire(raw2), "raw_loss_gradient_norm_display": sqrt_display(raw2),
        "saved_gradient_norm": step["unclipped_gradient_norm"],
        "saved_norm_squared_minus_exact": wire(op("-", op("*", saved_norm, saved_norm), raw2)),
        "clipped_loss_gradient_norm2": wire(clip2), "actual_delta_norm2": wire(delta2),
        "actual_delta_norm_display": sqrt_display(delta2),
        "clip_rounding_residual_norm2": wire(dot(clipping_residual, clipping_residual)),
        "update_rounding_residual_norm2": wire(dot(update_residual, update_residual)),
        "update_rounding_residual_max_abs": wire(max(map(abs, update_residual))),
        "saved_ascent_gradient_dot_actual_delta": wire(linear),
        "saved_ascent_gradient_dot_actual_delta_display": display(linear),
        "cosine_saved_ascent_actual_delta": cosine(linear, raw2, delta2),
        "gradient_scope": ("complete stored computational gradient at this theta" if arm["arm"] == "joint"
                           else "stored incomplete/path/wrong gradient; not true full value gradient"),
        "next_saved_train_gain": wire(gain), "next_saved_train_gain_display": display(gain),
        "next_value_source": "next step's original before-value" if step["step"] < 3 else "original final train snapshot",
        "gain_minus_saved_linear_display": display(op("-", gain, linear)),
        "remainder_scope": "saved numeric diagnostic only; not a verified Taylor bound"}
    STATE["steps"].append(result)
    write("STEPS.jsonl", result, append=True)
    STATE["active_step"] = None
    return {"record": result, "before": vectors["parameters_before"], "ascent": ascent,
            "delta": delta, "norm2": raw2, "delta2": delta2}


def pair(seed, index, joint, wrong, config):
    g, h = joint["ascent"], wrong["ascent"]
    dot_gh = dot(g, h)
    same = vector_words(joint["before"]) == vector_words(wrong["before"])
    result = {"seed": seed, "step": index, "same_theta_all_80_words": same,
              "gradient_dot": wire(dot_gh), "gradient_dot_display": display(dot_gh),
              "joint_norm2": wire(joint["norm2"]), "wrong_norm2": wire(wrong["norm2"]),
              "joint_norm_display": sqrt_display(joint["norm2"]),
              "wrong_norm_display": sqrt_display(wrong["norm2"]),
              "gradient_cosine": cosine(dot_gh, joint["norm2"], wrong["norm2"]),
              "same_point_direction_claim": index == 0,
              "scope": "same theta at step0" if index == 0 else "different-theta trajectory description only"}
    if index == 0:
        check(f"s{seed}:initial-all-80-words-identical", same)
        if not joint["norm2"]:
            raise ValueError("fixed step0 reference gradient is zero")
        projection = op("/", dot_gh, joint["norm2"])
        orthogonal2 = op("-", wrong["norm2"], op("/", op("*", dot_gh, dot_gh), joint["norm2"]))
        check(f"s{seed}:exact-orthogonal-square-nonnegative", orthogonal2 >= 0)
        lj, lw = dot(g, joint["delta"]), dot(g, wrong["delta"])
        result["same_point"] = {
            "true_gradient_definition": "negative of saved joint loss gradient; numerical original, not exact-model certificate",
            "joint_gradient_dot_joint_actual_delta": wire(lj),
            "joint_gradient_dot_wrong_actual_delta": wire(lw),
            "joint_gradient_dot_joint_actual_delta_display": display(lj),
            "joint_gradient_dot_wrong_actual_delta_display": display(lw),
            "joint_actual_step_norm2": wire(joint["delta2"]),
            "wrong_actual_step_norm2": wire(wrong["delta2"]),
            "joint_actual_step_norm_display": sqrt_display(joint["delta2"]),
            "wrong_actual_step_norm_display": sqrt_display(wrong["delta2"]),
            "cosine_g_joint_delta": cosine(lj, joint["norm2"], joint["delta2"]),
            "cosine_g_wrong_delta": cosine(lw, joint["norm2"], wrong["delta2"]),
            "wrong_gradient_projection_coefficient": wire(projection),
            "wrong_gradient_orthogonal_norm2": wire(orthogonal2),
            "wrong_gradient_not_only_scalar_rescale": orthogonal2 != 0,
            "parameter_block_dot_contributions": [
                {"name": name, "start": start, "stop": stop,
                 "gradient_dot": wire(dot(g[start:stop], h[start:stop])),
                 "g_dot_joint_actual_delta": wire(dot(g[start:stop], joint["delta"][start:stop])),
                 "g_dot_wrong_actual_delta": wire(dot(g[start:stop], wrong["delta"][start:stop]))}
                for name, start, stop in config["parameter_groups"]]}
        if lj and joint["delta2"] and wrong["delta2"]:
            ratio = op("/", lw, lj)
            length2 = op("/", wrong["delta2"], joint["delta2"])
            angle_ratio2 = op("/", op("*", op("*", lw, lw), joint["delta2"]),
                                  op("*", op("*", lj, lj), wrong["delta2"]))
            check(f"s{seed}:exact-scale-direction-factorization", op("*", length2, angle_ratio2) == op("*", ratio, ratio))
            with localcontext() as ctx:
                ctx.prec = 60
                scale = decimal(length2).sqrt()
                direction = decimal(ratio) / scale
            result["same_point"]["scale_direction_decomposition"] = {
                "linear_improvement_ratio_exact": wire(ratio),
                "linear_improvement_ratio_display": display(ratio),
                "actual_length_ratio_squared": wire(length2),
                "actual_length_ratio_display": str(scale),
                "direction_cosine_ratio_squared": wire(angle_ratio2),
                "signed_direction_cosine_ratio_display": str(direction),
                "identity": "L_wrong/L_joint = length_wrong/length_joint * cos_wrong/cos_joint",
                "zero_denominator": False}
        else:
            result["same_point"]["scale_direction_decomposition"] = {"zero_denominator": True, "value": None}
    STATE["pairs"].append(result)
    write("PAIRS.jsonl", result, append=True)


def analyze(data, config):
    check("original-complete", data["complete"] is True and data["all_passed"] is True and data["first_error"] is None)
    check("original-32-updates", data["counts"]["training_updates"] == 32)
    check("exact-seed-menu", [x["seed"] for x in data["experiment"]] == config["seeds"])
    actual_source = {p["path"]: p for p in data["source_before"]["files"]}
    for pin in config["source_authority"]:
        check("actual-source-authority:" + pin["original_source_path"], all(
            actual_source[pin["original_source_path"]][key] == pin[key] for key in ("bytes", "sha256")))
    for ei, exp in enumerate(data["experiment"]):
        check(f"s{exp['seed']}:four-original-arms", [a["arm"] for a in exp["arms"]] == config["arms"])
        cached = {}
        for ai, arm in enumerate(exp["arms"]):
            check(f"s{exp['seed']}:{arm['arm']}:four-steps", len(arm["steps"]) == 4)
            cached[arm["arm"]] = []
            for index, step in enumerate(arm["steps"]):
                check(f"s{exp['seed']}:{arm['arm']}:{index}:identity", step["seed"] == exp["seed"] and step["arm"] == arm["arm"] and step["step"] == index)
                if index == 0:
                    check(f"s{exp['seed']}:{arm['arm']}:initial-checkpoint", vector_pin(step["parameters_before"]) == {k:exp["initial_checkpoint"]["parameters"][k] for k in ("bytes", "sha256")})
                else:
                    check(f"s{exp['seed']}:{arm['arm']}:{index}:trajectory-join", vector_words(step["parameters_before"]) == vector_words(arm["steps"][index-1]["parameters_after"]))
                following = arm["steps"][index+1]["train_mean_before_update"] if index < 3 else arm["final"]["train"]["mean"]
                cached[arm["arm"]].append(audit_step(ei, ai, step, arm, config, following))
            check(f"s{exp['seed']}:{arm['arm']}:final-checkpoint", vector_pin(arm["steps"][-1]["parameters_after"]) == {k:arm["final_checkpoint"]["parameters"][k] for k in ("bytes", "sha256")})
            check(f"s{exp['seed']}:{arm['arm']}:final-vector", vector_words(arm["steps"][-1]["parameters_after"]) == vector_words(arm["parameter_values_final"]))
        for index in range(4):
            pair(exp["seed"], index, cached["joint"][index], cached["omitted_denominator"][index], config)
        arms = {a["arm"]: a for a in exp["arms"]}
        ranking = {"seed": exp["seed"], "original_joint_minus_other_final": exp["joint_minus_other_final"], "arms": []}
        for name, arm in arms.items():
            row = {"arm": name, "original_signed_gain": arm["signed_gain"], "original_signed_zero_service_gain": arm["signed_zero_service_gain"], "splits": {}}
            for split in ("train", "eval"):
                final, base = frac(arm["final"][split]["mean"]), frac(exp["initial"][split]["mean"])
                row["splits"][split] = {"final_saved_value": wire(final), "gain_from_saved_values": wire(op("-", final, base))}
            ranking["arms"].append(row)
        ranking["joint_minus_wrong_exact"] = {split: wire(op("-", frac(arms["joint"]["final"][split]["mean"]), frac(arms["omitted_denominator"]["final"][split]["mean"]))) for split in ("train", "eval")}
        ranking["scope"] = "unchanged original finite trajectories; eval was not used to change this analysis or learning rate"
        STATE["final_rankings"].append(ranking)
    check("all-original-updates-analyzed", len(STATE["steps"]) == 32 and len(STATE["pairs"]) == 8)
    check("only-two-same-point-gradient-comparisons", sum("same_point" in p for p in STATE["pairs"]) == 2)
    check("no-model-module-imported", "torch" not in sys.modules and "joint_training" not in sys.modules)


def main():
    resource.setrlimit(resource.RLIMIT_AS, (1073741824, 1073741824))
    OUT.mkdir(exist_ok=False)
    source_freeze = None
    config = None
    try:
        freeze_raw, freeze_pin = read(ROOT / "SOURCE_FREEZE.json")
        source_freeze = strict_load(freeze_raw)
        write("RUN_STARTED.json", {"source_freeze": freeze_pin, "operation": "saved-data-postprocess-only", "scientific_calls": STATE["new_scientific_calls"]})
        for pin in source_freeze["files"]:
            _, actual = read(ROOT / pin["filename"], pin)
            STATE["source_before"].append(actual)
        config_raw, _ = read(ROOT / "CONFIG.json")
        config = strict_load(config_raw)
        check("fixed-source-menu-and-caps", config["output_root"] == str(OUT) and config["learning_rate"] == [1,4] and config["dimension"] == 80 and config["updates"] == 4 and config["caps"]["fraction_operations"] == MAX_OPS and config["caps"]["integer_bits"] == MAX_BITS)
        raw, STATE["input_before"] = read(Path(config["input"]["path"]), config["input"])
        data = strict_load(raw)
        write("STEPS.jsonl", {"schema": "ndu.saved-update-analysis.rows.v1"})
        write("PAIRS.jsonl", {"schema": "ndu.saved-gradient-pairs.rows.v1"})
        analyze(data, config)
        STATE["complete"] = True
    except BaseException as error:
        STATE["first_error"] = error_row(error)
    finally:
        for name, action in (
            ("input-after", lambda: read(Path(config["input"]["path"]), config["input"]) if config is not None else None),
            ("sources-after", lambda: [read(ROOT / p["filename"], p)[1] for p in source_freeze["files"]] if source_freeze is not None else [])):
            try:
                value = action()
                if name == "input-after" and value is not None:
                    STATE["input_after"] = value[1]
                    check("original-input-unchanged", STATE["input_before"] == STATE["input_after"])
                elif name == "sources-after":
                    STATE["source_after"] = value
                    check("analysis-source-unchanged", STATE["source_before"] == value)
            except BaseException as error:
                if STATE["first_error"] is None:
                    STATE["first_error"] = error_row(error)
                else:
                    STATE["late_errors"].append({"where": name, **error_row(error)})
        STATE["complete"] = STATE["complete"] and STATE["first_error"] is None and not STATE["late_errors"]
        STATE["runtime"] = {"python": sys.version, "executable": sys.executable, "only_stdlib_imports": True}
        STATE["elapsed_seconds_before_result"] = time.monotonic() - START
        STATE["result_self_accounting"] = "RESULT serialization/write and stdout are excluded from its internal counters"
        pin = write("RESULT.json", STATE)
        print(json.dumps({"complete": STATE["complete"], "first_error": STATE["first_error"],
                          "steps": len(STATE["steps"]), "pairs": len(STATE["pairs"]),
                          "fraction_operations": STATE["fraction_operations"], "result": pin}, sort_keys=True))
    return 0 if STATE["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
