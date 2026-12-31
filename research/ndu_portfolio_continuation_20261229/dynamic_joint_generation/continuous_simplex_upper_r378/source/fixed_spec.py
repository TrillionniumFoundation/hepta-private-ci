"""Frozen saved-data algebra menu; importing this file does not evaluate it."""
from fractions import Fraction as Q
from itertools import product

VERSION = "r378-dynamic-simplex-upper-v1"
ARCHIVE_PIN = (3195335, "31dd75122aa7452fab40ad2434846f158f960f71d6c17e2bbb1d8efd7a70f3b0")
ROWS_PIN = (2558691, "3ac30e98f6cf29b20a8b1c6e7f9cadb3b8ad73feb42d4e4e6f17482fb8cfd22d")
RESULT_PIN = (16879, "3e7564322c5ceffdd854ef4d3123d81da2c24381e0c85f856eea4e88424f495f")
ORIGINAL_SOURCES = {
 "finite_joint_kernel.py": (8457, "408331a9832a32a9c5a64d8e95ce845cf8b0aec89554208aa2624f808f4a268e"),
 "finite_fixture.py": (3033, "7d8aa68f87e4783ec1b1295b49dfe6ed0798152da39f84d97ce69c3a5f6c456b"),
 "finite_backup.py": (11670, "cf361d0c307f092fc5a9d9d3e3d5167c1e69faefd77340c1c628bdca567e5633"),
 "interval_h.py": (6722, "3b767d7333657f512f3b541accfd180f9fb93545fa48a82e54d6d4aa04bd2ae6"),
 "run_reference.py": (11723, "0ce6452353b154abedeb8db2a6dd50e2dc832306599814dcbe74567bc8cfaa73"),
 "simplex_reference.py": (8690, "0045a3b3df2e31ba2161b18caf85257308f825071db402f16f82e67ac876838a"),
}
PROFILE = {"beta":"1/4", "box":"1", "delta":"1", "gamma":"1",
           "lam":"1/4", "reward":"-1/64", "rho":"1"}
WEIGHTS = (Q(1,3), Q(2,3))
BASE = ((Q(1,8),Q(1,6),Q(1,10),Q(1,12)),
        (Q(1,6),Q(1,8),Q(1,12),Q(1,10)))
RATE = ((Q(1,3),Q(1,4),Q(1,5),Q(1,6)),
        (Q(1,4),Q(1,3),Q(1,6),Q(1,5)))
LABELS = tuple(product((0,1), repeat=4))
NONTERMINAL = LABELS[:-1]
ALLOCATION_DEGREE = 8
THETA_DEGREE = 2
RATIONAL_BITS = 4096
POLYNOMIAL_TERMS = 50000
CANDIDATE_FRACTION_OPS = 12000000
CHECKER_FRACTION_OPS = 24000000
COMPUTE_WALL_SECONDS = 450
TOTAL_WALL_SECONDS = 480
ADDRESS_SPACE_BYTES = 1 << 30
FILE_BYTES = 4 << 20
OUTPUT_BYTES = 24 << 20
FINAL_RESERVE = 256 << 10
MAX_OUTPUT_FILES = 24
EXPECTED_COUNTS = {"states":15, "first_directions":48, "second_directions":24,
                   "first_coefficients":11520, "second_coefficients":1764,
                   "mean_coefficients":2475, "all_coefficients":15759}
NO_SCIENCE = {"risk_calls":0, "isqrt_calls":0, "h_inverse_calls":0,
              "native_calls":0, "model_calls":0, "training_calls":0,
              "provider_calls":0, "original_runner_imports":0}

def label_index(bits):
    return sum(bit << (3-i) for i, bit in enumerate(bits))

def exponents(total, coordinates=4):
    if coordinates == 1:
        yield (total,)
    else:
        for value in range(total+1):
            for tail in exponents(total-value, coordinates-1):
                yield (value, *tail)
