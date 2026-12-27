"""Online guard accounting; imports interval arithmetic only inside a guard fit."""
import importlib
import json
import os
import time

GUARDED_ARM = "armijo_a_guarded_backtracking"


def clocks():
    return time.process_time(), time.perf_counter()


def elapsed(start):
    return {"cpu_seconds": time.process_time() - start[0],
            "wall_seconds": time.perf_counter() - start[1]}


def durable_append(stream, row):
    stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
    stream.flush()
    os.fsync(stream.fileno())


class GuardSession:
    def __init__(self, seed, data, protocol, state, proof_budget):
        start = clocks()
        self.seed = seed
        self.protocol = protocol
        self.cache = {}
        self.checks = 0
        self.cache_hits = 0
        self.true_stops = 0
        self.compute_cpu = self.compute_wall = 0.0
        self.io_cpu = self.io_wall = 0.0
        first_import = "guard_curvature" not in __import__("sys").modules
        self.module = importlib.import_module("guard_curvature")
        if state["proofs"] is None:
            state["proofs"] = (state["output"] / "CURVATURE_PROOFS.jsonl").open("x")
            state["checks"] = (state["output"] / "GUARD_CHECKS.jsonl").open("x")
        self.proof_stream, self.check_stream = state["proofs"], state["checks"]
        before_propagations = proof_budget["world_propagations"]
        proof = self.module.build_family_bound(data, protocol, proof_budget)
        self.proof = proof
        self.mu = proof["mu_lower"]
        row = {"seed": seed, "arm": GUARDED_ARM, "algorithm_rule": "monotone_backtracking",
               "first_helper_import_in_this_fit": first_import, "proof": proof,
               "global_world_propagations_before": before_propagations,
               "global_world_propagations_after": proof_budget["world_propagations"]}
        durable_append(self.proof_stream, row)
        self.setup_cost = elapsed(start)
        self.first_helper_import = first_import
        self.proof_budget = proof_budget

    def check(self, index, raw, current_bound, step):
        start = clocks()
        self.checks += 1
        self.proof_budget["guard_checks"] += 1
        if self.checks > 48 or self.proof_budget["guard_checks"] > self.protocol["guard"]["maximum_guard_checks"]:
            raise RuntimeError("Predeclared online guard check budget exceeded")
        if (len(raw) != 2 or any(type(value) is not int for value in raw)
                or raw[0] != raw[1] or abs(raw[0]) > self.protocol["parameter_bound_q32"]):
            raise ValueError("Guard input must be the current feasible tied Q32 state")
        gradient = current_bound["tied_derivative"]
        # Hex keys preserve exact binary64 identity; validation happens in stop_bound.
        key = (tuple(raw), tuple(value.hex() for value in gradient))
        cached = key in self.cache
        if not cached:
            self.cache[key] = self.module.stop_bound(self.mu, gradient)
        else:
            self.cache_hits += 1
        decision = self.cache[key]
        computation = elapsed(start)
        self.compute_cpu += computation["cpu_seconds"]
        self.compute_wall += computation["wall_seconds"]
        row = {"seed": self.seed, "arm": GUARDED_ARM, "algorithm_rule": "monotone_backtracking",
               "before_candidate_index": index, "completed_candidate_proposals": index - 1,
               "parameters_q32": raw[:], "step_q32": step, "cached": cached,
               "decision": decision, "computation_cost_excluding_log_io": computation}
        io_start = clocks()
        durable_append(self.check_stream, row)
        io_cost = elapsed(io_start)
        self.io_cpu += io_cost["cpu_seconds"]
        self.io_wall += io_cost["wall_seconds"]
        if decision["stop"]:
            self.true_stops += 1
            if self.true_stops != 1:
                raise AssertionError("Fit must stop at its first true online guard")
        return decision

    def summary(self):
        return {"enabled": self.proof["proved"], "mu_lower": self.mu,
                "checks": self.checks, "distinct_state_checks": len(self.cache),
                "cache_hits": self.cache_hits, "true_stops": self.true_stops,
                "unique_world_propagations": self.proof["unique_world_propagations"],
                "interval_operations": self.proof["directed_interval_operations"],
                "first_helper_import_in_this_fit": self.first_helper_import,
                "setup_cost_including_import_proof_and_durable_log": self.setup_cost,
                "check_compute_cpu_seconds": self.compute_cpu,
                "check_compute_wall_seconds": self.compute_wall,
                "check_log_cpu_seconds": self.io_cpu,
                "check_log_wall_seconds": self.io_wall,
                "cost_scope": "All fields are nested inside guard fit/outer measured cost; never add them twice.",
                "proof_reason": self.proof["reason"]}


def close_guard_state(state):
    start = clocks()
    for name in ("proofs", "checks"):
        if state[name] is not None:
            state[name].flush()
            os.fsync(state[name].fileno())
            state[name].close()
    return elapsed(start)
