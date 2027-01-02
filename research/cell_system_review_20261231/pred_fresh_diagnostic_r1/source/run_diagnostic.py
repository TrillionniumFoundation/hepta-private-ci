"""One bounded fresh-stream diagnostic. Frozen actors are never edited."""
import sys
sys.dont_write_bytecode = True
import argparse
from collections import defaultdict
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import resource
import signal
import time
import traceback
import zipfile

from diagnostic_contract import ARTIFACTS, DECOMPOSITION_COLUMNS, LENGTH, METHODS
from diagnostic_contract import SHAPES, check_output, fresh_inputs, inventories
from diagnostic_contract import oracle_step, proper_losses, sha, summarize, write_json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    protocol_raw = Path(args.protocol).read_bytes()
    if sha(protocol_raw) != args.protocol_sha256:
        raise ValueError("protocol pin mismatch")
    protocol = json.loads(protocol_raw)
    for name, expected in protocol["thread_environment"].items():
        if os.environ.get(name) != expected:
            raise ValueError("frozen numerical thread environment mismatch: " + name)
    before = inventories(root)
    if before != protocol["sources"]:
        raise ValueError("complete source inventory mismatch")
    out = Path(args.output).resolve()
    out.mkdir(parents=True, exist_ok=False)
    counts = {"entered": defaultdict(int), "completed": defaultdict(int)}
    start = time.monotonic()
    start_cpu = time.process_time()
    deadline = start + protocol["budgets"]["main_wall_seconds"]
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("wall deadline")))
    signal.setitimer(signal.ITIMER_REAL, protocol["budgets"]["main_wall_seconds"])
    cpu_soft, cpu_hard = protocol["budgets"]["process_cpu_seconds"], protocol["budgets"]["process_cpu_hard_seconds"]
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_soft, cpu_hard))
    resource.setrlimit(resource.RLIMIT_AS, (protocol["budgets"]["address_space_bytes"],)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (64*1024*1024,)*2)

    def call(name, function, *values):
        maximum = protocol["maximum_calls"][name]
        if counts["entered"][name] >= maximum:
            raise ValueError("call budget exceeded: " + name)
        counts["entered"][name] += 1
        result = function(*values)
        counts["completed"][name] += 1
        return result

    def bounded():
        if time.monotonic() >= deadline:
            raise TimeoutError("wall deadline")
        check_output(out)

    try:
        import numpy as np
        from tools.hcsn.regime_belief_20261231.model import RegimeBelief, RUNTIME_ID
        if RUNTIME_ID != protocol["validation"]["original_runtime_id"]:
            raise ValueError("original runtime identity changed")
        write_json(out/"INTENT.json", dict(protocol_sha256=sha(protocol_raw), source_before=before,
                   python=sys.version, numpy=np.__version__, pid=os.getpid(), monotonic_start=start))
        write_json(out/"PROTOCOL.json", protocol)
        models = []
        for filename, expected_hash, identity in ARTIFACTS:
            raw = (root/"weights"/filename).read_bytes()
            if sha(raw) != expected_hash:
                raise ValueError("original weight bytes changed")
            model = call("actor_load", RegimeBelief.loads, raw)
            if model.identity != identity or len(model.bank.prior) != 12:
                raise ValueError("original model identity changed")
            models.append(model)
        for name in models[0].arrays():
            if name != "reset" and not np.array_equal(models[0].arrays()[name], models[1].arrays()[name]):
                raise ValueError("control differs outside frozen reset word")
        if [float(m.reset[0]) for m in models] != [1/128, 0.0]:
            raise ValueError("reset pair mismatch")
        inputs = call("fresh_input_generation", fresh_inputs)
        with (out/"INPUTS.jsonl").open("x", encoding="utf-8") as stream:
            for row in inputs:
                stream.write(json.dumps(row, sort_keys=True, allow_nan=False)+"\n")
            stream.flush()
            os.fsync(stream.fileno())
        arrays = {name: np.lib.format.open_memmap(out/(name+".npy"), mode="w+", dtype="<f8", shape=shape)
                  for name, shape in SHAPES.items()}
        for value in arrays.values():
            value.fill(np.nan)
        records, maximum_residual = [], 0.0
        maximum_readout_domain_error = maximum_readout_normalization_error = 0.0
        for row_index, row in enumerate(inputs):
            observations, truths = row["observations"], row["latent_truth"]
            hazard = Fraction(1, row["hazard_denominator"])
            q, oracle_metrics = Fraction(1, 2), defaultdict(float)
            arrays["oracle_posterior"][row_index, 0] = float(q)
            for cursor, (observation, truth) in enumerate(zip(observations, truths)):
                forecast, q = call("exact_oracle_step", oracle_step, q, observation, cursor, hazard)
                arrays["oracle_forecast"][row_index, cursor] = float(forecast)
                arrays["oracle_posterior"][row_index, cursor+1] = float(q)
                for target, probability, label in (("observation", float(forecast), observation), ("latent", float(q), truth)):
                    nll, brier = proper_losses(probability, label)
                    oracle_metrics[target+"_nll"] += nll/LENGTH
                    oracle_metrics[target+"_brier"] += brier/LENGTH
                oracle_metrics["latent_accuracy"] += int((q > Fraction(1, 2)) == (truth == 1))/LENGTH
            oracle_metrics["terminal_accuracy"] = int((q > Fraction(1, 2)) == (truths[-1] == 1))
            metrics = {"oracle": dict(oracle_metrics)}
            for method_index, (name, model) in enumerate(zip(METHODS, models)):
                state = call("actor_initial", model.initial)
                arrays["log_joint"][method_index, row_index, 0] = state.log_joint
                p = model.bank.emission[:, 1, 0].astype(np.float64)
                h = model.bank.transition[:, 1, 0].astype(np.float64)
                pi = model.regime_prior.astype(np.float64)
                pi = pi/pi.sum()
                tally = defaultdict(float)
                for cursor, (observation, truth) in enumerate(zip(observations, truths)):
                    forecast = call("actor_forecast", model.forecast_plus, state)
                    joint = np.exp(state.log_joint)
                    weights = joint.sum(axis=1)
                    signed = joint[:, 0]-joint[:, 1]
                    mu = float(signed.sum())
                    gamma = (2*p-1)*(1-2*h) if cursor else 2*p-1
                    rho = float(model.reset[0]) if cursor else 0.0
                    wg, wgm, pg = float(weights@gamma), float(signed@gamma), float(pi@gamma)
                    covariance = wgm-wg*mu
                    gain = (1-rho)*wg+rho*pg
                    marginal, covariance_term = gain*mu, (1-rho)*covariance
                    observation_mean = marginal+covariance_term
                    residual = observation_mean-(2*forecast-1)
                    maximum_residual = max(maximum_residual, abs(residual))
                    if abs(residual) > 1e-12:
                        raise ValueError("decomposition tolerance exceeded")
                    arrays["decomposition"][method_index, row_index, cursor] = (
                        mu, wg, wgm, covariance, pg, gain, marginal, covariance_term, observation_mean, residual)
                    arrays["forecast"][method_index, row_index, cursor] = forecast
                    state, _ = call("actor_step", model.step, observation, state)
                    output = call("actor_outputs", model.outputs, state)
                    domain_error = max(0.0, -float(output.min()), float(output.max())-1)
                    normalization_error = abs(float(output.sum())-1)
                    maximum_readout_domain_error = max(maximum_readout_domain_error, domain_error)
                    maximum_readout_normalization_error = max(maximum_readout_normalization_error, normalization_error)
                    if (not np.isfinite(output).all() or domain_error > 1e-12
                            or normalization_error > 1e-12):
                        raise ValueError("probability readout domain")
                    arrays["outputs"][method_index, row_index, cursor] = output
                    arrays["log_joint"][method_index, row_index, cursor+1] = state.log_joint
                    nll, brier = proper_losses(forecast, observation)
                    tally["observation_nll"] += nll/LENGTH
                    tally["observation_brier"] += brier/LENGTH
                    label_axis = 0 if truth == 1 else 1
                    tally["latent_nll"] -= float(np.logaddexp.reduce(state.log_joint[:, label_axis]))/LENGTH
                    tally["latent_brier"] += (float(output[0])-int(truth == 1))**2/LENGTH
                    tally["latent_accuracy"] += int((output[0] > output[1]) == (truth == 1))/LENGTH
                tally["terminal_accuracy"] = int((output[0] > output[1]) == (truths[-1] == 1))
                metrics[name] = dict(tally)
            records.append(dict(family=row["family"], pair=row["pair"], seed=row["seed"], mirror=row["mirror"],
                                metrics=metrics, oracle_terminal_fraction=[str(q.numerator), str(q.denominator)]))
            if (row_index+1) % 16 == 0:
                for value in arrays.values():
                    value.flush()
                bounded()
        for value in arrays.values():
            value.flush()
            if not np.isfinite(value).all():
                raise ValueError("incomplete or nonfinite array")
        with (out/"RECORDS.jsonl").open("x", encoding="utf-8") as stream:
            for record in records:
                stream.write(json.dumps(record, sort_keys=True, allow_nan=False)+"\n")
        from verify_diagnostic import verify_saved
        verification = verify_saved(root, out, call)
        if (verification["maximum_readout_domain_error"] != maximum_readout_domain_error
                or verification["maximum_readout_normalization_error"] != maximum_readout_normalization_error):
            raise ValueError("saved readout numerical bounds differ")
        write_json(out/"SAVED_CHECK.json", verification)
        result = dict(schema="hepta.pred-fresh-joint.result.v1", accepted_diagnostic=True,
                      production_adoption=False, original_r1_status="UNKNOWN_UNCHANGED",
                      original_ten_family_gates_changed=False, records=len(records), independent_seed_pairs=128,
                      supplied_observations=16384, maximum_decomposition_residual=maximum_residual,
                      maximum_readout_domain_error=maximum_readout_domain_error,
                      maximum_readout_normalization_error=maximum_readout_normalization_error,
                      original_runtime_id=RUNTIME_ID, thread_environment=protocol["thread_environment"],
                      methods=METHODS, decomposition_columns=DECOMPOSITION_COLUMNS,
                      families=summarize(records), actual_call_counts=counts,
                      main_wall_seconds=time.monotonic()-start, main_cpu_seconds=time.process_time()-start_cpu,
                      input_sha256=sha((out/"INPUTS.jsonl").read_bytes()),
                      limits="Two previously known synthetic families, fresh seeds; oracle has true parameters; no HCSN fast rerun or ten-family adoption qualification.")
        write_json(out/"RESULT.json", result)
        if inventories(root) != before:
            raise ValueError("source changed during run")
        for name, expected in protocol["maximum_calls"].items():
            if counts["entered"][name] != expected or counts["completed"][name] != expected:
                raise ValueError("incomplete frozen work: "+name)
        write_json(out/"MANIFEST.json", inventories(out))
        with zipfile.ZipFile(out/"RAW.zip", "x", compression=zipfile.ZIP_STORED) as archive:
            for path in sorted(out.iterdir()):
                if path.name != "RAW.zip":
                    archive.write(path, path.name)
        with zipfile.ZipFile(out/"RAW.zip") as archive:
            if archive.testzip() is not None:
                raise ValueError("archive CRC failure")
            for path in sorted(out.iterdir()):
                if path.name != "RAW.zip" and archive.read(path.name) != path.read_bytes():
                    raise ValueError("archive byte mismatch")
        for path in sorted(out.iterdir()):
            with path.open("rb") as stream:
                os.fsync(stream.fileno())
        bounded()
        receipt = dict(status="completed", archive_sha256=sha((out/"RAW.zip").read_bytes()),
                       archive_bytes=(out/"RAW.zip").stat().st_size, total_bytes=check_output(out),
                       main_wall_seconds=time.monotonic()-start, main_cpu_seconds=time.process_time()-start_cpu,
                       actual_call_counts=counts, source_unchanged=True, protocol_sha256=sha(protocol_raw))
        write_json(out/"TERMINAL.json", receipt)
        bounded()
        signal.setitimer(signal.ITIMER_REAL, 0)
        print(json.dumps(receipt, sort_keys=True, allow_nan=False), flush=True)
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        failure = dict(status="failed", error=repr(error), trace=traceback.format_exc(),
                       actual_call_counts=counts, main_wall_seconds=time.monotonic()-start,
                       main_cpu_seconds=time.process_time()-start_cpu)
        write_json(out/"FAILURE.json", failure)
        raise


if __name__ == "__main__":
    main()
