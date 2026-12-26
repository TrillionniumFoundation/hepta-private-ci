"""Entered/completed computation counts and durable hooks for the new graph."""
from dataclasses import dataclass, field
from observation_dependencies import q


@dataclass
class Ledger:
    sink: object
    entered: dict = field(default_factory=dict)
    completed: dict = field(default_factory=dict)
    return_retention_failures: list = field(default_factory=list)

    def call(self, kind, label, operation):
        self.sink.reserve_return()
        self.sink.event("before_call", kind=kind, label=label, entered_before=self.entered.copy())
        # An intent/preflight failure is not an actual operator invocation.
        self.entered[kind] = self.entered.get(kind, 0)+1
        result = operation()
        self.completed[kind] = self.completed.get(kind, 0)+1
        try:
            self.sink.retain_return(kind, label, result, self.entered.copy(), self.completed.copy())
        except BaseException as error:
            self.return_retention_failures.append({"kind": kind, "label": label,
                "computation_completed": True, "error_type": type(error).__name__,
                "error": str(error), "retention": self.sink.return_retention_status()})
            raise
        return result

    def segment(self, parameters, inputs, initial, count, label):
        initial.validate()
        current = initial.copy()
        steps = []
        self.sink.arrays(label+"_initial", {"state": current.flat(), "held_input": inputs})
        for index in range(count):
            tick = self.call("qvi_step", label+":"+str(index), lambda: q.step(parameters, current, inputs))
            self.sink.arrays(label+"_tick"+str(index), {"state": tick.state.flat(),
                "observations": tick.observations, "drive": tick.drive, "target": tick.target,
                "velocity": tick.velocity, "events": tick.events})
            steps.append(tick)
            current = tick.state
        import numpy as np
        held = np.broadcast_to(inputs, (count,)+inputs.shape).copy()
        return q.Rollout(parameters.copy(), held, initial.copy(), steps)
