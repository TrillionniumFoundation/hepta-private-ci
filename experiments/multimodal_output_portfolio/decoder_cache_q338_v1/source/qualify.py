"""One frozen paired source/gradient qualification; no training or natural data."""
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback
START = time.monotonic()
import torch
import support
support.START = START

from cache import enumerate_cached
from experiments.multimodal_output_portfolio.initial_state_hcsn_20261228.model import InitialStatePortfolio
from support import (COUNTS, LIMITS, LinearObserver, charge, comparison,
                     deadline, objective, parameter_pins, require, tensor_pin)

BATCH, DIMENSION, WIDTH = 8, 768, 12
SEEDS = (2801, 2802)
ARMS = ("ndu", "rn", "fixed_mu")
OUT = {"schema": "ndu.original-decoder-cache.qualifier.v1", "complete": False,
       "first_error": None, "cleanup_errors": [], "phase": "start", "cases": [],
       "initializations": [], "checks": [], "updates": 0,
       "fixture": "deterministic synthetic feature-shape fixture, not natural C7FA",
       "tolerances": {"atol": 2e-12, "rtol": 2e-11},
       "scope": "same 21 paths and fixed paired-example objectives; no action pruning"}


def fixture():
    grid = torch.arange(BATCH * 4 * DIMENSION, dtype=torch.float64).reshape(BATCH, 4, DIMENSION)
    features = ((grid.remainder(101) - 50) / (50 * math.sqrt(DIMENSION))).contiguous()
    target = (features.roll(17, -1) * 0.75 + 0.002).contiguous()
    observed = torch.tensor([0, 1, 2, 3, 0, 1, 2, 3], dtype=torch.int64)
    return features, target, observed


def construct(seed, implementation):
    charge("initializations_attempted")
    model = InitialStatePortfolio(DIMENSION, WIDTH, seed).double()
    with torch.no_grad():
        for layer in model.readouts:
            layer.weight.div_(math.sqrt(DIMENSION))
            layer.bias.div_(math.sqrt(DIMENSION))
    charge("initializations_completed")
    pins = parameter_pins(model)
    require(len(pins) == 29, "29 parameter tensors", OUT["checks"])
    require(sum(p.numel() for p in model.parameters()) == 126118,
            "126118 original parameters", OUT["checks"])
    OUT["initializations"].append({"seed": seed, "implementation": implementation, "pins": pins})
    return model, pins


def run_pass(model, features, target, observed, implementation, arm, record):
    deadline()
    model.zero_grad(set_to_none=True)
    input_leaf = features.clone().requires_grad_(True)
    observer = LinearObserver(model)
    primary = None
    try:
        observer.attach()
        record["stage"] = "forward"
        charge("forwards_attempted")
        started = time.monotonic()
        predictions, paths = (model.enumerate(input_leaf, observed) if implementation == "original"
                              else enumerate_cached(model, input_leaf, observed))
        record["forward_seconds"] = time.monotonic() - started
        charge("forwards_completed")
        expected = (118, 12909608, 521000) if implementation == "original" else (58, 4062248, 152360)
        require((len(observer.calls), observer.weight_macs, observer.bias_adds) == expected,
                implementation + " actual Linear work", record["checks"])
        require(predictions.shape == (8, 21, 4, 768) and paths.shape == (8, 21),
                "original output shapes", record["checks"])
        value = objective(predictions, paths, observer.logits, target, observed, arm)
        require(bool(torch.isfinite(value)), "finite objective", record["checks"])
        record["value"] = float(value.detach())
        record["stage"] = "backward"
        charge("backwards_attempted")
        charge("backward_weight_mac_reserve", 2 * observer.weight_macs)
        started = time.monotonic()
        value.backward()
        record["backward_seconds"] = time.monotonic() - started
        charge("backwards_completed")
        grads = {name: None if p.grad is None else p.grad.detach().clone()
                 for name, p in model.named_parameters()}
        none = sorted(name for name, value in grads.items() if value is None)
        expected_none = ["actor.bias", "actor.weight"] if arm == "fixed_mu" else []
        require(none == expected_none, "objective-specific parameter gradient support", record["checks"])
        require(input_leaf.grad is not None, "public input gradient exists", record["checks"])
        hidden = (1 - torch.nn.functional.one_hot(observed, 4)).bool()
        require(bool((input_leaf.grad[hidden] == 0).all()),
                "unobserved model input gradient is zero with fixed target", record["checks"])
        record["none_gradients"] = none
        record["stage"] = "complete"
        return {"predictions": predictions.detach(), "paths": paths.detach(),
                "logits": torch.stack(observer.logits).detach(), "value": value.detach().reshape(1),
                "input_gradient": input_leaf.grad.detach().clone(), "gradients": grads}
    except BaseException as error:
        primary = error
        raise
    finally:
        record["linear_calls"] = observer.calls
        record["actual_weight_macs"] = observer.weight_macs
        record["actual_bias_adds"] = observer.bias_adds
        cleanup_errors = observer.close()
        record["cleanup_errors"] = cleanup_errors
        if cleanup_errors:
            OUT["cleanup_errors"].extend(cleanup_errors)
            if primary is None:
                raise RuntimeError("Linear hook cleanup failed: " + cleanup_errors[0]["message"])


def run():
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    OUT["runtime"] = {"python": sys.version, "torch": torch.__version__,
                      "threads": torch.get_num_threads(), "interop_threads": torch.get_num_interop_threads()}
    require(torch.__version__ == "2.9.1+cpu", "qualified CPU torch version", OUT["checks"])
    features, target, observed = fixture()
    OUT["fixture_pins"] = {"features": tensor_pin(features), "target": tensor_pin(target),
                           "observed": tensor_pin(observed)}
    for seed in SEEDS:
        OUT["current_seed"] = seed
        original, original_initial = construct(seed, "original")
        cached, cached_initial = construct(seed, "cached")
        require(original_initial == cached_initial, "paired initial parameters", OUT["checks"])
        for arm in ARMS:
            OUT["current_arm"] = arm
            case = {"seed": seed, "arm": arm, "complete": False, "passes": [], "checks": []}
            OUT["cases"].append(case)
            observations = []
            for implementation, model in (("original", original), ("cached", cached)):
                record = {"implementation": implementation, "stage": "begin", "checks": []}
                case["passes"].append(record)
                observations.append(run_pass(model, features, target, observed, implementation, arm, record))
            left, right = observations
            for name in ("predictions", "paths", "logits", "value", "input_gradient"):
                comparison(left[name], right[name], name, case["checks"])
            require(torch.equal(left["paths"], right["paths"]) and torch.equal(left["logits"], right["logits"]),
                    "unchanged actor and path law bitwise", case["checks"])
            for name, gradient in left["gradients"].items():
                other = right["gradients"][name]
                if gradient is None:
                    require(other is None, name + " matching None", case["checks"])
                else:
                    comparison(gradient, other, "gradient:" + name, case["checks"])
            case["complete"] = True
            del observations, left, right
        require(parameter_pins(original) == original_initial, "original weights unchanged", OUT["checks"])
        require(parameter_pins(cached) == cached_initial, "cached weights unchanged", OUT["checks"])
        del original, cached
    for key in ("initializations_attempted", "initializations_completed", "forwards_attempted",
                "forwards_completed", "backwards_attempted", "backwards_completed", "linear_calls",
                "forward_weight_macs", "forward_bias_adds", "backward_weight_mac_reserve"):
        require(COUNTS[key] == LIMITS[key], "exact total " + key, OUT["checks"])
    OUT["phase"] = "complete"
    OUT["complete"] = True


def main():
    if len(sys.argv) != 2:
        raise ValueError("one create-only output directory argument")
    destination = Path(sys.argv[1])
    destination.mkdir(mode=0o700, parents=False, exist_ok=False)
    os.umask(0o077)
    try:
        run()
    except BaseException as error:
        OUT["first_error"] = {"type": type(error).__name__, "message": str(error),
                              "traceback": traceback.format_exc()}
        OUT["complete"] = False
    OUT["counts"] = dict(COUNTS)
    OUT["limits"] = dict(LIMITS)
    OUT["elapsed_seconds"] = time.monotonic() - START
    data = (json.dumps(OUT, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
    if len(data) > 2097152:
        raise RuntimeError("result 2MiB cap")
    with (destination / "RESULT.json").open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({"complete": OUT["complete"], "first_error": OUT["first_error"],
                      "cases": len(OUT["cases"]), "counts": COUNTS, "bytes": len(data)}))
    return 0 if OUT["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
