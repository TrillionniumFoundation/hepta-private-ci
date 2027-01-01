"""Finite derived table, including every original returned h1 enclosure."""
from finite_census_interval_v2 import interval_fixed as f
from h36_p256_fixed_family_v1.numerics import _profile
from h36_p256_fixed_family_v1.selection import need, digest, encode, sha
from .contract import Grid
from .h1_nodes import one_node, complete_calls

MAX_TABLE_BYTES = 65536
INITIAL_GRAPH_GENERATION = "976f80d30bbcec7e7c803e2a39b7925ad0f02d7cc33128416d44613075885124"


def build_grid(n, source_generation, m):
    """Internal N1..N32; the public producer selects exactly N32 once."""
    need("grid_build" not in m.p, "NO_TABLE_RETRY_OR_REPLACEMENT")
    build = dict(calls=[], raw_nodes=[], in_progress=None, solve_attempts=0,
        solve_returns=0, calls_raw=None, calls_digest=None, prepared=None,
        derived=None, provisional=None, returned=False)
    m.p["grid_build"] = build
    try:
        def prepare():
            _profile()
            digest(source_generation)
            need(type(n) is int and n in (1, 2, 4, 8, 16, 32), "BOUNDED_DYADIC_GRID")
            need(f.RHO.lo == f.RHO.hi == 4*f.LAMBDA.lo
                 and f.SCALE//256 < f.LAMBDA.lo == f.LAMBDA.hi < f.SCALE//128
                 and f.RATE.lo == f.RATE.hi == f.SCALE//32,
                 "EXACT_SHARED_INVERSE_PROFILE")
            shift = 251-(n.bit_length()-1)
            step = 129 << shift
            xs = tuple(-(129*f.SCALE//32)+i*step for i in range(n+1))
            need(xs[-1] == 0 and len(xs) <= 33, "FINITE_EXACT_GRID_AXIS")
            prepared = dict(n=n, shift=shift, step=step, xs=xs)
            build["prepared"] = prepared
            return prepared
        prepared = m.step("grid_derive", 4096, prepare)
        for index, x in enumerate(prepared["xs"]):
            one_node(index, x, m)
        complete_calls(m)

        def derive():
            need(len(build["raw_nodes"]) == n+1
                 and build["solve_attempts"] == build["solve_returns"] == n+1,
                 "ALL_DISTINCT_H1_NODES_RETURNED")
            raw = build["raw_nodes"]
            lower, upper = [], [0]*(n+1)
            for value in raw:
                lower.append(max(lower[-1], value.lo) if lower else value.lo)
            for index in range(n, -1, -1):
                upper[index] = min(upper[index+1], raw[index].hi) if index < n else raw[index].hi
            need(all(-4*f.SCALE <= lo <= hi <= 0 for lo, hi in zip(lower, upper))
                 and all(lower[i] <= lower[i+1] and upper[i] <= upper[i+1]
                         for i in range(n)), "MONOTONE_NODE_ENCLOSURES")
            eta = max(hi-lo for lo, hi in zip(lower, upper))
            jump = max(lower[i+1]-lower[i] for i in range(n))
            need(eta <= 1 << 128 and 0 <= jump < prepared["step"],
                 "RETURNED_NODE_WIDTH_AND_SLOPE")
            p, a, step = f.LAMBDA.lo, f.SCALE+3*f.LAMBDA.lo, prepared["step"]
            need(0 < p < 1 << 249 and 0 < a < 1 << 257
                 and 0 < step < 1 << 259, "BEFORE_CURVATURE_PRODUCT_BITS")
            numerator, denominator = p*step*step*f.SCALE, 8*a*a*a
            need(numerator < 1 << 1024 and denominator < 1 << 774,
                 "CURVATURE_RATIONAL_BITS")
            error = (numerator+denominator-1)//denominator
            need(0 <= error < f.SCALE, "FINITE_CURVATURE_RAW_BOUND")
            out = dict(lower=tuple(lower), upper=tuple(upper), eta=eta,
                       max_jump=jump, error=error)
            build["derived"] = out
            return out
        derived = m.step("grid_derive", 4096, derive)

        def record():
            raw = encode(dict(schema="hepta.h36-shared-inverse-table.v1",
                source_generation=source_generation,
                initial_graph_generation=INITIAL_GRAPH_GENERATION,
                profile_words=f.PROFILE_WORDS, denominator_bits=f.BITS, n=n,
                shift=prepared["shift"], step_raw=prepared["step"],
                rhs_raw=prepared["xs"],
                original_nodes=[[v.lo, v.hi] for v in build["raw_nodes"]],
                lower=derived["lower"], upper=derived["upper"],
                curvature_error_raw=derived["error"], eta_raw=derived["eta"],
                max_jump_raw=derived["max_jump"], slope_denominator=prepared["step"],
                original_h1_calls_digest=build["calls_digest"],
                physical_owner_actions=0, purpose="NUMERICAL_INVERSE_TABLE_ONLY"),
                MAX_TABLE_BYTES)
            out = Grid(n, prepared["shift"], prepared["step"], derived["lower"],
                derived["upper"], derived["error"], derived["eta"],
                derived["max_jump"], raw, sha(raw), build["calls_digest"])
            build["provisional"] = out
            return out
        out = m.step("inverse_record", 2*MAX_TABLE_BYTES, record)
        build["returned"] = True
        m.p["grid"] = out
        return out
    except BaseException as error:
        m.failed(error)
        raise
