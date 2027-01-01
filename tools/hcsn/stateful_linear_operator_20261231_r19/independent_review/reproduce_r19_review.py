"""Replay the two targeted R19 inputs; record rejection or the unmodified output."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys

import mpmath as mp


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    source_hash = hashlib.sha256(args.source.read_bytes()).hexdigest()
    spec = importlib.util.spec_from_file_location("reviewed_r19_transient", args.source)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    result = {"source_sha256": source_hash, "checks": {}}
    age, h = math.nextafter(1.0, 0.0), 1.0
    duration = (h - age) * 0.75
    try:
        model = module.ConstantClockModel(1, 0.5, 1, 0.5, h)
        law = module.TransientLaw(model, "refractory", age, duration)
        result["checks"]["near_exit_age"] = {"atoms": law.atoms, "mass": law.active_mass() + law.age_mass(),
                                                  "input_age": age, "time": duration}
    except (ValueError, ArithmeticError) as exc:
        result["checks"]["near_exit_age"] = {"rejected": repr(exc)}
    beta, diffusion, distance, duration = -1e-162, 5e-324, 1e-162, 1.0
    with mp.workdps(100):
        b, d, x, t = map(mp.mpf, (beta, diffusion, distance, duration))
        phi = lambda value: mp.erfc(-value / mp.sqrt(2)) / 2
        expected = phi((b*t-x)/mp.sqrt(2*d*t)) + mp.exp(b*x/d)*phi((-b*t-x)/mp.sqrt(2*d*t))
        row = {"expected_100_digit": mp.nstr(expected, 100)}
        try:
            model = module.ConstantClockModel(beta, diffusion, 1, 0.5, 1)
            actual = module.passage_cdf(model, distance, duration)
            row.update(actual=actual, absolute_error=float(abs(mp.mpf(actual)-expected)))
        except (ValueError, ArithmeticError) as exc:
            row["rejected"] = repr(exc)
        result["checks"]["subnormal_cdf"] = row
    result["source_unchanged"] = source_hash == hashlib.sha256(args.source.read_bytes()).hexdigest()
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
