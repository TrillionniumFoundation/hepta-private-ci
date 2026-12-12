"""Integer operation counts only. No matrices, model, solver or benchmark."""
import hashlib
import json
from pathlib import Path


def tri(r):
    return r * (r + 1) // 2


def chol(r):
    return r * (r + 1) * (2*r + 1) // 6


def numerical_core(d, k, n):
    # The first row initializes the means. h remaining contrast rows.
    h = n - 1
    def primal():
        return 3*d*d + 3*d + 4*d*k
    def online(m):
        return 2*m*m + (4*d + 1)*m + 3*d + 1 + 4*d*k
    def batch(m):
        return tri(m)*(2*d-1) + m + chol(m) + 2*k*m*m + d*k*(2*m-1)
    def first_false(predicate):
        return next(m for m in range(2*d+2) if not predicate(m))
    threshold = first_false(lambda m:online(m)<primal())
    memory = first_false(lambda m:m*d+tri(m)<tri(d))
    state = d*k + d+k
    return {
        "N":n, "features":d, "outputs":k, "effective_centered_rows":h,
        "one_last_dual_helmert":batch(h), "one_last_dual_ordinary_centered":batch(n),
        "all_prefix_dual_recomputed_helmert":sum(batch(m) for m in range(1,h+1)),
        "all_prefix_dual_append":sum(online(m) for m in range(h)),
        "all_prefix_explicit_primal":h * primal(),
        "dual_append_core_less_if_prior_contrasts_below":threshold,
        "packed_dual_state_smaller_if_contrasts_below":memory,
        "packed_primal_continuation_bytes":8*(state+tri(d)),
        "packed_dual_continuation_bytes":8*(state+h*d+tri(h)),
        "optional_centered_targets_for_dual_revalidation_bytes":8*h*k,
        "requested_extra_bias_reductions_for_all_h_prefixes":2*d*k*h,
    }


if __name__ == "__main__":
    print(json.dumps({"schema":"hepta.ridge-dense-core-operations.v1",
        "source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "model_calls":0, "solver_calls":0, "benchmarks":0,
        "units":"one scalar +,-,*,/,sqrt counted equally; packed state excludes audit logs, buffers, code, constants and count",
        "cases":[numerical_core(d,4,n) for n,d in ((8,31),(8,3072),(128,31))]},
        indent=2,sort_keys=True))
