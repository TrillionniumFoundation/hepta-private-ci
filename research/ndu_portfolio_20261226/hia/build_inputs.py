"""Freeze a two-process correlated Hamiltonian selector for HIA execution.

This creates inputs, not a claim that a native backend executed them.
"""

from fractions import Fraction
from pathlib import Path
import hashlib
import itertools
import json
import random

ROOT = Path(__file__).resolve().parent
NAME = "ndu_correlated_portfolio_grid16"
SCALE = 16
INVALID = 255


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"


def oracle(arguments):
    """Exact rational utility; independent of native integer scaling."""
    m0, m1, v0, covariance, v1, gamma = arguments
    if covariance * covariance > v0 * v1:
        return INVALID
    values = []
    for j in range(SCALE + 1):
        p = Fraction(j, SCALE)
        q = 1 - p
        variance = p * p * v0 + 2 * p * q * covariance + q * q * v1
        values.append(p * m0 + q * m1 - Fraction(gamma, 2) * variance)
    return max(range(len(values)), key=values.__getitem__)


def build_program():
    params = [("m0", "i16"), ("m1", "i16"), ("v0", "u16"),
              ("covariance", "i16"), ("v1", "u16"), ("gamma", "u16")]
    signature = ",".join(f"{name}:{typ}" for name, typ in params)
    lines = [f"hia-asm.v1 hepta.hia.program.v8 {NAME}", f"exports({NAME})",
             f"fn {NAME}({signature}) -> (u8) effects(trap) entry(entry)",
             f"block entry({signature})"]
    for name, _ in params:
        lines.append(f'  {name}_wide:i64 = int.cast({name}) {{"mode":"checked"}}')
    lines += ["  cov_square:i64 = int.mul.checked(covariance_wide,covariance_wide)",
              "  diag_product:i64 = int.mul.checked(v0_wide,v1_wide)",
              "  psd:bool = compare.le(cov_square,diag_product)",
              "  branch psd choose(m0_wide,m1_wide,v0_wide,covariance_wide,v1_wide,gamma_wide) invalid()",
              "block invalid()", '  invalid_code:u8 = const() {"value":255}',
              "  ret(invalid_code)",
              "block choose(a:i64,b:i64,va:i64,cab:i64,vb:i64,g:i64)"]
    names = {}

    def constant(value, typ="i64"):
        key = value, typ
        if key not in names:
            names[key] = f"k{len(names)}"
            lines.append(f'  {names[key]}:{typ} = const() {{"value":{value}}}')
        return names[key]

    c32 = constant(2 * SCALE)
    best_score, best_index = None, None
    for j in range(SCALE + 1):
        q = SCALE - j
        constants = [constant(x) for x in (j, q, j * j, 2 * j * q, q * q)]
        cj, cq, cjj, cjq, cqq = constants
        prefix = f"j{j}_"

        def op(suffix, opcode, *args, typ="i64"):
            name = prefix + suffix
            lines.append(f"  {name}:{typ} = {opcode}({','.join(args)})")
            return name

        ma = op("ma", "int.mul.checked", "a", cj)
        mb = op("mb", "int.mul.checked", "b", cq)
        mean = op("mean", "int.add.checked", ma, mb)
        reward = op("reward", "int.mul.checked", mean, c32)
        vv0 = op("v0", "int.mul.checked", "va", cjj)
        vc = op("vc", "int.mul.checked", "cab", cjq)
        vv1 = op("v1", "int.mul.checked", "vb", cqq)
        partial = op("partial", "int.add.checked", vv0, vc)
        variance = op("variance", "int.add.checked", partial, vv1)
        penalty = op("penalty", "int.mul.checked", "g", variance)
        score = op("score", "int.sub.checked", reward, penalty)
        index = constant(j, "u8")
        if best_score is None:
            best_score, best_index = score, index
        else:
            improves = op("improves", "compare.gt", score, best_score, typ="bool")
            best_score = op("best", "select", improves, score, best_score)
            best_index = op("index", "select", improves, index, best_index, typ="u8")
    lines += [f"  ret({best_index})", "end", ""]
    return "\n".join(lines)


def make_workload():
    cases = []
    boundaries = [(0, 0, 0, 0, 0, 0), (1, 1, 1, 0, 1, 1),
                  (2, 1, 4, 1, 4, 1), (2, 1, 4, -3, 4, 1),
                  (2, 1, 4, 3, 4, 1), (-32768, 32767, 65535, -32768, 65535, 65535),
                  (32767, -32768, 65535, 32767, 65535, 65535),
                  (0, 0, 0, 1, 0, 1), (0, 0, 1, -2, 1, 1)]
    cases.extend(boundaries)
    for m0, m1, covariance, gamma in itertools.product([-4, 0, 4], [-4, 0, 4], [-4, 0, 4], [0, 1, 8]):
        cases.append((m0, m1, 4, covariance, 4, gamma))
    rng = random.Random(20261226)
    for _ in range(192):
        cases.append((rng.randint(-32768, 32767), rng.randint(-32768, 32767),
                      rng.randrange(65536), rng.randint(-32768, 32767),
                      rng.randrange(65536), rng.randrange(65536)))
    cases = list(dict.fromkeys(cases))
    return {"schema": "hepta.hia.agent.workload.v1", "warmup_iterations": 0, "repetitions": 1,
            "cases": [{"function": NAME, "arguments": list(args),
                       "expected": {"status": "returned", "values": [oracle(args)]}} for args in cases]}


def main():
    files = {"selector.hia": build_program(), "workload.json": encode(make_workload()),
             "objective.json": encode({"schema": "hepta.hia.agent.objective.v1", "metric": "artifact_bytes",
                                       "min_improvement_ratio": 0.0, "allow_unchanged": True,
                                       "required_claims": ["core_admission", "encoding_check"]}),
             "cost_policy.json": encode({"schema": "hepta.hia.agent.cost-policy.v1", "expected_invocations": "0",
                                         "external_costs_complete": False,
                                         "external_costs": {"model_tokens": None, "model_wall_ns": None,
                                                            "discovery_wall_ns": None}})}
    for name, content in files.items():
        (ROOT / name).write_text(content)
    print(encode({name: {"sha256": hashlib.sha256(content.encode()).hexdigest(), "bytes": len(content.encode())}
                  for name, content in files.items()}), end="")


if __name__ == "__main__":
    main()
