"""One exact source-bound arithmetic correction; no Rust or model execution."""
import hashlib
import json
from pathlib import Path
import time


def rne_product(product, q):
    sign = -1 if product < 0 else 1
    whole, rem = divmod(abs(product), q)
    return sign * (whole + int(2 * rem > q or (2 * rem == q and whole % 2)))


def main():
    start, cpu = time.perf_counter(), time.process_time()
    q = 1 << 24
    outputs = []
    for modulator in (1, 2):
        group_updates = []
        for projection in (q, q // 2):
            projected = rne_product(projection * modulator, q)
            first_product = rne_product(q * projected, q)
            actual_update = rne_product(first_product * q, q)
            group_updates.append(actual_update)
        assert sum(abs(v) for v in group_updates) <= 4 * q
        outputs.append(group_updates)
    assert outputs == [[1, 0], [2, 1]]
    determinant = outputs[0][0] * outputs[1][1] - outputs[0][1] * outputs[1][0]
    assert determinant == 1
    possible_broadcasts = (2 * q + 1) ** 8
    bounded_target_updates = 3 ** 256
    assert 256 <= 4 * q and bounded_target_updates > possible_broadcasts
    result = {
        "schema": "quantized-modulator-boundary-v1",
        "status": "PASS_EXACT_INTEGER_BOUNDARIES",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "rounding": "signed nearest with ties to even, after dot and each product",
        "one_modulator_two_group_outputs_q24": outputs,
        "determinant": determinant,
        "input_count_upper_bound": str(possible_broadcasts),
        "feasible_ternary_target_count": str(bounded_target_updates),
        "input_count_bits": possible_broadcasts.bit_length(),
        "target_count_bits": bounded_target_updates.bit_length(),
        "scope": "single step, all inputs except at most 8 broadcast coordinates fixed",
        "wall_seconds": time.perf_counter() - start,
        "process_cpu_seconds": time.process_time() - cpu,
        "model_calls": 0,
        "native_rust_tests": 0,
        "prior_four_checks_rerun": False,
    }
    raw = (json.dumps(result, indent=2) + "\n").encode()
    with Path(__file__).with_name("QUANTIZED_MODULATOR_BOUNDARY_RESULT.json").open("xb") as f:
        f.write(raw)
    print(raw.decode(), end="")


if __name__ == "__main__":
    main()
