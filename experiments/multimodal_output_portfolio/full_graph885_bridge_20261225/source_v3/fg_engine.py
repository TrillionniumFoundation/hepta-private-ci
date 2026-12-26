"""Same real 400-state graph, all nine gradients, and a separate frozen Emit3."""
from dataclasses import dataclass
import math
import time
import numpy as np
from fg_parameters import admit, identity, snapshot, flatten

class ModelFailure(RuntimeError):
    pass

@dataclass
class Value:
    owner: object
    parameter_id: str
    parameters: dict
    ndu: float
    ce: float
    gradient: object
    objective_kind: object
    operation_ids: tuple

class Engine:
    def __init__(self, reference, external, store, baseline, observed, mean, signal, provider):
        self.ref, self.ext, self.store = reference, external, store
        if tuple(reference.core.SHAPES) != tuple(baseline):
            raise ValueError("Wrong original parameter profile")
        self.baseline_parameters = snapshot(baseline)
        self.baseline_id = identity(self.baseline_parameters)
        self.observed, self.mean = observed.copy(), mean.copy()
        n = len(self.observed)
        for a, shape in ((self.observed, (n, 64)), (self.mean, (64,))):
            if (type(a) is not np.ndarray or a.dtype != np.dtype("<f8") or a.shape != shape
                    or not np.isfinite(a).all() or np.any(a < 0) or np.any(a > 1)
                    or np.any(a[..., reference.core.MISSING] != 0)):
                raise ValueError("Exact finite observed-only F64 profile required")
            a.flags.writeable = False
        if not 1 <= n <= 16:
            raise ValueError("This bridge admits at most sixteen contexts")
        if (type(signal) is not reference.signal.FrozenVisibleKernel
                or type(provider) is not reference.dep.target_law.FrozenAffineLawMap):
            raise ValueError("Only the frozen declared synthetic laws are admitted")
        self.signal, self.provider = signal, provider
        self.signal_id, self.provider_id = signal.identity(), provider.identity()
        self.calls, self.sequence = [], 0
        self.store.capture("REQUEST", {"baseline": self.baseline_parameters,
                           "observed": self.observed, "mean": self.mean,
                           "signal": signal, "offline_target_provider": provider})
        self.baseline_ce = self.static_ce(self.baseline_parameters)
        self.store.event("baseline_fixed", {"parameter_id": self.baseline_id,
                            "ce": self.baseline_ce, "deployment_work": 3})

    def check(self):
        if (identity(self.baseline_parameters) != self.baseline_id
                or self.signal.identity() != self.signal_id
                or self.provider.identity() != self.provider_id):
            raise ValueError("An independent baseline or law changed")

    def call(self, name, function, *args, **kwargs):
        self.check()
        self.store.gate()
        index = self.sequence
        self.sequence += 1
        self.store.event("before_call", {"id": index, "name": name})
        completed, result, trace = False, None, None
        call_wall, call_cpu = time.monotonic(), time.process_time()
        try:
            with self.ext.counting.trace_calls(self.ref, len(self.observed)) as trace:
                result = function(*args, **kwargs)
                completed = True
            # Do not validate a completed result before preserving it.
            self.store.capture(f"call{index:05d}_{name}", result, completed_call={
                "id": index, "name": name, "status": "computation_returned",
                "counts": self.ext.counting.public_counts(trace),
                "exposed_call_wall_seconds": time.monotonic() - call_wall,
                "exposed_call_process_cpu_seconds": time.process_time() - call_cpu})
        except Exception as error:
            row = {"id": index, "name": name,
                   "status": "computation_completed_retention_failed" if completed else "call_failed",
                   "error": repr(error),
                   "counts": self.ext.counting.public_counts(trace) if trace is not None else None}
            self.calls.append(row)
            try:
                self.store.capture(f"call{index:05d}_failure_prefix",
                    {"row": row, "last_completed_state":
                     None if trace is None else trace.get("last_completed_state")})
            except Exception as retention_error:
                raise RuntimeError("Failure-prefix retention failed; stop the run") from retention_error
            if not completed and isinstance(error, (ValueError, FloatingPointError)):
                raise ModelFailure(str(error)) from error
            raise
        row = {"id": index, "name": name, "status": "returned_and_retained",
               "counts": self.ext.counting.public_counts(trace)}
        self.calls.append(row)
        self.store.event("after_call", row)
        self.check()
        return result

    def static_ce(self, parameters):
        p = snapshot(parameters)
        d = self.ref.dep
        prepared = self.call("static_prepare", d.physical.prepare, p, self.observed, self.mean)
        state = self.call("static_initial", d.q.initial_state, p["body"], prepared.encoded, p["adapter"])
        features = self.call("static_readout", d.physical.readout, state)
        outputs = self.call("static_head", lambda: features @ p["head_w"] + p["head_b"])
        law = self.call("static_target_law", self.provider.bind, self.observed)
        terminal = self.call("static_terminal", d.terminal.terminal, outputs, self.observed, law)
        values = terminal.value - 3 * self.ref.core.PRICE
        scores = -self.ref.core.ETA * values
        maximum = float(scores.max())
        result = -(maximum + math.log(math.fsum(math.exp(float(x) - maximum)
                    for x in scores) / len(scores))) / self.ref.core.ETA
        self.store.capture(f"static_ce{self.sequence:05d}", {"ce": result, "values": values})
        if not math.isfinite(result):
            raise FloatingPointError("Nonfinite complete fixed baseline CE")
        return result

    def assess(self, parameters, *, gradient_kind=None):
        if gradient_kind not in (None, "external", "ndu"):
            raise ValueError("Explicit mathematical objective required")
        self.check()
        p = snapshot(parameters)
        parameter_id = identity(p)
        first = self.sequence
        self.store.capture(f"parameters{first:05d}", p)
        tree = self.call("forward", self.ref.core.forward, p, self.observed, self.mean, self.signal)
        # The forward receives no target law; offline scoring follows its retained return.
        law = self.call("target_law", self.provider.bind, self.observed)
        ndu = self.call("ndu", self.ref.objective.evaluate, tree, law)
        external = self.call("external", self.ext.objective.evaluate,
                             self.ref, tree, law, shared_ndu=ndu)
        paths = self.call("path_law", self.ref.support.path_law, tree, ndu)
        independent_ce = self.call("independent_ce", self.ref.support.external_net_ce, paths)
        gradient = None
        if gradient_kind == "ndu":
            gradient, input_bar, diagnostics = self.call("ndu_reverse",
                self.ref.adjoint.gradients, tree, ndu, self.provider)
        elif gradient_kind == "external":
            gradient, input_bar, diagnostics = self.call("external_reverse",
                self.ext.adjoint.gradients, self.ref, tree, external, self.provider)
        # All preceding returns have been retained before these acceptance checks.
        if (abs(independent_ce - external.external_ce) > 3e-13
                or identity(p) != parameter_id):
            raise AssertionError("Full path CE or complete parameter ownership differs")
        if gradient is not None:
            flatten(gradient, gradient=True)
            if (diagnostics["edge_reverse_sweeps"] != 20
                    or diagnostics["initial_reverse_sweeps"] != 1):
                raise AssertionError("The complete 20-edge/one-initial pullback is required")
        result = Value(self, parameter_id, p, -ndu.loss, external.external_ce,
                       gradient, gradient_kind, tuple(range(first, self.sequence)))
        self.store.event("assessment_validated", {"parameter_id": parameter_id,
              "ndu": result.ndu, "external_ce": result.ce,
              "gradient_kind": gradient_kind, "baseline_parameter_id": self.baseline_id,
              "baseline_ce": self.baseline_ce})
        return result
