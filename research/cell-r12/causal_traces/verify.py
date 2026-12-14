"""Independent prefix oracle and native tests for finite causal eligibility."""
import argparse
import hashlib
import itertools
import json
import platform
import random
import resource
import subprocess
import tempfile
import time
from pathlib import Path

import kernel

HERE = Path(__file__).resolve().parent


def offline_prefix(inputs, teaching):
    """Direct double sum, deliberately independent of the trace recurrence."""
    return sum(teaching[i] * inputs[j] * 2 ** (kernel.HORIZON - abs(i - j))
               for i in range(len(inputs)) for j in range(len(inputs))
               if abs(i - j) <= kernel.HORIZON)


def execute(functions, inputs, teaching):
    if len(inputs) != len(teaching):
        raise ValueError("stream lengths differ")
    if any(type(x) is not int or not 0 <= x <= kernel.MAX_INPUT for x in inputs):
        raise ValueError("invalid input")
    if any(type(p) is not int or p not in (0, 1) for p in teaching):
        raise ValueError("invalid teaching signal")
    input_trace = teaching_trace = total = 0
    prefixes = []
    for tick, (value, signal) in enumerate(zip(inputs, teaching)):
        expired_tick = tick - kernel.HORIZON - 1
        expired_input = inputs[expired_tick] if expired_tick >= 0 else 0
        expired_teaching = teaching[expired_tick] if expired_tick >= 0 else 0
        input_trace = functions["trace8"](input_trace, expired_input, value)
        delta = functions["pair_credit8"](
            input_trace, teaching_trace, expired_teaching, value, signal)
        teaching_trace = functions["trace8"](teaching_trace, expired_teaching, signal)
        assert 0 <= input_trace <= kernel.MAX_TRACE
        assert 0 <= teaching_trace <= 2 * kernel.SCALE - 1
        assert 0 <= delta <= 11490
        total += delta
        prefixes.append(total)
    return prefixes


def verify(functions):
    digest = hashlib.sha256()
    cases = prefixes = 0

    def check(inputs, teaching):
        nonlocal cases, prefixes
        actual = execute(functions, inputs, teaching)
        expected = [offline_prefix(inputs[:end], teaching[:end])
                    for end in range(1, len(inputs) + 1)]
        assert actual == expected, (inputs, teaching, actual, expected)
        digest.update(json.dumps([inputs, teaching, actual], separators=(",", ":")).encode())
        cases += 1
        prefixes += len(actual)
        return actual

    for length in range(7):
        for symbols in itertools.product(range(4), repeat=length):
            check([symbol & 1 for symbol in symbols], [symbol >> 1 for symbol in symbols])
    exhaustive_cases = cases
    rng = random.Random(20261213)
    for _ in range(256):
        length = rng.randint(10, 64)
        check([rng.randrange(16) for _ in range(length)],
              [rng.randrange(2) for _ in range(length)])
    for distance in range(17):
        for orientation in range(2):
            inputs, teaching = [0] * 18, [0] * 18
            inputs[distance if orientation else 0] = 15
            teaching[0 if orientation else distance] = 1
            check(inputs, teaching)
    witness = check([0, 15], [1, 0])
    assert witness == [0, 1920]
    observed_inputs, observed_teaching = [3, 0, 1], [1, 0, 1]
    observed = execute(functions, observed_inputs, observed_teaching)
    for suffix in itertools.product(range(4), repeat=3):
        actual = check(observed_inputs + [x & 1 for x in suffix],
                       observed_teaching + [x >> 1 for x in suffix])
        assert actual[:3] == observed
    assert execute(functions, [0], [1])[-1] + execute(functions, [15], [0])[-1] == 0
    invalid_trace = [(-1, 0, 0), (7666, 0, 0), (0, -1, 0), (0, 16, 0),
                     (0, 0, 16), (0, 1, 0), (3, 0, 0), (7665, 1, 15)]
    invalid_credit = [(7666, 0, 0, 0, 0), (0, 512, 0, 0, 0),
                      (0, 0, 2, 0, 0), (0, 0, 1, 0, 0), (0, 3, 0, 0, 0)]
    invalid_step = [(-1, 0, 0), (0, 2049, 0), (0, 0, -1), (0, 0, 17)]
    for name, invalid in (("trace8", invalid_trace), ("pair_credit8", invalid_credit),
                          ("bounded_step16", invalid_step)):
        for arguments in invalid:
            assert functions[name](*arguments) == -1, (name, arguments)
    update_cases = 0
    for rate in range(17):
        for weight in range(2049):
            for target in (0, 1, 1023, 1024, 2047, 2048):
                actual = functions["bounded_step16"](weight, target, rate)
                expected = ((16 - rate) * weight + rate * target) // 16
                assert actual == expected
                assert min(weight, target) <= actual <= max(weight, target)
                update_cases += 1
    return dict(schema="hepta.cell.r12.causal_traces.v1", horizon=kernel.HORIZON,
                scale=kernel.SCALE, exhaustive_binary_pairs=exhaustive_cases,
                random_expiration_cases=256, impulse_cases=34,
                prefix_noninterference_cases=64, stream_cases=cases,
                prefix_checks=prefixes, stream_digest=digest.hexdigest(),
                invalid_cases=len(invalid_trace) + len(invalid_credit) + len(invalid_step),
                bounded_update_cases=update_cases, future_witness=witness,
                cross_episode_credit=0, native_generic_cases=3 * 4096,
                claim="finite integer causality and boundedness; no task efficacy claim")


def main():
    if not __debug__:
        raise SystemExit("verification requires assertions; omit -O")
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", action="store_true")
    parser.add_argument("--receipt", type=Path)
    arguments = parser.parse_args()
    wall, cpu = time.monotonic(), time.process_time()
    with tempfile.TemporaryDirectory() as scratch:
        temporary = Path(scratch)
        output = temporary / "output"
        output.mkdir()
        functions = kernel.build(temporary / "compiler", output)
        results = verify(functions)
        encoded = (json.dumps(results, indent=2, sort_keys=True) + "\n").encode()
        (output / "results.json").write_bytes(encoded)
        if arguments.generate:
            (HERE / "built").mkdir(exist_ok=True)
            for path in output.iterdir():
                (HERE / "built" / path.name).write_bytes(path.read_bytes())
        else:
            assert (HERE / "built/results.json").read_bytes() == encoded
            for path in output.glob("*.hepta"):
                assert (HERE / "built" / path.name).read_bytes() == path.read_bytes()
        receipt = dict(results=results, assertions_enabled=__debug__,
                       native=json.loads((output / "native.json").read_text()),
                       seconds=time.monotonic() - wall, cpu_seconds=time.process_time() - cpu,
                       max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                       python=platform.python_version(), machine=platform.machine(),
                       system=platform.system(), linker=subprocess.check_output(
                           ["ld", "--version"], text=True).splitlines()[0],
                       sources={name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()
                                for name in ("kernel.py", "verify.py")})
    if arguments.receipt:
        arguments.receipt.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
