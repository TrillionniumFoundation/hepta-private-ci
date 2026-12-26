"""Independent synthetic audit of frozen physical CE owners; no remote calls."""

import copy
import hashlib
import importlib
import io
import json
from pathlib import Path
import sys
import time

import mpmath as mp
import numpy as np

ROOT = Path("/workspace/scratch/53fa14228509")
BASE = ROOT / "repo/research/pft_boundary_solver_20261214/continuation_20261219/physical_ce_owners"
EXPECTED = "2b7cd7c9b65e76428bd7727f7b5430a9c4130cbbacb537658e4cb8cdcf81add4"
sys.path.insert(0, str(BASE))
wire = importlib.import_module("wire")
owner = importlib.import_module("owner_worker")
prepare = importlib.import_module("prepare_problem")
controller = importlib.import_module("coordinator")


def refused(function, *args):
    try:
        function(*args)
    except (ValueError, KeyError, TypeError):
        return True
    raise AssertionError("invalid record was not refused")


def fixture(seed, reduced, zero_protection):
    rng = np.random.default_rng(seed)
    n, m, d, v = 11, 5, 3, 7
    classes = np.array([0, 2, 4, 6], dtype=np.int64)
    labels = classes[np.arange(n) % 4]
    h = rng.normal(size=(n, d))
    p = np.zeros((m, d)) if zero_protection else rng.normal(size=(m, d))
    z = rng.normal(size=(n, v)).astype(np.float32).astype(np.float64)
    maximum = z.max(axis=1)
    norm = maximum + np.log(np.exp(z - maximum[:, None]).sum(axis=1))
    outside = np.array([1, 3, 5])
    tail_peak = z[:, outside].max(axis=1)
    tail = tail_peak + np.log(np.exp(z[:, outside] - tail_peak[:, None]).sum(axis=1))
    data = dict(hidden=h, protected_hidden=p, class_logits=z[:, classes], rest_logsumexp=tail,
                maximum_logits=maximum, own_logits=z[np.arange(n), labels], parent_nll=norm-z[np.arange(n), labels],
                labels=labels, classes=classes,
                parent_gradient=h.T @ (np.exp(z[:, classes]-norm[:, None])-(labels[:, None]==classes))/n)
    dimensions = dict(training_rows=n, protection_rows=m, features=d, classes=4, vocabulary=v)
    protocol = dict(id="INDEPENDENT_SYNTHETIC_ONLY", training=dict(sha256="a"*64, dimensions=dimensions),
                    rho=0.07, beta=0.4, gap_tolerance=1e-12, max_iterations=64)
    profile = dict(id="INDEPENDENT_PREFIX" if reduced else "INDEPENDENT_FULL",
                   training_rows=9 if reduced else n, protection_rows=3 if reduced else m,
                   classes=2 if reduced else 4)
    sources = {name: wire.digest((BASE/name).read_bytes()) for name in ("wire.py", "owner_worker.py")}
    problem, packets = prepare.make_problem(prepare.validate_training(data, dimensions), profile,
                                            protocol, EXPECTED, sources)
    return problem, packets, data, z, sources


def request(problem, index, alpha):
    run = dict(run_id="INDEPENDENT_SYNTHETIC_ONLY", problem_sha256=wire.digest(wire.canonical(problem)))
    return wire.canonical(controller.make_request(run, problem, index, alpha))


def dense_oracle(problem, data, z, direction):
    core = problem["context"]
    n, m = core["training_rows"], core["protection_rows"]
    classes = core["class_ids"]
    mp.mp.dps = 70
    slopes = [[mp.mpf(0) for _ in range(z.shape[1])] for _ in range(n)]
    for i in range(n):
        for j, class_id in enumerate(classes):
            slopes[i][class_id] = mp.fsum(mp.mpf(float(data["hidden"][i, k]))*mp.mpf(float(direction[k, j]))
                                        for k in range(direction.shape[0]))
    qnorm = mp.mpf(float(core["ridge"])) * mp.fsum(mp.mpf(float(x))**2 for x in direction.ravel())
    protected = mp.fsum(mp.fsum(mp.mpf(float(data["protected_hidden"][i, k]))*mp.mpf(float(direction[k, j]))
                               for k in range(direction.shape[0]))**2
                       for i in range(m) for j in range(direction.shape[1]))
    qnorm += mp.mpf(float(core["beta"])) * protected / m

    def evaluate(alpha):
        a = mp.mpf(float(alpha)) if not isinstance(alpha, mp.mpf) else alpha
        values, gradients, curvatures = [], [], []
        for i in range(n):
            logits = [mp.mpf(float(z[i, j])) + a*slopes[i][j] for j in range(z.shape[1])]
            normalizer = mp.log(mp.fsum(mp.exp(value) for value in logits))
            probabilities = [mp.exp(value-normalizer) for value in logits]
            mean = mp.fsum(probabilities[j]*slopes[i][j] for j in range(z.shape[1]))
            target = int(data["labels"][i])
            values.append(normalizer-logits[target])
            gradients.append(mean-slopes[i][target])
            curvatures.append(mp.fsum(probabilities[j]*(slopes[i][j]-mean)**2 for j in range(z.shape[1])))
        return [mp.fsum(values)/n+a*a*qnorm/2,
                mp.fsum(gradients)/n+a*qnorm, mp.fsum(curvatures)/n+qnorm]
    return evaluate


def main():
    started = time.perf_counter()
    manifest = wire.freeze(EXPECTED)
    source_before = {name: wire.digest((BASE/name).read_bytes()) for name in manifest["files"]}
    scalar_errors, cases, coverage_checks = [], [], []
    for reduced, zero in [(False, False), (True, False), (False, True), (True, True)]:
        problem, packets, data, z, sources = fixture(6719 + int(reduced) + 9*int(zero), reduced, zero)
        core = problem["context"]
        shard_arrays = [owner.packet_arrays(raw) for raw in packets]
        n, m = core["training_rows"], core["protection_rows"]
        assert sorted(i for _, meta in shard_arrays for i in meta["training_indices"]) == list(range(n))
        assert sorted(i for _, meta in shard_arrays for i in meta["protection_indices"]) == list(range(m))
        for arrays, meta in shard_arrays:
            np.testing.assert_array_equal(arrays["hidden"], data["hidden"][meta["training_indices"]])
            np.testing.assert_array_equal(arrays["protected_hidden"], data["protected_hidden"][meta["protection_indices"]])
        coverage_checks.append(dict(reduced=reduced, zero_protection=zero, training_rows=n, protection_rows=m,
                                    owner_counts=[[len(a["hidden"]),len(a["protected_hidden"])] for a,_ in shard_arrays]))
        exact = dense_oracle(problem, data, z, shard_arrays[0][0]["direction"])
        for alpha in [0.0, 0.125, 0.5, 0.73, 1.0]:
            raw = request(problem, 0, alpha)
            responses = [owner.evaluate(packet, raw, sources) for packet in packets]
            result = controller.aggregate(responses, core)
            reference = exact(alpha)
            errors = [float(abs(mp.mpf(result[key])-target))
                      for key,target in zip(("value","derivative","curvature"),reference)]
            assert max(errors) <= 5e-12
            scalar_errors.append(dict(reduced=reduced, zero_protection=zero, alpha=alpha, errors=errors))
        history = []
        while True:
            state = controller.next_step(history, core)
            if state["complete"]:
                break
            raw = request(problem, len(history), state["alpha"])
            responses = [owner.evaluate(packet, raw, sources) for packet in packets]
            for index, response in enumerate(responses):
                controller.validate_response(response, raw, problem, index)
            history.append(controller.aggregate(responses, core))
        assert state["numerical_converged"] and state["gap_upper_diagnostic"] <= core["gap_tolerance"]
        lo, hi = mp.mpf(0), mp.mpf(1)
        if exact(lo)[1] >= 0:
            optimum = lo
        elif exact(hi)[1] <= 0:
            optimum = hi
        else:
            for _ in range(180):
                midpoint = (lo+hi)/2
                if exact(midpoint)[1] < 0:
                    lo = midpoint
                else:
                    hi = midpoint
            optimum = (lo+hi)/2
        actual_gap = exact(state["alpha"])[0] - exact(optimum)[0]
        assert actual_gap >= -mp.mpf("1e-60")
        assert actual_gap <= mp.mpf(state["gap_upper_diagnostic"]) + mp.mpf("5e-14")
        cases.append(dict(reduced=reduced, zero_protection=zero, evaluations=len(history),
                          alpha=state["alpha"], independent_optimum=str(optimum),
                          actual_gap_70_digits=str(actual_gap), reported_ray_gap=state["gap_upper_diagnostic"],
                          completed_alpha_requests=[float.fromhex(event["alpha_hex"]) for event in history]))
    feedback_core = dict(direction_squared=1.0, gap_tolerance=1e-12, max_iterations=64)
    branches = []
    for optimum in (0.25, 0.75):
        history = [dict(alpha_hex=float(a).hex(), derivative=a-optimum, value=0.5*(a-optimum)**2,
                        curvature_lower=1.0) for a in (0.0,1.0,0.5)]
        branches.append(controller.next_step(history, feedback_core)["alpha"])
    assert branches == [0.25,0.75]
    problem, packets, _, _, sources = fixture(6719, True, False)
    raw = request(problem, 3, 0.375)
    responses = [owner.evaluate(packet, raw, sources) for packet in packets]
    refusals = []
    for key, replacement in [("run_id","OTHER_RUN"),("round",2),("alpha_hex",float(0.5).hex()),
                              ("problem_sha256","c"*64),("context_sha256","d"*64),
                              ("request_sha256","e"*64),("packet_sha256","f"*64),
                              ("executed_source_sha256",{})]:
        changed = copy.deepcopy(responses[0]); changed[key] = replacement
        refused(controller.validate_response, changed, raw, problem, 0); refusals.append(key)
    refused(controller.aggregate,[responses[0]],problem["context"])
    refused(controller.aggregate,[responses[0],responses[0]],problem["context"])
    arrays, meta = owner.packet_arrays(packets[0])
    meta["training_indices"][0] = 1
    buffer = io.BytesIO()
    np.savez_compressed(buffer, metadata=np.frombuffer(wire.canonical(meta),dtype=np.uint8), **arrays)
    refused(owner.packet_arrays, buffer.getvalue())
    for flag, value in [("execution_state","unknown"),("unknown_replayed",True)]:
        evidence = {"request_call":{"synthetic":True},"status_result":{"synthetic":True},"read_result":{"synthetic":True}}
        response_raw = wire.canonical(responses[0])
        receipt = dict(schema="pft.physical-ce.transport.v1",owner=0,origin="rog",
                       execution_id="INDEPENDENT_SYNTHETIC_ONLY",execution_state="succeeded",unknown_replayed=False,
                       request_sha256=wire.digest(raw),response_sha256=wire.digest(response_raw),
                       evidence_sha256=wire.digest(wire.canonical(evidence)),
                       application_input_bytes=len(wire.canonical(evidence["request_call"])),
                       application_response_bytes=len(response_raw),roundtrip_wall_seconds=0.01)
        receipt[flag] = value
        refused(controller.validate_transport,receipt,evidence,raw,response_raw,"rog",0); refusals.append(flag)
    source_after = {name: wire.digest((BASE/name).read_bytes()) for name in manifest["files"]}
    assert source_before == source_after == manifest["files"]
    report = dict(schema="pft.independent-physical-ce-checks.v1", source_freeze_sha256=EXPECTED,
                  source_unchanged=True, source_sha256=source_after, scalar_reference_precision_digits=70,
                  scalar_evaluations=len(scalar_errors), maximum_value_derivative_curvature_error=max(max(item["errors"]) for item in scalar_errors),
                  scalar_checks=scalar_errors, adaptive_cases=cases, coverage_checks=coverage_checks,
                  fresh_feedback_branch_results=branches, rejected_identity_and_transport_fields=refusals,
                  malformed_row_coverage_refused=True, missing_owner_refused=True, duplicate_owner_refused=True,
                  actual_gap_comparison_roundoff_allowance=5e-14,
                  real_training_cache_loaded=False, model_loaded=False, remote_execution=False,
                  physical_two_node_execution_claim=False, wall_seconds=time.perf_counter()-started)
    target = ROOT/"audit/INDEPENDENT_PHYSICAL_CE_OWNERS_CHECKS.json"
    target.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({key:report[key] for key in ("scalar_evaluations","maximum_value_derivative_curvature_error",
          "fresh_feedback_branch_results","source_unchanged","wall_seconds")},indent=2))


if __name__ == "__main__":
    main()

