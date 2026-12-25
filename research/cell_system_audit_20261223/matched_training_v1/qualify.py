"""Deterministic qualification only; never reads training or evaluation data."""
import argparse
from fractions import Fraction as F
from itertools import product
import json
import math
from pathlib import Path
import sys
import time
import numpy as np
from scipy.integrate import quad
from estimate import DIRECTION, estimate_moments
from observer import Hypothesis, MatchedObserver, UniformModel, gaussian_word_scaled
from prepare import source_identities


def hypotheses(model):
    return tuple(Hypothesis(n + "_" + e, n, e, model)
                 for n in ("iid", "shared") for e in ("mixed", "hold_suffix"))


def uniform_cdf(x, a, b):
    return (max(0., x+a+b)**2 - max(0., x+a-b)**2
            - max(0., x-a+b)**2 + max(0., x-a-b)**2) / (8*a*b)


def gaussian_cdf(x, a, b):
    sigma = b / math.sqrt(3)
    def primitive(t):
        return t * .5 * math.erfc(-t/math.sqrt(2)) + math.exp(-t*t/2)/math.sqrt(2*math.pi)
    return sigma * (primitive((x+a)/sigma) - primitive((x-a)/sigma)) / (2*a)


def average(model, word, event, lo, hi, core):
    cdf = uniform_cdf if core == "uniform" else gaussian_cdf
    center = float(model.means[event][0]) + model.direction[0]*(lo+hi)/2
    return (cdf((word+.5)/model.quantum-center, (hi-lo)/2, float(model.sensor_half_width))
            - cdf((word-.5)/model.quantum-center, (hi-lo)/2, float(model.sensor_half_width)))


def path_oracle(model, core, eta):
    edges = np.linspace(-float(model.nuisance_half_width), float(model.nuisance_half_width), 3)
    emission = np.asarray([[[((1-eta)*average(model, word, e, edges[b], edges[b+1], core)
                              + eta/32) for e in range(3)] for b in range(2)] for word in (0, 2)])
    evidence, profiles, events_out, moments = 0., np.zeros(4), np.zeros(3), np.zeros((2, 3))
    paths = 0
    for h, hypothesis in enumerate(hypotheses(model)):
        latent = list(product(range(2), repeat=2)) if hypothesis.noise_mode == "iid" else [(b, b) for b in range(2)]
        for path in latent:
            for events in product(range(3), repeat=2):
                if hypothesis.event_law == "hold_suffix" and events[1] != 0:
                    continue
                weight, values, valid = .25/len(latent), [0., 0.], False
                for t, event in enumerate(events):
                    weight *= (1. if t == 1 and hypothesis.event_law == "hold_suffix" else 1/3)
                    weight *= emission[t, path[t], event]
                    if event == 1:
                        if not valid:
                            values[0] = (1., -.5)[t]
                        values[1], valid = (1., -.5)[t], True
                    elif event == 2:
                        values, valid = [0., 0.], False
                evidence += weight
                profiles[h] += weight
                events_out[events[-1]] += weight
                for slot in range(2):
                    moments[slot] += weight*np.asarray([int(valid), values[slot], values[slot]**2])
                paths += 1
    return evidence, profiles/evidence, events_out/evidence, moments/evidence, paths


def gaussian_integrals():
    quantum, sigma = 1 << 24, .5/math.sqrt(3)
    model = UniformModel(((F(0),)*4, (F(1, 4),)*4, (F(-1, 4),)*4),
                         DIRECTION, F(1, 2), F(1, 2), (F(1, 3),)*3)
    observer = MatchedObserver(hypotheses(model), 16, "gaussian", F(0))
    errors = []
    for words in (np.asarray([1, -2, 3, 0]), np.asarray([quantum//4, 0, -quantum//4, 0])):
        measured = observer._emission(model, words)
        for cell in (0, 7, 15):
            lo, hi = -.5+cell/16, -.5+(cell+1)/16
            for event in range(3):
                def integrand(z):
                    value = 1.
                    for j in range(4):
                        center = float(model.means[event][j]) + model.direction[j]*z
                        value *= sum(math.exp(-((words[j]/quantum + sign/(2*quantum*math.sqrt(3)) - center)/sigma)**2/2)
                                     / (math.sqrt(2*math.pi)*sigma) for sign in (-1, 1))/2
                    return value
                reference = quad(integrand, lo, hi, epsabs=1e-12, epsrel=1e-12)[0]/(hi-lo)
                errors.append(abs(measured[cell, event]-reference))
    assert max(errors) < 2e-7
    return errors


def run():
    words, labels = [], []
    means = ((0, 0, 0, 0), (8, -8, 0, 4), (-8, 4, 8, 0))
    for event, center in enumerate(means):
        for z, *sensor in product((-1, 1), repeat=5):
            words.append([center[j]+2*z*DIRECTION[j]+sensor[j] for j in range(4)])
            labels.append(event)
    fitted = estimate_moments(np.asarray(words), np.asarray(labels), quantum=8)
    assert F(fitted["sensor_variance_exact"]) == F(1, 62)
    assert F(fitted["nuisance_variance_exact"]) == F(2, 31)
    assert fitted["means_exact"] == [[str(F(x, 8)) for x in row] for row in means]
    rejected = []
    for name, residual in (("zero_sensor", DIRECTION), ("negative_nuisance", (1, -1, 0, 0))):
        data = np.asarray([[sign*x for x in residual] for _ in range(3) for sign in (-1, 1)])
        try:
            estimate_moments(data, np.repeat(np.arange(3), 2), quantum=8)
        except ValueError as error:
            assert str(error).startswith("FIT_REJECTED")
            rejected.append(name)
        else:
            raise AssertionError(name)
    model = UniformModel(((F(0),), (F(1, 4),), (F(-1, 4),)), (1,), F(1, 4), F(1, 2), (F(1, 3),)*3, quantum=8)
    eta, rows, normalization_error = F(1, 17), [], 0.
    for core in ("uniform", "gaussian"):
        observer = MatchedObserver(hypotheses(model), 4, core, eta, word_bits=3)
        masses = np.asarray([observer._emission(model, np.asarray([k])).mean(axis=0)/8 for k in range(-4, 4)])
        cdf = uniform_cdf if core == "uniform" else gaussian_cdf
        for event in range(3):
            mean = float(model.means[event][0])
            valid = cdf(3.5/8-mean, .25, .5)-cdf(-4.5/8-mean, .25, .5)
            error = abs(masses[:, event].sum()+(1-float(eta))*(1-valid)-1)
            normalization_error = max(normalization_error, error)
            assert error < 2e-11
            for word in (-4, 3):
                expected = (1-float(eta))*(cdf((word+.5)/8-mean, .25, .5)
                            -cdf((word-.5)/8-mean, .25, .5))+float(eta)/8
                assert abs(masses[word+4, event]-expected) < 2e-11
        observer = MatchedObserver(hypotheses(model), 2, core, eta, word_bits=5)
        state, log_evidence = observer.initial_state(), 0.
        for word, code in zip((0, 2), (2048, -1024)):
            state, result = observer.step(state, np.asarray([word]), code)
            log_evidence += result["log_evidence"]
        oracle = path_oracle(model, core, float(eta))
        errors = [abs(math.exp(log_evidence)-oracle[0])]
        errors += [float(np.max(np.abs(result[key]-truth))) for key, truth in
                   (("profile_probability", oracle[1]), ("event_probability", oracle[2]), ("moments", oracle[3]))]
        assert max(errors) < 2e-11
        rows.append({"core": core, "path_count": oracle[4], "proxy_posterior_errors": errors})
    observer = MatchedObserver(hypotheses(model), 2, "uniform", eta)
    state = observer.initial_state()
    _, outlier = observer.step(state, np.asarray([100]), 2048)
    assert abs(outlier["outlier_responsibility"]-1) < 3e-12
    assert np.max(np.abs(np.asarray(outlier["moments"])-1/3)) < 3e-12
    core_only = MatchedObserver(hypotheses(model), 2, "uniform", F(0))
    for name, op, prior, observation in (("core_support_zero", core_only, core_only.initial_state(), [100]),
                                       ("actual_overflow", observer, state, [1 << 31]),
                                       ("wrong_core_contract", core_only, state, [0])):
        before = (prior.mass.tobytes(), prior.log_weight.tobytes(), prior.steps)
        try:
            op.step(prior, np.asarray(observation), 0)
        except ValueError:
            rejected.append(name)
        else:
            raise AssertionError(name)
        assert before == (prior.mass.tobytes(), prior.log_weight.tobytes(), prior.steps)
    sigma, quantum, scalar_errors = .3, 1 << 24, []
    for z in (-10., -3., 0., 3., 10.):
        measured = float(gaussian_word_scaled(np.asarray([0]), np.asarray([-z*sigma]), sigma, quantum)[0])
        half = 1/(2*quantum*math.sqrt(3)*sigma)
        reference = sum(math.exp(-(z+sign*half)**2/2)/(math.sqrt(2*math.pi)*sigma) for sign in (-1, 1))/2
        scalar_errors.append(abs(measured-reference))
    assert max(scalar_errors) < 5e-8
    return {"status": "PASS", "sample_moment_fixture": fitted, "rejections": rejected,
            "posterior_cases": rows, "maximum_endpoint_normalization_error": normalization_error,
            "gaussian_Q24_scalar_errors": scalar_errors, "gaussian_4d_bin_integral_errors": gaussian_integrals(),
            "two_point_reference_real_arithmetic_error_bound": 1/(quantum**4*1080*sigma**5),
            "scope": "finite proxy/numerical qualification, not population or 512-step posterior guarantee"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output
    if output.exists() or sys.flags.optimize:
        raise ValueError("new output and enabled assertions required")
    output.parent.mkdir(parents=True, exist_ok=True)
    start, cpu = time.perf_counter(), time.process_time()
    report = {"status": "RUNNING", "scientific_E_runs": 0, "training_data_loaded": False,
              "development_runs": 0, "native_calls": 0, "sources": source_identities()}
    try:
        report.update(run())
    except BaseException as error:
        report.update(status="FAIL", error=repr(error))
        raise
    finally:
        report.update(wall_seconds=time.perf_counter()-start, cpu_seconds=time.process_time()-cpu)
        output.write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False)+"\n")
        print(json.dumps({k: v for k, v in report.items() if k not in ("sources", "sample_moment_fixture")}, sort_keys=True))
