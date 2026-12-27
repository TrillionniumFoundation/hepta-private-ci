"""Frozen finite-map derivative, state-seam and simultaneity qualification."""

import argparse
import hashlib
import json
import platform
import time
import traceback
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from .adjoint import backward
from .model import Network, initial, rollout, save, resume
from .qualify_common import fixture, cotangents, pack, pack_gradient, score, NAMES


def serial(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(type(value).__name__)


def sources():
    root = Path(__file__).parent
    paths = [root / name for name in (
        "__init__.py", "model.py", "adjoint.py", "qualify.py", "qualify_common.py", "protocol_v1.json")]
    paths += [root.parent / "streaming_renewal" / name for name in (
        "__init__.py", "state.py", "transition.py", "adjoint.py")]
    paths += [root.parent.parent / "hcsn_moving_boundary_20261218" / name for name in (
        "moving_boundary.py", "renewal_transport.py", "aggregate_renewal/forward.py",
        "aggregate_renewal/manual.py", "renewal_vjp/manual.py")]
    return {str(p.relative_to(root.parent.parent)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(paths)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    protocol_bytes = Path(__file__).with_name("protocol_v1.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    (out / "protocol.json").write_bytes(protocol_bytes)
    before = sources()
    (out / "sources_before.json").write_text(json.dumps(before, indent=2) + "\n")
    records, failure, start = [], None, time.time()

    def emit(name, passed, **values):
        data = {"name": name, "passed": bool(passed), **values}
        file = f"{len(records):03d}_{name}.json"
        (out / file).write_text(json.dumps(data, indent=2, default=serial, allow_nan=False) + "\n")
        records.append({"name": name, "passed": bool(passed), "file": file})
        print(json.dumps({"name": name, "passed": bool(passed)}), flush=True)

    try:
        with threadpool_limits(limits=1):
            for steps in protocol["cases"]:
                net, b, u = fixture(protocol, steps)
                upstream, terminal = cotangents(net, steps)
                result = rollout(net, initial(net, b), u, record=True)
                gradient = backward(result["tape"], upstream, terminal)
                vector, analytic = pack(net, b, u), pack_gradient(gradient)
                for epsilon in protocol["finite_difference_steps"]:
                    minus, plus = [], []
                    for i in range(len(vector)):
                        direction = np.zeros_like(vector)
                        direction[i] = epsilon
                        minus.append(score(net, vector - direction, steps, upstream, terminal))
                        plus.append(score(net, vector + direction, steps, upstream, terminal))
                    numeric = (np.array(plus) - minus) / (2 * epsilon)
                    error = np.abs(numeric - analytic)
                    allowed = (protocol["gradient_absolute_tolerance"]
                               + protocol["gradient_relative_tolerance"] * np.abs(numeric))
                    emit(f"cold_fd_{steps}_{epsilon:g}", np.all(error <= allowed),
                         epsilon=epsilon, vector=vector, analytic=analytic, numeric=numeric,
                         objective_minus=minus, objective_plus=plus, maximum_error=error.max(),
                         pack_order=[*NAMES, "physical", "initial_boundary", "inputs"])
                cut = net.models[0].profile.quadrature.delay_steps + 1
                first = rollout(net, initial(net, b), u[:cut], record=True)
                encoded = save(net, first["state"])
                second = rollout(net, resume(net, encoded), u[cut:], record=True)
                suffix = backward(second["tape"], upstream[cut:], terminal)
                prefix = backward(first["tape"], upstream[:cut], suffix["state"])
                joined = {"controller": {k: prefix["controller"][k] + suffix["controller"][k]
                                          for k in NAMES},
                          "physical": prefix["physical"] + suffix["physical"],
                          "inputs": np.concatenate((prefix["inputs"], suffix["inputs"])),
                          "state": prefix["state"]}
                split_gradient = pack_gradient(joined)
                joined_j = np.concatenate((first["intensity"], second["intensity"]))
                forward_error = float(np.max(np.abs(joined_j - result["intensity"])))
                gradient_error = float(np.max(np.abs(split_gradient - analytic)))
                emit(f"checkpoint_chain_{steps}",
                     forward_error <= protocol["forward_absolute_tolerance"]
                     and gradient_error <= protocol["chain_absolute_tolerance"],
                     cut=cut, checkpoint=encoded, whole_intensity=result["intensity"],
                     joined_intensity=joined_j, analytic=analytic, split=split_gradient,
                     forward_error=forward_error, gradient_error=gradient_error)
                detached = pack_gradient(backward(result["tape"], upstream, terminal, stop_messages=True))
                delta = float(np.max(np.abs(detached - analytic)))
                emit(f"detached_message_control_{steps}", delta > protocol["control_minimum_difference"],
                     analytic=analytic, detached=detached, maximum_difference=delta)
                order = np.arange(len(net.models))[::-1]
                permuted = Network(tuple(net.models[i] for i in order),
                    net.boundary_weights[np.ix_(order, order)], net.flux_weights[np.ix_(order, order)],
                    net.input_weights[order], net.bias[order], net.velocity[order],
                    net.anchors[order], net.scales[order])
                swapped = rollout(permuted, initial(permuted, b[order]), u)
                error = float(max(np.max(np.abs(swapped[key] - result[key][:, order]))
                                  for key in ("intensity", "boundary")))
                emit(f"permutation_{steps}", error <= protocol["forward_absolute_tolerance"],
                     original_intensity=result["intensity"], permuted_intensity=swapped["intensity"],
                     original_boundary=result["boundary"], permuted_boundary=swapped["boundary"],
                     order=order, maximum_error=error)
                oracle = {"steps": steps, "inputs": u, "vector": vector, "gradient": analytic,
                          "intensity": result["intensity"], "boundary": result["boundary"],
                          "terminal": [{k: getattr(s, k) for k in ("density", "queue", "count", "boundary")}
                                       for s in result["state"].cells]}
                (out / f"oracle_{steps}.json").write_text(json.dumps(oracle, default=serial) + "\n")
    except Exception as exc:
        failure = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        (out / "failure.json").write_text(json.dumps(failure, indent=2) + "\n")
    after = sources()
    passed = failure is None and bool(records) and all(r["passed"] for r in records) and before == after
    summary = {"passed": passed, "records": records, "failure": failure,
               "sources_before": before, "sources_after": after,
               "elapsed_seconds": time.time() - start, "python": platform.python_version(),
               "numpy": np.__version__, "timing_scope": "qualification receipt, not speed comparison"}
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({"passed": passed, "records": len(records), "failure": failure}), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
