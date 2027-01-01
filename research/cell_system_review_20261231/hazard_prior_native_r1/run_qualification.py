"""One frozen native qualification; all original payloads and failures remain."""
from fractions import Fraction
from hashlib import sha256
import importlib.util
import json
import math
from pathlib import Path
import platform
import resource
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from bounded_native import invoke
from hazard_prior import (MIXTURES, FRAME_BYTES, component_posterior, decode, exact_components, exact_rne, exact_summary,
                          floating_seed, floating_step, make_model, number, request,
                          state_summary, word)


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": sha256(data).hexdigest()}


def load_count(protocol):
    path = ROOT/"dependencies/exact_count_history.py"
    if identity(path) != protocol["inputs"]["dependencies/exact_count_history.py"]:
        raise ValueError("independent count reference identity")
    spec = importlib.util.spec_from_file_location("hazard_exact_count_reference", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main(protocol):
    own_cpu_start = time.process_time()
    child_cpu_start = resource.getrusage(resource.RUSAGE_CHILDREN)
    if platform.system() != "Linux" or platform.machine() not in ("x86_64", "AMD64"):
        raise RuntimeError("frozen Linux x86-64 native artifact target")
    before = {p: identity(ROOT/p) for p in protocol["inputs"]}
    if before != protocol["inputs"]:
        raise ValueError("frozen source/input identity")
    count_reference = load_count(protocol)
    base = (ROOT/"dependencies/base_model.bin").read_bytes()
    models = {}
    (ROOT/"models").mkdir(exist_ok=False)
    for mix in MIXTURES:
        key = f"lambda_{mix.numerator}_{mix.denominator}"
        model, rule = make_model(base, mix)
        (ROOT/"models"/(key+".model.bin")).write_bytes(model)
        (ROOT/"models"/(key+".rule.json")).write_bytes(rule)
        models[key] = {"mixture": mix, "model": model}
    records, rejections = [], []
    native_ns = wall_ns = slots = exact_checks = numeric_checks = 0
    limits = protocol["tolerances"]
    max_mass = max_l1 = max_moment = max_evidence = max_before = max_factor = 0.0
    max_component = max_score = max_q24 = 0.0
    score_checks = 0
    middle = {}
    for family in protocol["families"]:
        history = tuple(family["observations"])
        if len(history) != 64 or any(type(y) is not int or y not in (-1, 1) for y in history):
            raise ValueError("exact frozen history")
        count = count_reference.seed(64)
        frames, floats, evidences, previous_exact = {}, {}, {}, {}
        native_evidences = {}
        previous_component = {}
        for t in range(65):
            if t:
                count = count_reference.advance(count, history[t-1])
            component = exact_components(count, count_reference.integral)
            for key, item in models.items():
                mix, model = item["mixture"], item["model"]
                previous = frames.get(key)
                if t:
                    captured = request(model, previous, history[t-1])
                    floats[key], evidences[key] = floating_step(
                        model, floats[key], evidences[key], history[t-1], t-1)
                else:
                    captured = request(model)
                    floats[key], evidences[key] = floating_seed(model)
                label = f"{family['id']}_{key}_{t:02}"
                receipt, output = invoke(ROOT, label, captured)
                native_ns += receipt["native_elapsed_ns"]
                wall_ns += receipt["wall_elapsed_ns"]
                if receipt["core_u32"] != FRAME_BYTES:
                    raise AssertionError("unexpected native rejection: "+label)
                state = decode(output)
                expected_history = sum(int(y == 1)<<i for i, y in enumerate(history[:t]))
                if (word(output, 16) != t or word(output, 80) != t
                        or word(output, 72) != 17 or word(output, 64) != expected_history
                        or output[32:64] != model[32:64]
                        or output[88:120] != (bytes(32) if not t else sha256(previous).digest())):
                    raise AssertionError("native full lineage output: "+label)
                if t and output[144:152] != previous[144:152]:
                    raise AssertionError("prior normalizer changed")
                diffs = [abs(a-b) for a, b in zip(state, floats[key])]
                mass_error, l1_error = max(diffs), math.fsum(diffs)
                if mass_error > limits["mass_absolute"] or l1_error > limits["mass_l1"]:
                    raise AssertionError("full joint state disagrees with independent float forward")
                if abs(math.fsum(state)-1) > limits["mass_l1"]:
                    raise AssertionError("native normalization")
                observed_factor = number(output, 128)
                native_evidences[key] = observed_factor if not t else native_evidences[key]*observed_factor
                actual = state_summary(model, state, t)
                actual["evidence"] = native_evidences[key]
                exact = exact_summary(component, mix, t)
                factor_exact = Fraction(1) if not t else exact["evidence"]/previous_exact[key]["evidence"]
                factor_error = abs(Fraction(observed_factor)/factor_exact-1)
                if factor_error > Fraction(str(limits["evidence_relative"])):
                    raise AssertionError("latest observation normalizer disagrees with exact conditional probability")
                max_factor = max(max_factor, float(factor_error))
                high_exact = mix*component[1]["evidence"]/exact["evidence"]
                high_actual = component_posterior(model, state, mix)
                high_error = abs(Fraction(high_actual)-high_exact)
                if high_error > Fraction(str(limits["moment_absolute"])):
                    raise AssertionError("component responsibility from complete native joint")
                score = None
                if t:
                    prior_high_actual, prior_high_exact = previous_component[key]
                    g_actual, g_exact = prior_high_actual-high_actual, prior_high_exact-high_exact
                    score_error = abs(Fraction(g_actual)-g_exact)
                    q24 = round(g_actual*(1 << 24))
                    q_error = abs(Fraction(q24, 1 << 24)-g_exact)
                    signal_error = 2*Fraction(str(limits["moment_absolute"]))
                    if score_error > signal_error or q_error > Fraction(1, 1 << 25)+signal_error:
                        raise AssertionError("causal prior-logit eligibility and explicit Q24 error")
                    score = {"actual": g_actual, "exact": [str(g_exact.numerator), str(g_exact.denominator)],
                             "actual_q24": q24, "exact_q24_rne": exact_rne(g_exact),
                             "absolute_error": float(score_error), "q24_absolute_error": float(q_error),
                             "native_score_instruction": False}
                    score_checks += 1
                    max_score, max_q24 = max(max_score, float(score_error)), max(max_q24, float(q_error))
                previous_component[key] = high_actual, high_exact
                max_component = max(max_component, float(high_error))
                moment_error = max(abs(actual[k]-float(v)) for k, v in exact.items() if k != "evidence")
                evidence_error = abs(Fraction(actual["evidence"])/exact["evidence"]-1)
                forecast_before = Fraction(1, 2) if not t else previous_exact[key]["forecast_plus"]
                before_error = abs(Fraction(number(output, 136))-forecast_before)
                if (moment_error > limits["moment_absolute"]
                        or evidence_error > Fraction(str(limits["evidence_relative"]))
                        or before_error > Fraction(str(limits["moment_absolute"]))):
                    raise AssertionError("continuous exact reference disagreement: "+label)
                float_evidence_error = abs(actual["evidence"]/evidences[key]-1)
                if float_evidence_error > limits["evidence_relative"]:
                    raise AssertionError("independent finite-weight evidence disagreement")
                records.append({"family": family["id"], "mixture": [mix.numerator, mix.denominator],
                    "cursor": t, "call": label, "actual": actual,
                    "observation_factor": observed_factor,
                    "exact_observation_factor": [str(factor_exact.numerator), str(factor_exact.denominator)],
                    "factor_relative_error": float(factor_error),
                    "exact": {k: [str(v.numerator), str(v.denominator)] for k, v in exact.items()},
                    "forecast_before_observation": number(output, 136),
                    "exact_forecast_before": [str(forecast_before.numerator), str(forecast_before.denominator)],
                    "mass_max_absolute_error": mass_error, "mass_l1_error": l1_error,
                    "evidence_relative_error": float(evidence_error),
                    "independent_float_evidence_relative_error": float_evidence_error,
                    "moment_max_absolute_error": moment_error,
                    "before_forecast_absolute_error": float(before_error),
                    "high_component_posterior": high_actual,
                    "exact_high_component_posterior": [str(high_exact.numerator), str(high_exact.denominator)],
                    "component_absolute_error": float(high_error), "prior_logit_score": score,
                    "frame_sha256": sha256(output).hexdigest(),
                    "previous_frame_sha256": None if not t else sha256(previous).hexdigest()})
                frames[key], previous_exact[key] = output, exact
                if t == 32:
                    middle[(family["id"], key)] = output
                slots += len(state)
                exact_checks += len(exact)+2
                numeric_checks += 1
                max_mass, max_l1 = max(max_mass, mass_error), max(max_l1, l1_error)
                max_moment = max(max_moment, moment_error)
                max_evidence, max_before = max(max_evidence, float(evidence_error)), max(max_before, float(before_error))
            print(json.dumps({"family": family["id"], "completed_cursor": t}), flush=True)
        for key, item in models.items():
            label = family["id"]+"_"+key+"_exhausted"
            rec, output = invoke(ROOT, label, request(item["model"], frames[key], -1))
            native_ns += rec["native_elapsed_ns"]; wall_ns += rec["wall_elapsed_ns"]
            if rec["core_u32"] != 0xffffffff or output != bytes([0xa5])*FRAME_BYTES:
                raise AssertionError("T64 must reject without writing output")
            rejections.append({"call": label, "reason": "declared_horizon_exhausted",
                               "source_sha256": rec["source_sha256"], "output_unchanged": True})
    keys = list(models)
    for family in protocol["families"]:
        for i, key in enumerate(keys):
            other = keys[(i+1) % len(keys)]
            label = family["id"]+"_"+key+"_changed_model_without_migration"
            rec, output = invoke(ROOT, label, request(models[other]["model"], middle[(family["id"], key)], 1))
            native_ns += rec["native_elapsed_ns"]; wall_ns += rec["wall_elapsed_ns"]
            if rec["core_u32"] != 0xffffffff or output != bytes([0xa5])*FRAME_BYTES:
                raise AssertionError("new prior cannot silently reuse old model state")
            rejections.append({"call": label, "reason": "model_identity_mismatch",
                               "source_sha256": rec["source_sha256"], "output_unchanged": True})
    after = {p: identity(ROOT/p) for p in protocol["inputs"]}
    if after != before or (len(records), len(rejections), slots, exact_checks, score_checks) != (390, 12, 849420, 4290, 384):
        raise AssertionError("frozen source or complete-panel count")
    result = {"schema": "hepta.hazard-prior.native-qualification.r1", "status": "passed",
        "scope": "fixed six trajectories under a new research prior profile; no production admission",
        "evidence_semantics": "frame offset128 is the latest observed conditional factor (seed sentinel1); actual.evidence is its external cumulative product along the original native sequence",
        "records": records, "rejections": rejections,
        "counts": {"success_frames": len(records), "native_calls": len(records)+len(rejections),
                   "full_state_slots_compared": slots, "continuous_exact_scalar_checks": exact_checks,
                   "rejections": len(rejections), "independent_float_frames": numeric_checks,
                   "component_responsibility_checks": 390, "causal_prior_score_checks": score_checks,
                   "q24_error_checks": score_checks,
                   "causal_previous_native_edges": 384, "random_draws": 0, "training_updates": 0,
                   "owner_adoptions": 0},
        "maximum_errors": {"mass_absolute": max_mass, "mass_l1": max_l1,
                           "moment_absolute": max_moment, "evidence_relative": max_evidence,
                           "before_forecast_absolute": max_before,
                           "observation_factor_relative": max_factor,
                           "component_absolute": max_component, "score_absolute": max_score,
                           "q24_signal_absolute": max_q24},
        "cost": {"native_call_elapsed_ns_sum": native_ns, "native_controller_wall_ns_sum": wall_ns,
                 "reference_and_controller_cpu_seconds": time.process_time()-own_cpu_start,
                 "native_children_user_cpu_seconds": resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime-child_cpu_start.ru_utime,
                 "native_children_system_cpu_seconds": resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime-child_cpu_start.ru_stime},
        "models": {k: {"mixture": [v['mixture'].numerator, v['mixture'].denominator],
                       "model_sha256": sha256(v['model']).hexdigest(),
                       "model_id": v['model'][32:64].hex()} for k, v in models.items()},
        "inputs_before": before, "inputs_after": after}
    (ROOT/"RESULT_R1.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)+"\n")


if __name__ == "__main__":
    protocol_path = ROOT/"PROTOCOL_R1.json"
    protocol = json.loads(protocol_path.read_text())
    start = time.perf_counter()
    with (ROOT/"ATTEMPT_R1.json").open("x") as f:
        json.dump({"protocol_sha256": sha256(protocol_path.read_bytes()).hexdigest(),
                   "start_unix_seconds": time.time(), "automatic_retry": False}, f, sort_keys=True)
    try:
        main(protocol)
    except BaseException as error:
        with (ROOT/"FAILURE_R1.json").open("x") as f:
            json.dump({"type": type(error).__name__, "error": str(error),
                       "traceback": traceback.format_exc(), "wall_seconds": time.perf_counter()-start,
                       "automatic_retry": False}, f, sort_keys=True, indent=2)
        raise
    else:
        print(json.dumps({"status": "complete", "wall_seconds": time.perf_counter()-start}), flush=True)
