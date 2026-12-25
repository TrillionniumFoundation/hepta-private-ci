"""Single finite qualification; preserves partial rows and failure evidence."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback
import numpy as np
import scipy
import mpmath
from scipy.special import logsumexp


def identity(path):
    b = Path(path).read_bytes()
    return dict(bytes=len(b), sha256=hashlib.sha256(b).hexdigest())


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n")


def reference(trace, beta):
    if beta == 0:
        return float(trace.probability@trace.returns)
    return -float(logsumexp(np.log(trace.probability)-beta*trace.returns))/beta


def main(args):
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).resolve().parent
    upstream = Path(args.upstream).resolve()
    before = {}
    started = time.monotonic_ns()
    cpu_started = time.process_time_ns()
    result = dict(passed=False, optimizer_updates=0, automatic_retry=False,
                  publication=args.publication)
    rows = []
    try:
        if sys.flags.optimize or len(args.publication) != 40 or any(c not in "0123456789abcdef" for c in args.publication):
            raise ValueError("assertions and a fixed Git publication are required")
        freeze_path = source/"SOURCE_FREEZE.json"
        frozen_identity = identity(freeze_path)
        if frozen_identity["sha256"] != args.freeze_sha256:
            raise ValueError("source freeze mismatch")
        before["local/SOURCE_FREEZE.json"] = frozen_identity
        freeze = json.loads(freeze_path.read_text())
        for name, expected in freeze["sources"].items():
            got = identity(source/name)
            if got != expected:
                raise ValueError("changed source: "+name)
            before["local/"+name] = got
        bindings = json.loads((source/"SOURCE_BINDINGS.json").read_text())
        for name, expected in bindings["upstream"].items():
            got = identity(upstream/name)
            if got != {k: expected[k] for k in ("bytes", "sha256")}:
                raise ValueError("changed upstream: "+name)
            before["upstream/"+name] = got
        runtime = dict(python=sys.version.split()[0], numpy=np.__version__,
                       scipy=scipy.__version__, mpmath=mpmath.__version__)
        if runtime != bindings["versions"] or identity(sys.executable) != bindings["python_binary"]:
            raise ValueError("runtime identity mismatch")
        write(output/"ADMISSION.json", dict(source_identities=before, runtime=runtime,
                                           python_binary=identity(sys.executable),
                                           freeze=identity(freeze_path), publication=args.publication))
        sys.path.insert(0, str(source))
        sys.path.insert(0, str(upstream/"tools/hcsn/fixed_upper_closed_loop_20261222"))
        import closed_loop
        import coupled
        import temporal
        import fixed_upper
        from dynamic_portfolio import DynamicPortfolio, risk_value
        modules = [closed_loop, coupled, temporal, fixed_upper]
        if {str(Path(m.__file__).resolve().relative_to(upstream)) for m in modules} != set(bindings["upstream"]):
            raise ValueError("upstream module resolution mismatch")
        body = closed_loop.ClosedLoop(input_size=5, bins=16, delay_bins=4)
        portfolio = DynamicPortfolio(body)
        parameters = portfolio.default_parameters()
        x = np.array([.13, -.07, .21, -.11, .04])
        coordinates = [(k, index) for k in sorted(parameters)
                       for index in np.ndindex(parameters[k].shape)]
        assert len(coordinates) == 107
        coordinates += [("encoded_input", (i,)) for i in range(5)]
        beta_values = (0., 1., 5.)
        totals = dict(forward_evaluations=0, distinct_body_steps=0,
                      scalar_inverse_calls=0, population_linear_solves=0,
                      controller_iterations=0, forward_wall_ns=0)

        def forward(p, encoded):
            t = time.monotonic_ns()
            value = portfolio.forward(p, encoded)
            totals["forward_wall_ns"] += time.monotonic_ns()-t
            totals["forward_evaluations"] += 1
            for key in ("distinct_body_steps", "scalar_inverse_calls",
                        "population_linear_solves", "controller_iterations"):
                totals[key] += value.work[key]
            return value

        baseline = forward(parameters, x)
        reverse_start = time.monotonic_ns()
        gradients = {beta: portfolio.reverse(baseline, beta) for beta in beta_values}
        reverse_wall = time.monotonic_ns()-reverse_start
        for beta, g in gradients.items():
            assert abs(g["value"]-reference(baseline, beta)) <= 2e-12
            assert abs(float(g["risk_tilt"].sum())-1) <= 2e-12
            assert abs(float(g["logits_cotangent"].sum())) <= 2e-12
            assert min(baseline.returns)-2e-12 <= g["value"] <= float(baseline.probability@baseline.returns)+2e-12
        h = 1e-5
        with (output/"COORDINATES.jsonl").open("x") as stream:
            for name, index in coordinates:
                plus = {k: v.copy() for k, v in parameters.items()}
                minus = {k: v.copy() for k, v in parameters.items()}
                xp, xm = x.copy(), x.copy()
                if name == "encoded_input":
                    xp[index] += h; xm[index] -= h
                else:
                    plus[name][index] += h; minus[name][index] -= h
                fp, fm = forward(plus, xp), forward(minus, xm)
                for beta in beta_values:
                    exact = gradients[beta]["encoded_input"][index] if name == "encoded_input" else gradients[beta]["parameters"][name][index]
                    fd = (reference(fp, beta)-reference(fm, beta))/(2*h)
                    error = abs(float(exact)-fd)
                    limit = 2e-9+2e-5*max(abs(float(exact)), abs(fd))
                    row = dict(name=name, index=index, beta=beta, analytic=float(exact),
                               finite_difference=fd, absolute_error=error, limit=limit,
                               passed=error <= limit)
                    rows.append(row); stream.write(json.dumps(row, allow_nan=False)+"\n"); stream.flush()
        assert len(rows) == 336 and all(r["passed"] for r in rows)
        p = np.array([.2, .3, .5])
        for beta in (0., 1e-8, 1., 5.):
            value, tilted, score = risk_value(p, np.full(3, .25), beta)
            assert abs(value-.25) <= 2e-15 and np.max(np.abs(tilted-p)) <= 2e-15 and np.max(np.abs(score)) <= 2e-15
        small, _, _ = risk_value(baseline.probability, baseline.returns, 1e-8)
        mean = float(baseline.probability@baseline.returns)
        variance = float(baseline.probability@((baseline.returns-mean)**2))
        assert abs(small-(mean-.5e-8*variance)) <= 4e-15
        rejects = []
        bad = {k: v.copy() for k, v in parameters.items()}; bad.pop("actor.bias")
        other = DynamicPortfolio(body)
        calls = [lambda: portfolio.forward(parameters, np.zeros(4)),
                 lambda: portfolio.forward(parameters, np.full(5, np.nan)),
                 lambda: portfolio.forward(bad, x),
                 lambda: risk_value(p, np.zeros(3), -1),
                 lambda: risk_value(p, np.zeros(3), 1e-9),
                 lambda: risk_value(p*.5, np.zeros(3), 1),
                 lambda: risk_value(p, np.full(3, 11), 1),
                 lambda: other.reverse(baseline, 1)]
        for index, call in enumerate(calls):
            try:
                call()
            except ValueError as error:
                rejects.append(dict(index=index, reason=str(error)))
            else:
                raise AssertionError("expected rejection: "+str(index))
        assert len(rejects) == 8 and totals["forward_evaluations"] == 225
        result.update(passed=True, parameter_coordinates=107, input_coordinates=5,
                      beta_values=beta_values, coordinate_comparisons=len(rows),
                      maximum_absolute_error=max(r["absolute_error"] for r in rows),
                      maximum_error_to_limit=max(r["absolute_error"]/r["limit"] for r in rows),
                      forward_work=totals, reverse_wall_ns=reverse_wall,
                      reverse_work={str(b): g["work"] for b, g in gradients.items()},
                      probability=baseline.probability.tolist(), outputs=baseline.outputs.tolist(),
                      returns=baseline.returns.tolist(), modeled_costs=portfolio.costs.tolist(),
                      values={str(b): g["value"] for b, g in gradients.items()},
                      negative_rejections=rejects,
                      gradients={str(b): {"parameters": {k: v.tolist() for k, v in g["parameters"].items()},
                                          "encoded_input": g["encoded_input"].tolist(),
                                          "risk_tilt": g["risk_tilt"].tolist(),
                                          "logits_cotangent": g["logits_cotangent"].tolist()}
                                 for b, g in gradients.items()})
    except BaseException as error:
        result.update(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc(),
                      completed_coordinate_rows=len(rows))
        raise
    finally:
        after = {k: identity((source if k.startswith("local/") else upstream)/k.split("/", 1)[1]) for k in before}
        result.update(source_unchanged=before == after, source_before=before, source_after=after,
                      elapsed_ns=time.monotonic_ns()-started, cpu_ns=time.process_time_ns()-cpu_started)
        if before != after:
            result["passed"] = False
        write(output/"RESULT.json", result)
        write(output/"MANIFEST.json", {p.name: identity(p) for p in sorted(output.iterdir()) if p.is_file() and p.name != "MANIFEST.json"})
    if not result["passed"]:
        raise AssertionError("qualification did not pass")
    print(json.dumps({k: result[k] for k in ("passed", "coordinate_comparisons", "maximum_absolute_error", "elapsed_ns")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("upstream", "output", "publication", "freeze-sha256"):
        parser.add_argument("--"+name, required=True)
    main(parser.parse_args())
