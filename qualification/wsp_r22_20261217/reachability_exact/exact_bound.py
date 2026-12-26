"""Exact rational outer bounds for a declared cached real-valued head.

No autograd, optimization, checkpoint editing, model loading, or network access.
The real surrogate is not the physical unmerged FP32 adapter execution.
"""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import math
import struct
import time
from dataclasses import dataclass
from fractions import Fraction as Q
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
BITS = 128
TARGET = Q(1, 2**110)
L, M = Q(5, 4), Q(1)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def exact_word(value):
    value = float(value)
    require(math.isfinite(value), "finite input word")
    return Q(value)


@dataclass(frozen=True)
class Interval:
    lo: Q
    hi: Q

    def __post_init__(self):
        require(type(self.lo) is Q and type(self.hi) is Q and self.lo <= self.hi,
                "ordered rational interval")

    @staticmethod
    def point(value):
        q = Q(value)
        return Interval(q, q)

    def __add__(self, other):
        if not isinstance(other, Interval):
            other = Interval.point(other)
        return Interval(self.lo + other.lo, self.hi + other.hi)

    __radd__ = __add__

    def __neg__(self):
        return Interval(-self.hi, -self.lo)

    def __sub__(self, other):
        return self + (-other if isinstance(other, Interval) else -Q(other))

    def __mul__(self, other):
        if not isinstance(other, Interval):
            other = Interval.point(other)
        endpoints = (self.lo*other.lo, self.lo*other.hi,
                     self.hi*other.lo, self.hi*other.hi)
        return Interval(min(endpoints), max(endpoints))

    __rmul__ = __mul__

    def absolute_upper(self):
        return max(abs(self.lo), abs(self.hi))


def sqrt_interval(q, bits=BITS):
    q = Q(q)
    require(q >= 0 and type(bits) is int and 0 <= bits <= 512, "sqrt domain")
    grid = 1 << bits
    n = math.isqrt((q.numerator << (2*bits)) // q.denominator)
    lo = Q(n, grid)
    hi = lo if lo*lo == q else Q(n+1, grid)
    require(lo*lo <= q <= hi*hi, "integer square-root enclosure")
    return Interval(lo, hi)


def atan_reciprocal(q, terms):
    total = sum((Q((-1)**k, (2*k+1)*q**(2*k+1))
                 for k in range(terms)), Q())
    following = Q((-1)**terms, (2*terms+1)*q**(2*terms+1))
    return Interval(min(total, total+following), max(total, total+following))


PI = 16*atan_reciprocal(5, 64) - 4*atan_reciprocal(239, 16)
SQRT_TWO_PI = Interval(sqrt_interval(2*PI.lo).lo, sqrt_interval(2*PI.hi).hi)
INV_SQRT_TWO_PI = Interval(1/SQRT_TWO_PI.hi, 1/SQRT_TWO_PI.lo)


def grid_interval(value):
    grid = 1 << BITS
    lo = Q((value.lo.numerator*grid)//value.lo.denominator, grid)
    hi = Q(-((-value.hi.numerator*grid)//value.hi.denominator), grid)
    require(lo <= value.lo <= value.hi <= hi, "outward interval quantization")
    return Interval(lo, hi)


def gelu_interval(x):
    """G(x)=x Phi(x), exact alternating-series enclosure for |x|<=16."""
    x = Q(x)
    require(abs(x) <= 16, "GELU argument exceeds frozen cap")
    q, term, total = x*x/2, Q(1), Q()
    for n in range(2048):
        total += term
        following = -term*q*(2*n+1)/((n+1)*(2*n+3))
        if n+1 >= q and abs(following) <= TARGET:
            series = Interval(min(total, total+following), max(total, total+following))
            return grid_interval(Interval.point(x/2) + x*x*INV_SQRT_TWO_PI*series), n+1
        term = following
    raise ValueError("GELU series did not satisfy frozen remainder bound")


def norm_upper(values):
    s = sum(((v.absolute_upper() if isinstance(v, Interval) else abs(v))**2
             for v in values), Q())
    return sqrt_interval(s).hi


def dot_exact(a, b):
    require(len(a) == len(b), "dot shape")
    return sum((x*y for x, y in zip(a, b, strict=True)), Q())


def dot_interval(a, b):
    require(len(a) == len(b), "interval dot shape")
    return sum((x*y for x, y in zip(a, b, strict=True)), Interval.point(0))


def tensor_file(raw):
    require(len(raw) >= 8, "safetensors extent")
    size = struct.unpack("<Q", raw[:8])[0]
    require(0 < size <= len(raw)-8, "safetensors header")
    header = json.loads(raw[8:8+size])
    out = {}
    for name, meta in header.items():
        if name == "__metadata__":
            continue
        lo, hi = meta["data_offsets"]
        shape = tuple(meta["shape"])
        require(meta["dtype"] == "F32" and 0 <= lo <= hi <= len(raw)-8-size
                and hi-lo == 4*math.prod(shape), "safetensors F32 layout")
        out[name] = np.frombuffer(raw, dtype="<f4", count=(hi-lo)//4,
                                  offset=8+size+lo).reshape(shape).copy()
        require(np.isfinite(out[name]).all(), "finite safetensor")
    return out


def summary(q):
    return {"exact": str(q), "approximation": float(q)}


def run(private):
    started = time.monotonic()
    protocol_raw = (ROOT/"PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    raw = {name: (private/name).read_bytes() for name in protocol["inputs"]}
    for name, data in raw.items():
        require(digest(data) == protocol["inputs"][name], "input SHA256: "+name)
    capture = json.loads(raw["profile_capture.json"])
    with np.load(io.BytesIO(raw["training_snapshot_4.npz"]), allow_pickle=False) as z:
        arrays = {name: z[name].copy() for name in z.files}
    expected = {"post_ln_z": (4,7,768), "parent_hidden": (4,7,768),
                "base_first4_weight": (4,768), "base_first4_bias": (4,),
                "base_output_weight": (1,768), "source_logits": (4,7)}
    for name, shape in expected.items():
        a = arrays[name]
        require(a.dtype == np.dtype("<f4") and a.shape == shape and np.isfinite(a).all(),
                "snapshot shape/type: "+name)
    parent = tensor_file(raw["parent.safetensors"])
    require(parent["model.scorer.3.A"].shape == (1,768)
            and parent["model.scorer.3.B"].shape == (1,1), "rank-one output layout")
    # A single F32 multiply followed by a single F32 add per coordinate.
    # The independent captured SHA is mandatory; no BLAS reduction is used.
    product = np.multiply(parent["model.scorer.3.B"][0,0],
                          parent["model.scorer.3.A"], dtype=np.float32)
    output = np.add(arrays["base_output_weight"], product, dtype=np.float32)
    out_sha = digest(output.tobytes(order="C"))
    require(out_sha == protocol["parent_output_capture_sha256"]
            == capture["arrays"]["parent_scorer_3"]["sha256"], "captured parent output")
    first = np.frombuffer(raw["parent_scorer_1_first4.f32"], dtype="<f4").reshape(4,768)
    require(np.isfinite(first).all(), "finite captured parent first rows")
    P = [[exact_word(v) for v in row] for row in first]
    p = [exact_word(v) for v in output.ravel()]
    bias = [exact_word(v) for v in arrays["base_first4_bias"]]
    q_first = norm_upper(p[:4])
    X = [[[exact_word(v) for v in row] for row in sample] for sample in arrays["post_ln_z"]]
    H = [[[Interval.point(exact_word(v)) for v in row] for row in sample]
         for sample in arrays["parent_hidden"]]
    term_counts, arguments = [], []
    for i in range(4):
        for j in range(7):
            for r in range(4):
                argument = dot_exact(P[r], X[i][j])+bias[r]
                H[i][j][r], terms = gelu_interval(argument)
                term_counts.append(terms)
                arguments.append(abs(argument))
    captured = capture["exact_squared_norms"]
    den = {k: int(v["denominator_scaled_2p298"]) for k,v in captured.items()}
    num = {k: int(v["numerator_scaled_2p298"]) for k,v in captured.items()}
    require(set(den) == {"scorer.1","scorer.3","act_head.2"}
            and all(v>0 for v in den.values()) and all(v>=0 for v in num.values()),
            "original exact budget domains")
    require(40000*num["act_head.2"] <= den["act_head.2"], "fixed ACT layer budget")
    winners = arrays["source_logits"].argmax(axis=1).tolist()
    cached_pairs = []
    for i in range(4):
        nx = [norm_upper(x) for x in X[i]]
        sample = []
        for j in range(7):
            for k in range(j+1,7):
                dx = [a-b for a,b in zip(X[i][j],X[i][k],strict=True)]
                dh = [a-b for a,b in zip(H[i][j],H[i][k],strict=True)]
                pre_gap = max(abs(dot_exact(row,dx)) for row in P)
                sample.append({"j":j,"k":k,"center":dot_interval(p,dh),
                               "dh_norm":norm_upper(dh),
                               "triangle":L*(nx[j]+nx[k]),
                               "shared":L*norm_upper(dx)+M*pre_gap*min(nx[j],nx[k])})
        cached_pairs.append(sample)
    names = protocol["bounds"]
    scenarios = {}
    for scenario in protocol["budget_scenarios"]:
        fixed_cost = num["act_head.2"] if scenario == "source_ACT_fixed" else 0
        remaining = Q(sum(den.values()),160000)-fixed_cost
        require(remaining >= 0, "remaining global budget")
        r1sq = min(Q(den["scorer.1"],40000),remaining)/2**298
        r3sq = min(Q(den["scorer.3"],40000),remaining)/2**298
        r1, r3 = sqrt_interval(r1sq).hi, sqrt_interval(r3sq).hi
        rows = []
        totals = {name:{"strict_winners":0,"strict_pairs":0} for name in names}
        for i, pairs in enumerate(cached_pairs):
            slacks = {name:[] for name in names}
            pair_slacks = {name:[] for name in names}
            retained = []
            w = winners[i]
            for row in pairs:
                j,k,c = row["j"],row["k"],row["center"]
                tri = r1*row["triangle"]
                tight = min(tri,r1*row["shared"])
                out = r3*row["dh_norm"]
                bounds = {"output_only":out,"hidden_only":q_first*tight,
                          "joint_triangle":out+(q_first+r3)*tri,
                          "joint_shared":out+(q_first+r3)*tight}
                absolute_lower = max(c.lo,-c.hi,Q())
                for name, bound in bounds.items():
                    pair_slacks[name].append(absolute_lower-bound)
                    if j == w:
                        slacks[name].append(c.lo-bound)
                    elif k == w:
                        slacks[name].append(-c.hi-bound)
                retained.append({"pair":[j,k],"center_interval":[str(c.lo),str(c.hi)],
                                 "upper_bounds":{name:str(value) for name,value in bounds.items()}})
            detail = {}
            for name in names:
                require(len(slacks[name]) == 6 and len(pair_slacks[name]) == 21,
                        "all frozen rivals and pairs retained")
                positive = all(v>0 for v in slacks[name])
                count = sum(v>0 for v in pair_slacks[name])
                totals[name]["strict_winners"] += int(positive)
                totals[name]["strict_pairs"] += count
                detail[name] = {"all_six_strict":positive,"strict_pairs":count,
                                "minimum_winner_slack":summary(min(slacks[name])),
                                "minimum_pair_slack":summary(min(pair_slacks[name]))}
            rows.append({"snapshot":i+1,"saved_winner":w,"bounds":detail,"pairs":retained})
        scenarios[scenario] = {"r1_squared":str(r1sq),"r3_squared":str(r3sq),
                               "r1_upper":summary(r1),"r3_upper":summary(r3),
                               "rows":rows,"totals":totals}
    return {"schema":"hepta.wsp.cached-head-exact-reachability.result.v1",
            "protocol_sha256":digest(protocol_raw),"source_sha256":digest(Path(__file__).read_bytes()),
            "inputs":protocol["inputs"],"captured_parent_output_sha256":out_sha,
            "parent_first_rows_are_original_captured_words":True,
            "center_reconstruction_padding":0,
            "all_decisive_arithmetic":"exact Fraction with outward rational square-root and GELU intervals",
            "scenarios":scenarios,
            "gelu":{"coordinate_calls":len(term_counts),"min_terms":min(term_counts),
                    "max_terms":max(term_counts),"max_absolute_argument":summary(max(arguments)),
                    "pi_interval":[str(PI.lo),str(PI.hi)]},
            "physical_fp32_stability_count":None,"unmerged_factor_family_covered":False,
            "quality_labels_or_ndu_evaluated":False,"candidate_created":False,
            "new_model_forward_calls":0,"training_steps":0,"new_holdout_rows":0,
            "numpy_used_only_for_fixed_data_io_and_captured_single_multiply_add":np.__version__,
            "elapsed_seconds":time.monotonic()-started}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("private", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    require(not args.output.exists(), "create-only result")
    result = run(args.private)
    with args.output.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"sha256":digest(args.output.read_bytes()),
                      "totals":{k:v["totals"] for k,v in result["scenarios"].items()},
                      "seconds":result["elapsed_seconds"]},sort_keys=True))
