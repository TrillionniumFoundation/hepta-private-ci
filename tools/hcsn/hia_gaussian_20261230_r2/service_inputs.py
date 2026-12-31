"""Bounded HIA service inputs with exact u64 JSON transport.

CDF and derivative are separate native programs so each self-contained source
fits the documented 65,536-character inline artifact interface.
"""
import hashlib
import json
import math
import re
import struct


EXPORTS = ("gaussian_cdf64", "gaussian_cdf_derivative64")


def bits(x):
    return struct.unpack("=Q", struct.pack("=d", x))[0]


def split_source(source, export):
    if export not in EXPORTS:
        raise ValueError("unknown Gaussian export")
    chunks = re.split(r"(?=^fn )", source, flags=re.M)
    header = re.sub(r"^exports\(.*\)$", "exports(" + export + ")",
                    chunks.pop(0), flags=re.M)
    excluded = "density_" if export == EXPORTS[0] else "tail_"
    selected = []
    for chunk in chunks:
        match = re.match(r"fn ([^ (]+)\(", chunk)
        if match is None:
            raise ValueError("unexpected function syntax")
        name = match.group(1)
        if name.startswith(excluded) or (name in EXPORTS and name != export):
            continue
        selected.append(chunk)
    result = header + "".join(selected)
    if len(result) > 65536:
        raise ValueError("source exceeds admitted inline size")
    return result


def reference_horner(table, x, derivative):
    magnitude = abs(x)
    row = table["rows"][min(7, int(magnitude))]
    field = "derivative_coefficients_hex" if derivative else "cdf_coefficients_hex"
    coefficients = [float.fromhex(c) for c in row[field]]
    t = magnitude - row["center"]
    value = coefficients[-1]
    for c in coefficients[-2::-1]:
        value = value * t
        value = value + c
    return value if derivative or math.copysign(1., x) < 0 else 1. - value


def make_inputs(source, table):
    tiny = math.nextafter(0., 1.)
    values = [-8., -7.5, -7., -6.5, -6., -5., -4., -3., -2., -1.,
              -.5, -tiny, -0., 0., tiny, .1, .5, 1., 2., 3., 4., 6.,
              7., 7.5, 8.]
    for knot in range(-7, 8):
        values.extend([math.nextafter(float(knot), -math.inf),
                       float(knot), math.nextafter(float(knot), math.inf)])
    unique = {}
    for value in values:
        unique[bits(value)] = value
    invalid = [-math.inf, math.inf, math.nan,
               math.nextafter(-8., -math.inf), math.nextafter(8., math.inf)]
    outputs = {}
    for derivative, export in enumerate(EXPORTS):
        cases = [{"function": export, "arguments": [bits(x)],
                  "expected": {"status": "returned",
                               "values": [bits(reference_horner(table, x, derivative))]}}
                 for x in unique.values()]
        cases += [{"function": export, "arguments": [bits(x)],
                   "expected": {"status": "trapped"}} for x in invalid]
        workload = dict(schema="hepta.hia.agent.workload.v1", cases=cases,
                        warmup_iterations=0, repetitions=1)
        program = split_source(source, export)
        workload_text = json.dumps(workload, separators=(",", ":"))
        outputs[export] = {
            "source": program,
            "source_sha256": hashlib.sha256(program.encode("ascii")).hexdigest(),
            "workload_text": workload_text,
            "workload_sha256": hashlib.sha256(workload_text.encode("ascii")).hexdigest(),
            "finite_cases": len(unique), "trap_cases": len(invalid)}
    return outputs


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("coefficients", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    inputs = make_inputs(args.source.read_text(), json.loads(args.coefficients.read_text()))
    args.output.mkdir(parents=True, exist_ok=True)
    for export, item in inputs.items():
        for suffix, field in ((".hepta", "source"), (".workload.json", "workload_text")):
            path = args.output / (export + suffix)
            if path.exists():
                raise FileExistsError("fresh output required")
            path.write_text(item[field], encoding="ascii")
    print(json.dumps({k: {n: v for n, v in value.items()
                         if n not in ("source", "workload_text")}
                      for k, value in inputs.items()}, indent=2))
