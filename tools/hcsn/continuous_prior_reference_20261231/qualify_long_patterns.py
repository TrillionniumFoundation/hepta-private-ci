"""Frozen long-pattern comparison; output every labelled case, including failures."""
import sys
sys.dont_write_bytecode = True
from fractions import Fraction
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import resource
import struct
import time
import traceback

SHAPES = ((1, 1, 1, 1), (2, 1, 1, 3), (2, 2, 2, 2),
          (1, 8, 8, 1), (8, 1, 1, 8))
CHECKPOINTS = (1, 2, 7, 8, 16, 32, 64)
ABS_TOL = 2e-12
REL_TOL = 1e-10
SUMMARY_KEYS = ("posterior_plus", "posterior_p_mean", "posterior_h_mean",
                "covariance_p_sign", "covariance_h_sign", "covariance_p_h")


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def rational(value):
    return [str(value.numerator), str(value.denominator)]


def check_deadline(deadline):
    if time.monotonic() >= deadline:
        raise TimeoutError("frozen long-pattern wall budget")


def check_count_oracle(deadline):
    from long_pattern_oracle import counts, observations
    frames = paths = 0
    for kind in ("constant", "alternating"):
        for first in (0, 1):
            for t in range(1, 9):
                for last in (0, 1):
                    check_deadline(deadline)
                    obs = observations(t, kind, first, last)
                    explicit = {}
                    for latent in itertools.product((0, 1), repeat=t):
                        f = sum(a != b for a, b in zip(latent, latent[1:]))
                        c = sum(a == b for a, b in zip(latent, obs))
                        key = latent[-1], f, c
                        explicit[key] = explicit.get(key, 0) + 1
                        paths += 1
                    if counts(t, kind, first, last) != explicit:
                        raise AssertionError("run-composition count differs from latent enumeration")
                    frames += 1
    if (frames, paths) != (64, 4080):
        raise AssertionError("count-oracle frozen enumeration count")
    return dict(frames=frames, enumerated_latent_paths=paths)


def verify_frozen_frames(index):
    from long_pattern_oracle import counts, observations
    checked = 0
    for case in index["cases"]:
        t, kind, first = case["completed_observations"], case["pattern"], case["first"]
        for name, n, last in (("current", t, None), ("expected", t + 1, case["symbol"])):
            buf = bytearray(66688)
            buf[:4] = b"PCT1"
            for i, value in enumerate((1, 1, n, 66560, 64, 2, 64)):
                struct.pack_into("<I", buf, 4 + 4 * i, value)
            buf[64:64+n] = bytes(observations(n, kind, first, last))
            for (z, f, c), value in counts(n, kind, first, last).items():
                struct.pack_into("<Q", buf, 128 + 8 * ((z * 64 + f) * 65 + c), value)
            if len(buf) != case[name]["bytes"] or hashlib.sha256(buf).hexdigest() != case[name]["sha256"]:
                raise AssertionError("independently frozen JavaScript BigInt frame differs")
            checked += 1
    return dict(frozen_frames_checked=checked, underlying_cases=len(index["cases"]))


def rejection_panel(modules):
    rejected = []
    models = []
    for label, module in modules:
        m = module.ContinuousCountBayes()
        models.append(m)
        checks = (
            ("horizon_65", lambda: module.ContinuousCountBayes(65)),
            ("shape_zero", lambda: module.ContinuousCountBayes(8, 0, 1, 1, 1)),
            ("shape_bool", lambda: module.ContinuousCountBayes(8, True, 1, 1, 1)),
            ("observation_zero", lambda: m.step(0)),
            ("observation_bool", lambda: m.step(True)),
            ("wrong_identity", lambda: m.validate(module.State("0" * 64, 0, (0.5, 0.5)))),
            ("bad_shape", lambda: m.validate(module.State(m.identity, 1, (0.5, 0.5)))),
            ("nonfinite_mass", lambda: m.validate(module.State(m.identity, 0, (float("nan"), 0.5)))),
            ("cursor_65", lambda: m.validate(module.State(m.identity, 65, (0.5, 0.5)))))
        for name, thunk in checks:
            try:
                thunk()
            except ValueError:
                rejected.append(label + ":" + name)
            else:
                raise AssertionError(("missing rejection", label, name))
    for dst, src in ((0, 1), (1, 0)):
        try:
            models[dst].step(1, models[src].initial())
        except ValueError:
            rejected.append("cross_implementation_identity_" + str(dst))
        else:
            raise AssertionError("cross-implementation state was silently accepted")
    return rejected


def qualify(protocol, raw, deadline):
    import continuous_count
    import direct_complement_count
    from long_pattern_oracle import observations, snapshot, integrated_joint
    from path_oracle import enumerate_joint
    modules = (("baseline", continuous_count), ("direct_complement", direct_complement_count))
    count_check = check_count_oracle(deadline)
    frame_check = verify_frozen_frames(protocol["frozen_frame_index"])
    rejections = rejection_panel(modules)
    rows = []
    exact_oracle_cases = positive_steps = scalar_comparisons = 0
    short_integral_cases = short_integral_paths = 0
    totals = {name: dict(max_absolute_error=0.0, max_relative_positive_joint_error=0.0,
                         max_relative_evidence_error=0.0) for name, _ in modules}
    exceeded = []
    for shapes in SHAPES:
        models = [(name, module.ContinuousCountBayes(64, *shapes)) for name, module in modules]
        for kind in ("constant", "alternating"):
            for first in (0, 1):
                states = [m.initial() for _, m in models]
                likelihoods = [1.0, 1.0]
                for t, bit in enumerate(observations(64, kind, first), 1):
                    check_deadline(deadline)
                    steps = []
                    for j, (_, m) in enumerate(models):
                        step = m.step(2 * bit - 1, states[j])
                        states[j] = step.state
                        likelihoods[j] *= step.evidence
                        steps.append(step)
                        positive_steps += 1
                    if t not in CHECKPOINTS:
                        continue
                    exact = snapshot(t, kind, first, shapes)
                    exact_oracle_cases += 1
                    if t <= 7:
                        explicit, npaths = enumerate_joint(tuple(2*x-1 for x in observations(t, kind, first)), shapes)
                        remapped = {(int(z == 1), f, c): w for (z, f, c), w in explicit.items()}
                        if remapped != integrated_joint(t, kind, first, shapes):
                            raise AssertionError("exact polynomial integrated joint differs from path enumeration")
                        short_integral_cases += 1
                        short_integral_paths += npaths
                    raw_case = dict(shapes=shapes, pattern=kind, first=first, cursor=t,
                                    exact_scalars={k:rational(v) for k,v in exact.items() if k != "joint"},
                                    exact_joint=[[z,f,c,*rational(w)] for (z,f,c),w in sorted(exact["joint"].items())],
                                    implementations=[])
                    for j, (label, m) in enumerate(models):
                        s, step = states[j], steps[j]
                        summary = m.summary(s)
                        actual_scalars = {**{k:summary[k] for k in SUMMARY_KEYS},
                                          "evidence":likelihoods[j],
                                          "step_evidence":step.evidence,
                                          "step_forecast_plus":step.forecast_plus}
                        errors = [(k, abs(v-float(exact[k]))) for k,v in actual_scalars.items()]
                        rel_joint = 0.0
                        joint_checks = 0
                        for z, f, c, value in m._entries(s):
                            expected = exact["joint"].get((z,f,c), Fraction())
                            errors.append(("joint", abs(value-float(expected))))
                            if expected:
                                rel_joint = max(rel_joint, abs(value/float(expected)-1.0))
                            elif value != 0.0:
                                raise AssertionError("impossible latent count acquired positive mass")
                            joint_checks += 1
                        absolute = max(v for _,v in errors)
                        rel_evidence = max(abs(actual_scalars[k]/float(exact[k])-1.0)
                                           for k in ("evidence","step_evidence","step_forecast_plus"))
                        digest = hashlib.sha256(struct.pack("<" + "d" * len(s.masses), *s.masses)).hexdigest()
                        row = dict(shapes=shapes, pattern=kind, first=first, cursor=t, implementation=label,
                                   model_id=m.identity, max_absolute_error=absolute,
                                   max_relative_positive_joint_error=rel_joint,
                                   max_relative_evidence_error=rel_evidence,
                                   scalar_comparisons=len(errors), joint_entries=joint_checks,
                                   state_f64_le_sha256=digest, scalars=actual_scalars)
                        rows.append(row)
                        scalar_comparisons += len(errors)
                        for key in totals[label]:
                            totals[label][key] = max(totals[label][key], row[key])
                        if absolute > ABS_TOL or max(rel_joint, rel_evidence) > REL_TOL:
                            exceeded.append({k:row[k] for k in ("shapes","pattern","first","cursor","implementation",
                                                               "max_absolute_error","max_relative_positive_joint_error",
                                                               "max_relative_evidence_error")})
                        raw_case["implementations"].append(dict(label=label, model_id=m.identity,
                                                               state=s.masses, scalars=actual_scalars,
                                                               state_f64_le_sha256=digest))
                    raw.write(encoded(raw_case) + b"\n")
                    raw.flush()
                    if Path("STATES.jsonl.gz").stat().st_size > 24 * 1024**2:
                        raise ValueError("compressed state output budget")
                for j, (label, m) in enumerate(models):
                    try:
                        m.step(1, states[j])
                    except ValueError:
                        rejections.append(label + ":exhausted:" + str(shapes) + ":" + kind + ":" + str(first))
                    else:
                        raise AssertionError("exhausted horizon accepted")
    if (len(rows), exact_oracle_cases, positive_steps, short_integral_cases, short_integral_paths,
            scalar_comparisons, len(rejections)) != (280, 140, 2560, 60, 2680, 452440, 60):
        raise AssertionError(("frozen execution counts", len(rows), exact_oracle_cases, positive_steps,
                              short_integral_cases, short_integral_paths, scalar_comparisons, len(rejections)))
    return dict(status="passed" if not exceeded else "failed_tolerance", rows=rows,
                summaries=totals, tolerance_abs=ABS_TOL, tolerance_rel_positive=REL_TOL,
                exceeded_cases=exceeded, exact_oracle_cases=exact_oracle_cases,
                candidate_checkpoint_cases=len(rows), scalar_comparisons=scalar_comparisons,
                forward_positive_steps=positive_steps, rejections=rejections,
                count_enumeration=count_check, frozen_frames=frame_check,
                exact_integral_enumeration_cases=short_integral_cases,
                exact_integral_enumerated_paths=short_integral_paths,
                labelled_flows=20, independent_random_samples=0,
                numerical_scope="five specified priors, constant/alternating streams and both polarities; seven checkpoints",
                universal_horizon64_error_bound_proved=False, hia_calls=0,
                native_calls=0, owner_commits=0, models_trained=0)


def main():
    started = time.monotonic()
    protocol_bytes = Path("PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    if protocol["stage"] != "long_pattern_f64_r0" or protocol["execution_authorized"] is not True:
        raise ValueError("frozen protocol authorization")
    for item in protocol["sources"]:
        data = Path(item["name"]).read_bytes()
        if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ValueError("frozen source identity")
    resource.setrlimit(resource.RLIMIT_CPU, (420, 430))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (24 * 1024**2, 24 * 1024**2))
    result = None
    exit_code = 1
    try:
        with gzip.GzipFile("STATES.jsonl.gz", "xb", mtime=0) as raw:
            result = qualify(protocol, raw, started + 450)
        check_deadline(started + 450)
        exit_code = 0 if result["status"] == "passed" else 1
    except BaseException as exc:
        result = dict(status="failed_exception", exception_type=type(exc).__name__,
                      traceback=traceback.format_exc())
    result.update(schema="hepta.pred-continuous.long-pattern-f64.r0",
                  elapsed_before_result_write_seconds=time.monotonic()-started,
                  process_cpu_seconds=time.process_time(),
                  peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  protocol_sha256=hashlib.sha256(protocol_bytes).hexdigest())
    if Path("STATES.jsonl.gz").exists():
        data = Path("STATES.jsonl.gz").read_bytes()
        result["raw_states"] = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    with Path("RESULT.json").open("xb") as output:
        output.write(encoded(result) + b"\n")
        output.flush()
    print(json.dumps(dict(status=result["status"], result="RESULT.json", exit_code=exit_code)), flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
