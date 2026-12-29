"""Author a Q24 affine quotient-witness kernel and independent exact fixtures."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import random

from .build_inputs import SCALE, U64_MAX, encoded

FUNCTION = "hcsn_affine_q24_witness"


def propose(arguments):
    """Host-owned exact quotient proposal; this function is not native HIA."""
    if len(arguments) != 5 or any(type(x) is not int or not 0 <= x <= U64_MAX
                                  for x in arguments):
        raise ValueError("five canonical unsigned words required")
    b, ready, db, coupling, rb = arguments
    if b > SCALE or ready > SCALE or db + coupling + rb > SCALE:
        raise ValueError("bounded nonnegative affine domain exceeded")
    exact = (Fraction(db, SCALE) * Fraction(b, SCALE)
             + Fraction(coupling, SCALE) * Fraction(ready, SCALE)
             + Fraction(rb, SCALE)) * SCALE
    return exact.numerator // exact.denominator


def reference(arguments):
    if len(arguments) != 6 or type(arguments[5]) is not int:
        raise ValueError("six canonical unsigned words required")
    expected = propose(arguments[:5])
    if arguments[5] != expected:
        raise ValueError("quotient witness is not the unique floor")
    return expected


def core(reassociated):
    params = [dict(name=name, type="u64")
              for name in ("b", "ready", "db", "coupling", "rb", "quotient")]
    ops = []

    def op(name, instruction, args=(), attrs=None):
        ops.append(dict(op=instruction, args=list(args),
            out=[dict(name=name, type="u64")], attrs={} if attrs is None else attrs))

    op("scale", "const", attrs=dict(value=SCALE))
    op("guard_b", "int.sub.checked", ("scale", "b"))
    op("guard_ready", "int.sub.checked", ("scale", "ready"))
    op("row_budget0", "int.sub.checked", ("scale", "db"))
    op("row_budget1", "int.sub.checked", ("row_budget0", "coupling"))
    op("row_budget2", "int.sub.checked", ("row_budget1", "rb"))
    op("guard_quotient", "int.sub.checked", ("scale", "quotient"))
    op("boundary_product", "int.mul.wrap", ("db", "b"))
    op("coupling_product", "int.mul.wrap", ("coupling", "ready"))
    op("bias_product", "int.mul.wrap", ("rb", "scale"))
    op("state_sum", "int.add.wrap", ("boundary_product", "coupling_product"))
    op("numerator", "int.add.wrap", ("state_sum", "bias_product"))
    op("quotient_scaled", "int.mul.wrap", ("quotient", "scale"))
    op("lower_guard", "int.sub.checked", ("numerator", "quotient_scaled"))
    if reassociated:
        op("scale_minus_one", "const", attrs=dict(value=SCALE - 1))
        op("inclusive_upper", "int.add.wrap", ("quotient_scaled", "scale_minus_one"))
    else:
        op("one", "const", attrs=dict(value=1))
        op("quotient_plus_one", "int.add.checked", ("quotient", "one"))
        op("exclusive_upper", "int.mul.wrap", ("quotient_plus_one", "scale"))
        op("inclusive_upper", "int.sub.checked", ("exclusive_upper", "one"))
    op("upper_guard", "int.sub.checked", ("inclusive_upper", "numerator"))
    return dict(schema="hepta.hia.program.v8", module="hcsn_affine_q24_witness_v1",
        functions=[dict(name=FUNCTION, params=params, returns=["u64"],
            effects=["trap"], entry="entry", blocks=[dict(id="entry", params=params,
                ops=ops, term=dict(op="ret", values=["quotient"]))])])


def workload():
    rng = random.Random(159620261229)
    valid = [[b, ready, *coeff] for b in (0, 1, SCALE - 1, SCALE)
             for ready in (0, 1, SCALE - 1, SCALE)
             for coeff in ((SCALE, 0, 0), (0, SCALE, 0),
                           (0, 0, SCALE), (0, 0, 0))]
    while len(valid) < 384:
        db = rng.randrange(SCALE + 1)
        coupling = rng.randrange(SCALE - db + 1)
        rb = rng.randrange(SCALE - db - coupling + 1)
        valid.append([rng.randrange(SCALE + 1), rng.randrange(SCALE + 1),
                      db, coupling, rb])
    valid = [args + [propose(args)] for args in valid]
    invalid = []
    for i in range(128):
        args = list(valid[i])
        mode = i % 12
        if mode < 6:
            args[mode] = SCALE + 1
        elif mode == 6:
            args[2:5] = [SCALE, 1, 0]
        elif mode == 7:
            args[2] = U64_MAX
        elif mode == 8:
            args[5] = U64_MAX
        elif mode == 9:
            args = [0, 0, 0, 0, 0, 1]
        elif mode == 10:
            args = [SCALE, 0, SCALE, 0, 0, SCALE - 1]
        else:
            args = [1, 0, 1, 0, 0, 1]
        invalid.append(args)
    cases = []
    for args in valid + invalid:
        try:
            expected = dict(status="returned", values=[reference(args)])
        except ValueError:
            expected = dict(status="trapped")
        cases.append(dict(function=FUNCTION, arguments=args, expected=expected))
    assert sum(c["expected"]["status"] == "returned" for c in cases) == 384
    return dict(schema="hepta.hia.agent.workload.v1", cases=cases,
                warmup_iterations=0, repetitions=1)


def main(destination):
    destination.mkdir(parents=True, exist_ok=True)
    full = workload()
    hia = dict(full, cases=full["cases"][:256] + full["cases"][384:])
    values = {"baseline.core.json": core(False), "candidate.core.json": core(True),
              "workload.json": full, "hia_workload.json": hia}
    files = []
    for name, value in values.items():
        data = encoded(value)
        path = destination / name
        assert not path.exists() or path.read_bytes() == data
        if not path.exists():
            path.write_bytes(data)
        files.append(dict(name=name, bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest(),
            git_blob_sha=hashlib.sha1(b"blob " + str(len(data)).encode()
                                     + b"\0" + data).hexdigest()))
    print(json.dumps(dict(files=files, abi_words=6, full_cases=512, hia_cases=384,
        baseline_operations=len(core(False)["functions"][0]["blocks"][0]["ops"]),
        candidate_operations=len(core(True)["functions"][0]["blocks"][0]["ops"])),
        sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args().output)
