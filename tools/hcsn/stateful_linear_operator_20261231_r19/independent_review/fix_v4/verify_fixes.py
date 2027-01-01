"""Independent fixed-input review of the R19 admission repairs."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import sys
import time

import mpmath as mp


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    here, directory = Path(__file__).resolve().parent, args.source.resolve().parent
    paths = [Path(__file__).resolve(), here / "PROTOCOL.json", args.source.resolve(),
             directory / "qualify_transient.py", directory / "TRANSIENT_PROTOCOL.json",
             directory / "EXACT_TRANSIENT_KERNEL_ZH.md",
             directory.parent / "stateful_resolvent_20261231_r18" / "resolvent_reference.py"]
    hashes = lambda: {str(p): sha(p) for p in paths}
    before = hashes()
    protocol = json.loads((here / "PROTOCOL.json").read_text())
    spec = importlib.util.spec_from_file_location("independent_r19_fix_candidate", args.source)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    minimum, unit = sys.float_info.min, math.sqrt(sys.float_info.min)
    model = module.ConstantClockModel(1, 0.5, 1, 0.5, 1)
    age = math.nextafter(1.0, 0.0)
    rejected, atoms, cdfs = [], [], []
    started, cpu = time.perf_counter(), time.process_time()
    actions = [
        lambda: module.TransientLaw(model, "refractory", age, 0.75 * (1 - age)),
        lambda: module.ConstantClockModel(-1e-162, 5e-324, 1, 0.5, 1),
        lambda: module.ConstantClockModel(0, math.nextafter(minimum, 0.0), 1, 0.5, 1),
        lambda: module.ConstantClockModel(0, minimum, 2, 0.5, 1),
    ]
    for name, action in zip(protocol["rejections"], actions):
        try:
            action()
        except ArithmeticError as exc:
            rejected.append({"case": name, "passed": True, "exception": repr(exc)})
        except Exception as exc:
            rejected.append({"case": name, "passed": False, "exception": repr(exc)})
        else:
            rejected.append({"case": name, "passed": False, "exception": None})
    numbers = {"0": 0.0, "1/2": 0.5, "1/4": 0.25, "3/4": 0.75,
               "1-2**-52": 1 - 2**-52, "2**-53": 2**-53, "1-2**-53": 1 - 2**-53}
    for case in protocol["age_controls"]:
        law = module.TransientLaw(model, "refractory", numbers[case["age"]], numbers[case["time"]])
        expected = [{"kind": case["expected_kind"], "coordinate": numbers[case["expected_coordinate"]], "mass": 1.0}]
        sequence = [(case["id"], law, expected)]
        if "follow_time" in case:
            atom = law.atoms[0]
            following = module.TransientLaw(model, atom["kind"], atom["coordinate"], numbers[case["follow_time"]])
            sequence.append((case["id"] + "_continuation", following, [{"kind":"active","coordinate":0.5,"mass":1.0}]))
        for name, observed, expected_atoms in sequence:
            mass, counts = observed.active_mass() + observed.age_mass(), observed.count_moments()
            passed = observed.atoms == expected_atoms and mass == 1 and counts == {"mean": 0.0, "second_moment": 0.0}
            atoms.append({"case": name, "atoms": observed.atoms, "total_mass": mass, "counts": counts, "passed": passed})
    values = {"min": minimum, "next": math.nextafter(minimum, math.inf), "double": 2 * minimum}
    with mp.workdps(100):
        for case in protocol["cdf_controls"]:
            scale, nu = case["scale"], values[case["nu"]]
            beta, diffusion = case["beta_factor"] * unit * scale, nu * scale
            distance, duration = case["distance_factor"] * unit, float(case["time"])
            instance = module.ConstantClockModel(beta, diffusion, scale, 0.5, 1)
            actual = module.passage_cdf(instance, distance, duration)
            drift, variance = mp.mpf(beta) / mp.mpf(scale), mp.mpf(diffusion) / mp.mpf(scale)
            x, t = mp.mpf(distance), mp.mpf(duration)
            phi = lambda value: mp.erfc(-value / mp.sqrt(2)) / 2
            expected = phi((drift*t-x)/mp.sqrt(2*variance*t)) + mp.exp(drift*x/variance)*phi((-drift*t-x)/mp.sqrt(2*variance*t))
            error = abs(mp.mpf(actual) - expected)
            cdfs.append({"case": case["id"], "model": {"beta":beta,"diffusion":diffusion,"scale":scale},
                         "physical_diffusion": instance.variance_rate, "distance":distance,"time":duration,
                         "candidate":actual,"reference_100_digit":mp.nstr(expected,100),"absolute_error":float(error),
                         "passed": bool(error <= protocol["gates"]["cdf_absolute_error"])})
    after = hashes()
    passed = before == after and all(row["passed"] for row in rejected + atoms + cdfs)
    result = {"schema": protocol["schema"], "status": "passed" if passed else "failed", "protocol":protocol,
              "environment":{"python":platform.python_version(),"mpmath":mp.__version__},
              "source_sha256_before":before,"source_sha256_after":after,"sources_unchanged":before == after,
              "rejections":rejected,"age_atoms":atoms,"cdf_comparisons":cdfs,
              "summary":{"rejections":len(rejected),"atom_checks":len(atoms),"cdf_checks":len(cdfs),
                         "maximum_cdf_absolute_error":max(row["absolute_error"] for row in cdfs)},
              "cost":{"wall_seconds":time.perf_counter()-started,"cpu_seconds":time.process_time()-cpu}}
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key:result[key] for key in ("status","summary","sources_unchanged","cost")},indent=2))
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    main()
