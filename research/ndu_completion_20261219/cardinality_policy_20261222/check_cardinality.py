"""Independent Fraction enumeration for the bounded conditional action kernel."""
import argparse
from fractions import Fraction as Q
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys
import time
import traceback


TOLERANCE = 5e-12
PLAN = dict(configurations=63, admissible_masks=963, gradient_coordinates=5175,
            sampled_paths=189, completion_chains=64, rejection_cases=16,
            counterexamples=3, model_forwards=0, optimizer_updates=0)


def identity(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("ordinary frozen file required")
    data = path.read_bytes()
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def verify(root):
    freeze = json.loads((root / "SOURCE_FREEZE.json").read_text())
    if freeze["schema"] != "hepta.ndu.cardinality-freeze.v1":
        raise ValueError("wrong freeze schema")
    expected = freeze["sources"]
    if any(Path(name).name != name for name in expected):
        raise ValueError("nonlocal source name")
    actual = {name: identity(root / name) for name in expected}
    if actual != expected or {p.name for p in root.glob("*.py")} != {n for n in expected if n.endswith(".py")}:
        raise ValueError("source identity or Python closure changed")
    return dict(sources=actual, freeze=identity(root / "SOURCE_FREEZE.json"))


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def reference(probabilities, minimum):
    # Enumerate product masses directly. No suffix table or candidate calls.
    atoms = []
    for mask in itertools.product((0, 1), repeat=len(probabilities)):
        mass = math.prod(p if bit else 1-p for bit, p in zip(mask, probabilities))
        if sum(mask) >= minimum:
            atoms.append((mask, mass))
    normalizer = sum((mass for _, mass in atoms), Q(0))
    normalizer_score = []
    for i, p in enumerate(probabilities):
        others = probabilities[:i] + probabilities[i+1:]
        mass = Q(0)
        for mask in itertools.product((0, 1), repeat=len(others)):
            if sum(mask) == minimum-1:
                mass += math.prod(q if bit else 1-q for bit, q in zip(mask, others))
        normalizer_score.append(p*(1-p)*mass/normalizer)
    rows = []
    for mask, mass in atoms:
        score = [Q(bit)-p-z for bit, p, z in zip(mask, probabilities, normalizer_score)]
        reward = Q(7, 11) + sum((Q((i+1)*bit, len(mask)+1) for i, bit in enumerate(mask)), Q(0))
        reward -= Q(sum(mask)**2, 2*len(mask)+1)
        rows.append(dict(mask=mask, probability=mass/normalizer, score=score, reward=reward))
    return normalizer, rows


def check_numeric(actual, expected, context, errors):
    delta = abs(float(actual)-float(expected))
    if not math.isfinite(float(actual)) or delta > TOLERANCE:
        raise AssertionError(dict(context=context, actual=float(actual), expected=str(expected), delta=delta))
    errors.append(delta)


def qualifications(torch, kernel, output):
    errors, samples, completions, rejections = [], [], [], []
    counts = dict(configurations=0, admissible_masks=0, gradient_coordinates=0, sampled_paths=0)
    for n in range(1, 7):
        profiles = ([Q(1, 4)]*n, [Q(1, 2)]*n, [Q((i % 3)+1, 4) for i in range(n)])
        for profile, probabilities in enumerate(profiles):
            for minimum in range(1, n+1):
                label = f"n{n}.profile{profile}.k{minimum}"
                z, expected = reference(list(probabilities), minimum)
                p = torch.tensor([float(x) for x in probabilities], dtype=torch.float64)
                logits = torch.logit(p).detach().requires_grad_(True)
                contract = kernel.prepare(logits, minimum)
                if contract["dynamic_program_cells"] != n*minimum:
                    raise AssertionError("DP inventory mismatch")
                check_numeric(contract["tail"][0][minimum].detach(), math.log(float(z)), label+".logZ", errors)
                live, recorded, expectation = [], [], [0.0]*n
                objective = logits.sum()*0
                for row in expected:
                    mask = torch.tensor(row["mask"], dtype=torch.bool)
                    logp = kernel.log_probability(contract, mask)
                    derivative = torch.autograd.grad(logp, logits, retain_graph=True)[0]
                    weight = float(logp.detach().exp())
                    check_numeric(weight, row["probability"], label+".mass", errors)
                    for i, value in enumerate(derivative.detach().tolist()):
                        check_numeric(value, row["score"][i], label+f".score{i}", errors)
                        expectation[i] += weight*value
                    objective = objective + logp.exp()*float(row["reward"])
                    live.append(weight)
                    recorded.append(dict(mask=list(row["mask"]), probability=str(row["probability"]),
                                         actual_probability=weight, score=[str(v) for v in row["score"]],
                                         actual_score=derivative.detach().tolist(), reward=str(row["reward"])))
                objective_gradient = torch.autograd.grad(objective, logits)[0].tolist()
                expected_gradient = [sum((row["probability"]*row["reward"]*row["score"][i]
                                          for row in expected), Q(0)) for i in range(n)]
                check_numeric(sum(live), 1, label+".normalization", errors)
                for i in range(n):
                    check_numeric(expectation[i], 0, label+".score_mean", errors)
                    check_numeric(objective_gradient[i], expected_gradient[i], label+".reward_gradient", errors)
                record = dict(name=label, p=[str(v) for v in probabilities], minimum=minimum,
                              normalizer=str(z), atoms=recorded, expected_score=expectation,
                              reward_gradient=objective_gradient,
                              exact_reward_gradient=[str(v) for v in expected_gradient])
                with (output / "cases.jsonl").open("a") as stream:
                    stream.write(json.dumps(record, sort_keys=True, allow_nan=False)+"\n")
                high = math.nextafter(1.0, 0.0)
                tables = ([0.0]*n, [high]*n, [(2*i+1)/(2*n) for i in range(n)])
                exact_by_mask = {row["mask"]: row["probability"] for row in expected}
                for table_index, table in enumerate(tables):
                    result = kernel.sample(contract, torch.tensor(table, dtype=torch.float64))
                    selected = tuple(int(v) for v in result["mask"].tolist())
                    if sum(selected) < minimum or result["uniform_slots"] != n:
                        raise AssertionError("inadmissible sampled mask or hidden retry")
                    chain = math.prod(p if bit else 1-p for bit, p in zip(selected, result["conditional_yes_probabilities"]))
                    check_numeric(chain, exact_by_mask[selected], label+".chain", errors)
                    check_numeric(float(result["log_probability"].detach().exp()), exact_by_mask[selected], label+".sample_logp", errors)
                    samples.append(dict(name=label, table=table_index, uniforms=table, mask=list(selected),
                                        chain_probability=chain, exact_probability=str(exact_by_mask[selected]),
                                        conditional_yes=result["conditional_yes_probabilities"]))
                counts["configurations"] += 1
                counts["admissible_masks"] += len(expected)
                counts["gradient_coordinates"] += n*len(expected)
                counts["sampled_paths"] += 3
    for n in range(1, 9):
        for forwards in range(1, 9):
            active, left, history = n, forwards, []
            while active:
                minimum = kernel.remaining_minimum(active, left)
                logits = torch.zeros(active, dtype=torch.float64)
                start = time.perf_counter_ns()
                result = kernel.sample(kernel.prepare(logits, minimum), torch.full((active,), math.nextafter(1., 0.), dtype=torch.float64))
                elapsed = time.perf_counter_ns()-start
                selected = int(result["mask"].sum())
                if selected < minimum or elapsed < 0:
                    raise AssertionError("completion transition violated")
                history.append(dict(active=active, left=left, minimum=minimum, selected=selected,
                                    elapsed_ns=elapsed, uniform_slots=result["uniform_slots"],
                                    dynamic_program_cells=result["dynamic_program_cells"]))
                active, left = active-selected, left-1
            if len(history) > forwards or kernel.remaining_minimum(active, left) != 0:
                raise AssertionError("completion exceeded admitted forward count")
            completions.append(dict(initial_positions=n, initial_forwards=forwards, history=history))
    f64, valid = torch.float64, torch.zeros(2, dtype=torch.float64)
    contract = kernel.prepare(valid, 1)
    bad = [
        ("minimum_zero", lambda: kernel.prepare(valid, 0)),
        ("minimum_too_large", lambda: kernel.prepare(valid, 3)),
        ("minimum_noninteger", lambda: kernel.prepare(valid, 1.0)),
        ("empty_logits", lambda: kernel.prepare(torch.zeros(0, dtype=f64), 1)),
        ("wrong_dtype", lambda: kernel.prepare(valid.float(), 1)),
        ("nan_logits", lambda: kernel.prepare(torch.tensor([float("nan")], dtype=f64), 1)),
        ("infinite_logits", lambda: kernel.prepare(torch.tensor([float("inf")], dtype=f64), 1)),
        ("wrong_uniform_shape", lambda: kernel.sample(contract, torch.zeros(1, dtype=f64))),
        ("gradient_uniform", lambda: kernel.sample(contract, valid.clone().requires_grad_(True))),
        ("unit_uniform", lambda: kernel.sample(contract, torch.ones(2, dtype=f64))),
        ("negative_uniform", lambda: kernel.sample(contract, torch.full((2,), -0.1, dtype=f64))),
        ("nan_uniform", lambda: kernel.sample(contract, torch.full((2,), float("nan"), dtype=f64))),
        ("empty_mask", lambda: kernel.log_probability(contract, torch.zeros(2, dtype=torch.bool))),
        ("mask_dtype", lambda: kernel.log_probability(contract, torch.ones(2, dtype=torch.int64))),
        ("no_forward_budget", lambda: kernel.remaining_minimum(1, 0)),
        ("lost_float_support", lambda: kernel.sample(kernel.prepare(torch.tensor([1000., 0.], dtype=f64), 1), valid)),
    ]
    for name, action in bad:
        try:
            action()
        except ValueError as error:
            rejections.append(dict(name=name, exception=type(error).__name__, message=str(error)))
        else:
            raise AssertionError("required rejection missing: "+name)
    _, k1 = reference([Q(1, 2), Q(1, 2)], 1)
    _, k2 = reference([Q(1, 2), Q(1, 2)], 2)
    naive = sum((r["probability"]*(r["mask"][0]-Q(1, 2)) for r in k1), Q(0))
    forced_wrong = sum((r["probability"]*(r["mask"][0]-Q(1, 2)) for r in k2), Q(0))
    fallback, conditional = [Q(1, 2), Q(1, 4), Q(1, 4)], [Q(1, 3)]*3
    total_variation = sum(abs(a-b) for a, b in zip(fallback, conditional))/2
    if naive != Q(1, 6) or forced_wrong != Q(1, 2) or k2[0]["score"] != [0, 0] or total_variation != Q(1, 6):
        raise AssertionError("counterexample changed")
    negatives = [dict(name="omitted_normalizer", expected_score="0", wrong_score=str(naive)),
                 dict(name="forced_final_action", expected_score="0", wrong_score=str(forced_wrong)),
                 dict(name="empty_to_argmax_fallback", conditional=[str(v) for v in conditional],
                      fallback=[str(v) for v in fallback], total_variation=str(total_variation))]
    counts.update(completion_chains=len(completions), rejection_cases=len(rejections), counterexamples=len(negatives),
                  model_forwards=0, optimizer_updates=0)
    if counts != PLAN:
        raise AssertionError(dict(expected=PLAN, actual=counts))
    write(output / "SAMPLES.json", samples)
    write(output / "COMPLETION.json", completions)
    write(output / "NEGATIVE.json", dict(rejections=rejections, counterexamples=negatives))
    return dict(counts=counts, numeric_comparisons=len(errors), max_absolute_error=max(errors),
                tolerance=TOLERANCE, scope="CPU action kernel only; no model quality or end-to-end deadline claim")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--publication", required=True)
    args = parser.parse_args()
    if len(args.publication) != 40 or any(c not in "0123456789abcdef" for c in args.publication):
        raise ValueError("publication SHA required")
    root, output = Path(__file__).resolve().parent, Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    start, code = time.perf_counter_ns(), 1
    result = dict(schema="hepta.ndu.cardinality-qualification.v1", passed=False, plan=PLAN, publication=args.publication)
    try:
        result["identity_before"] = verify(root)
        sys.path.insert(0, str(root))
        import torch
        import cardinality_policy as kernel
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        result["environment"] = dict(python=sys.version, torch=torch.__version__, threads=torch.get_num_threads(),
                                     torch_file=identity(Path(torch.__file__)), executable=str(Path(sys.executable).resolve()))
        result["qualification"] = qualifications(torch, kernel, output)
        result["identity_after"] = verify(root)
        if result["identity_after"] != result["identity_before"]:
            raise AssertionError("source identities changed")
        result["passed"], code = True, 0
    except BaseException:
        result["failure"] = traceback.format_exc()
        (output / "FAILED.txt").write_text(result["failure"])
    result["elapsed_ns"] = time.perf_counter_ns()-start
    write(output / "RESULT.json", result)
    write(output / "MANIFEST.json", {str(p.relative_to(output)): identity(p)
                                     for p in sorted(output.rglob("*")) if p.is_file()})
    print(json.dumps(dict(passed=result["passed"], exit_code=code)), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
