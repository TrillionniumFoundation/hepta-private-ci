"""Independent coefficient, sign, table, and finite-resource checks.

The coefficient oracle expands the Leibniz determinant with polynomial factors.
It uses neither Hessenberg reduction nor Newton identities.
"""
import argparse
from hashlib import sha256
import importlib.util
from itertools import permutations
import json
from math import comb
from pathlib import Path
import random
import sys
import time

EXPECTED_NATIVE_PRIME_SOURCE_SHA256 = "28c732e90bbed914aafc8c8843fc233fd5f06a013f64c0756649740d90819619"


def multiply(a, b):
    out = [0] * (len(a)+len(b)-1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i+j] += x*y
    return out


def leibniz_coefficients(matrix):
    n = len(matrix)
    out = [0] * (n+1)
    for perm in permutations(range(n)):
        inversions = sum(perm[i] > perm[j] for i in range(n) for j in range(i+1, n))
        term = [-1 if inversions % 2 else 1]
        for i, j in enumerate(perm):
            term = multiply(term, [matrix[i][j], 1] if i == j else [matrix[i][j]])
        for degree, value in enumerate(term):
            out[degree] += value
    return out


def run(source_directory, native_prime_source):
    raw_sources = {name: (source_directory/name).read_bytes()
                   for name in ("charpoly_psd.py", "native_primes.json")}
    spec = importlib.util.spec_from_file_location(
        "independently_reviewed_charpoly", source_directory/"charpoly_psd.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    native_raw = native_prime_source.read_bytes()
    if sha256(native_raw).hexdigest() != EXPECTED_NATIVE_PRIME_SOURCE_SHA256:
        raise AssertionError("native prime source differs from previously frozen qualification")
    body = native_raw.decode().split("= [", 1)[1].split("];", 1)[0]
    expected_primes = tuple(int(word.strip().replace("_", ""))
                            for word in body.split(",") if word.strip())
    assert tuple(module.PRIMES) == expected_primes
    assert len(set(expected_primes)) == len(expected_primes) == 345
    assert all((1 << 30) < p < (1 << 31) for p in expected_primes)

    rng = random.Random(0x66C090)
    oracle_cases = []
    for n in range(1, 7):
        for repetition in range(5):
            limit = (1 << 70) if repetition == 4 else 30
            matrix = [[rng.randint(-limit, limit) for _ in range(n)] for _ in range(n)]
            for symmetric in (False, True):
                g = ([[matrix[min(i,j)][max(i,j)] for j in range(n)] for i in range(n)]
                     if symmetric else matrix)
                expected = leibniz_coefficients(g)
                for prime in (2, 3, 5, 7, expected_primes[0]):
                    actual = module.charpoly_plus_mod(g, prime)
                    assert actual == [value % prime for value in expected]
                if symmetric:
                    result = module.analyze_psd(g)
                    assert result["coefficients_ascending"] == expected
                oracle_cases.append({"dimension": n, "symmetric": symmetric,
                                     "input_sha256": sha256(json.dumps(g).encode()).hexdigest()})

    controls = []
    maximum = 1 << 70
    g = [[maximum, maximum-1], [maximum-1, maximum-2]]
    result = module.analyze_psd(g)
    assert result["coefficients_ascending"] == [-1, 2*maximum-2, 1]
    assert result["is_psd"] is False
    controls.append({"name": "high_magnitude_determinant_minus_one", "result": result})
    a, b = expected_primes[0]*expected_primes[1], expected_primes[2]*expected_primes[3]
    for sign in (1, -1):
        g = [[a, 0], [0, sign*b]]
        assert all(module.charpoly_plus_mod(g, p)[0] == 0 for p in expected_primes[:4])
        result = module.analyze_psd(g)
        assert result["coefficients_ascending"] == [sign*a*b, a+sign*b, 1]
        assert result["is_psd"] is (sign == 1)
        assert result["prime_count"] == 5
        controls.append({"name": "first_four_primes_hide_constant_sign_"+str(sign),
                         "result": result})

    hadamard = [[1,1,1,1], [1,-1,1,-1], [1,1,-1,-1], [1,-1,-1,1]]
    for values in ([1 << 66, -(1 << 66), 2, 3], [1 << 66, (1 << 66)+1, 2, 0]):
        g = [[sum(hadamard[i][k]*values[k]*hadamard[j][k] for k in range(4))
              for j in range(4)] for i in range(4)]
        expected = [1]
        for value in values:
            expected = multiply(expected, [4*value, 1])
        result = module.analyze_psd(g)
        assert result["coefficients_ascending"] == expected
        assert result["is_psd"] is all(value >= 0 for value in values)
        if result["is_psd"]:
            assert result["rank_if_psd"] == sum(value > 0 for value in values)
        controls.append({"name": "known_dense_Hadamard_spectrum", "result": result})

    prefix = [1]
    for prime in expected_primes:
        prefix.append(prefix[-1]*prime)
    parameter_cases = 0
    for width in range(1, 66):
        for exponent in range(71):
            bound = module.coefficient_bound_bits(width, exponent)
            assert bound == width*exponent+width+(width*(width-1).bit_length()+1)//2
            count = (bound+1)//30+1
            assert count <= 162
            assert prefix[count] > (1 << (bound+1))
            assert prefix[count].bit_length() <= 5022
            assert (2*(prefix[count]-1)).bit_length() <= 5023 < 160*32
            parameter_cases += 1
        for order in range(1, width+1):
            # Square the Hadamard/binomial bound, avoiding floating-point logs.
            bound = module.coefficient_bound_bits(width, 0)
            assert comb(width, order)**2 * order**order < (1 << (2*bound))
    assert parameter_cases == 4615

    for name, raw in raw_sources.items():
        assert (source_directory/name).read_bytes() == raw
    return {
        "schema": "hepta.pft.charpoly-independent-review.v1",
        "reviewed_source_sha256": {name: sha256(raw).hexdigest()
                                  for name, raw in raw_sources.items()},
        "native_prime_source_sha256": sha256(native_raw).hexdigest(),
        "native_prime_qualification_reused_unchanged": True,
        "native_prime_json_exact_match": True,
        "leibniz_oracle_cases": oracle_cases,
        "leibniz_oracle_case_count": len(oracle_cases),
        "field_primes_per_oracle_case": [2,3,5,7,expected_primes[0]],
        "additional_exact_controls": controls,
        "dimension_exponent_parameter_cases": parameter_cases,
        "fixed_profile_maximum_bound_bits": module.coefficient_bound_bits(65,70),
        "fixed_profile_maximum_prime_count": 162,
        "maximum_modulus_bits_bound": 5022,
        "twice_residue_bits_bound": 5023,
        "u32_capacity_words": 160,
        "all_passed": True,
        "native_execution_observed": False,
        "checker_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "python_version": sys.version,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", required=True, type=Path)
    parser.add_argument("--native-primes-rs", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    args = parser.parse_args()
    started = time.perf_counter_ns()
    result = run(args.source_dir, args.native_primes_rs)
    result["elapsed_ns"] = time.perf_counter_ns()-started
    with args.receipt.open("x") as file:
        json.dump(result, file, ensure_ascii=False, indent=2)
        file.write("\n")
    print(json.dumps({"all_passed":result["all_passed"],
                      "leibniz_cases":result["leibniz_oracle_case_count"],
                      "bound_parameter_cases":result["dimension_exponent_parameter_cases"],
                      "elapsed_ns":result["elapsed_ns"]}))
