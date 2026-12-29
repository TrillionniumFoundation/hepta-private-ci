"""Isolated guard revision: retain old qualification and compare valid integers."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import random
import numpy as np
from .native import CarryNative, Q, S


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root, out = Path(__file__).parent, Path(args.output)
    out.mkdir(exist_ok=False, parents=True)
    protocol = dict(schema="hepta.q38.host-guard.protocol.v2", old_wrapper_sha256=sha(root / "host_guard_v1/native.py"),
                    new_wrapper_sha256=sha(root / "native.py"), qualifier_sha256=sha(__file__),
                    elf_sha256=sha(root / "native_v1/hcsn_positive_affine_carry_q38.so"),
                    integer_random_cases=128, random_seed=38427, boundary_cases=4,
                    changes="host integer-type admission only; old ELF and trajectory artifacts unchanged")
    write(out / "protocol.json", protocol)
    native = CarryNative(root / "native_v1")
    module_spec = importlib.util.spec_from_file_location("knowledge_compiler.precision_v2._qualified_old_native",
                                                       root / "host_guard_v1/native.py")
    old_module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(old_module)
    old = old_module.CarryNative(root / "native_v1")
    inputs = [0] * 32
    coeff = [[i, 0, S, 0, 0] for i in range(20)]
    carry = [0] * 20
    bad = []
    bad.append(("mixed-python-bool-input", [True] + inputs[1:], coeff, carry))
    bad.append(("mixed-numpy-bool-input", [np.bool_(True)] + inputs[1:], coeff, carry))
    bad.append(("mixed-bool-carry", inputs, coeff, [True] + carry[1:]))
    bad.append(("mixed-bool-coefficient-index", inputs, [[True, 0, S, 0, 0]] + coeff[1:], carry))
    bad.append(("mixed-bool-coefficient-value", inputs, [[0, 0, True, 0, 0]] + coeff[1:], carry))
    bad.append(("pure-bool-array", np.zeros(32, dtype=bool), coeff, carry))
    bad.append(("mixed-float", [0.0] + inputs[1:], coeff, carry))
    bad.append(("positive-i64-overflow", [1 << 64] + inputs[1:], coeff, carry))
    bad.append(("negative-i64-overflow", [-(1 << 64)] + inputs[1:], coeff, carry))
    bad.append(("shape", inputs[:-1], coeff, carry))
    bad.append(("input-domain", [Q + 1] + inputs[1:], coeff, carry))
    bad.append(("carry-domain", inputs, coeff, [S] + carry[1:]))
    rejected = []
    for name, x, c, r in bad:
        before = len(native.calls)
        try:
            native.step(x, c, r)
        except ValueError as error:
            if len(native.calls) != before:
                raise AssertionError("invalid input reached the native boundary")
            rejected.append(dict(case=name, error=str(error), native_calls=0))
        else:
            raise AssertionError(f"invalid guard input accepted: {name}")
    write(out / "rejected_cases.json", rejected)
    rng = random.Random(38427)
    cases = []
    for i in range(128):
        x = [rng.randrange(Q + 1) for _ in range(32)]
        r = [rng.randrange(S) for _ in range(20)]
        c = []
        for row in range(20):
            a, b, d = sorted(rng.randrange(S + 1) for _ in range(3))
            c.append([rng.randrange(32), rng.randrange(32), a, b - a, d - b])
        cases.append((f"random-{i}", x, c, r))
    cases += [
        ("zero", inputs, [[0, 0, 0, 0, 0] for _ in range(20)], carry),
        ("identity-carry", list(range(32)), coeff, [S - 1] * 20),
        ("maximum-state", [Q] * 32, coeff, [S - 1] * 20),
        ("maximum-constant", inputs, [[0, 0, 0, 0, S] for _ in range(20)], [S - 1] * 20),
    ]
    checked = []
    for name, x, c, r in cases:
        actual, actual_carry = native.step(x, c, r)
        old_state, old_carry = old.step(x, c, r)
        totals = [row[2] * x[row[0]] + row[3] * x[row[1]] + row[4] * Q + rem for row, rem in zip(c, r)]
        reference = [v // S for v in totals]
        remainder = [v % S for v in totals]
        if actual.tolist() != reference or actual_carry.tolist() != remainder:
            raise AssertionError("new wrapper/native integer oracle mismatch")
        if not np.array_equal(actual, old_state) or not np.array_equal(actual_carry, old_carry):
            raise AssertionError("guard revision changed a valid integer trajectory")
        if native.calls[-1] != old.calls[-1]:
            raise AssertionError("valid integer native input/output transcript changed")
        checked.append(dict(case=name, native=native.calls[-1], state=reference, carry=remainder))
    write(out / "integer_equivalence.json", checked)
    if sha(root / "native.py") != protocol["new_wrapper_sha256"]:
        raise AssertionError("guard source changed during qualification")
    result = dict(schema="hepta.q38.host-guard.result.v2", passed=True, protocol=protocol,
                  invalid_cases_rejected_before_native=len(rejected), valid_integer_cases=len(checked),
                  state_carry_integers_compared=40 * len(checked), new_wrapper_native_calls=len(native.calls),
                  old_wrapper_native_calls=len(old.calls), old_integer_long_qualification_preserved=True,
                  native_elf_changed=False, optimizer_steps=0, backward_calls=0)
    write(out / "result.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
