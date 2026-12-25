"""Actual completed work, partial attempts, durable steps and numeric checkpoints."""
import json
import os
from pathlib import Path
import time
import numpy as np
from qualification_records import save_tree


class Records:
    def __init__(self, output, deadline):
        self.output, self.deadline = Path(output), deadline
        self.stream = (self.output/'STEPS.jsonl').open('x')
        self.events, self.io_failures = 0, []
        self.stats = dict(forward_attempts=0, forward_completed=0, reverse_attempts=0,
                          reverse_completed=0, body_steps=0, optimizer_updates=0)
        self.work, self.reverse_work, self.models = {}, {}, {}
        self.last_attempt = self.last_trace = self.last_reverse = None

    def clock(self):
        if time.monotonic() >= self.deadline:
            raise TimeoutError('fixed 1800-second training deadline exhausted')

    def emit(self, value):
        value = dict(value, ordinal=self.events)
        try:
            self.stream.write(json.dumps(value, sort_keys=True, allow_nan=False)+'\n')
            self.stream.flush(); os.fsync(self.stream.fileno())
        except BaseException as exc:
            self.io_failures.append(type(exc).__name__)
            raise
        self.events += 1

    def forward(self, model, parameters, x, u0, phase):
        self.clock()
        self.stats['forward_attempts'] += 1
        self.last_attempt = dict(kind='forward', phase=phase, ordinal=self.stats['forward_attempts'])
        self.last_trace = self.last_reverse = None
        trace = model.forward(parameters, x, u0=u0)
        self.last_trace = trace
        self.stats['forward_completed'] += 1
        if trace.work['distinct_body_steps'] != 3 or trace.work['root_actor_calls'] != 1:
            raise ValueError('fixed complete three-route body/actor work')
        self.stats['body_steps'] += int(trace.work['distinct_body_steps'])
        for key, value in trace.work.items():
            if type(value) is int:
                self.work[key] = self.work.get(key, 0)+value
        self.clock()
        return trace

    def reverse(self, model, trace, phase):
        self.clock()
        self.stats['reverse_attempts'] += 1
        self.last_attempt = dict(kind='reverse', phase=phase, ordinal=self.stats['reverse_attempts'])
        reverse = model.reverse(trace)
        self.last_reverse = reverse
        self.stats['reverse_completed'] += 1
        for key, value in reverse['work'].items():
            if type(value) is int:
                self.reverse_work[key] = self.reverse_work.get(key, 0)+value
        self.clock()
        return reverse

    def body_counters(self):
        return {name: dict(controller_scalar_solves=model.body.controller.scalar_solves_total,
                           population_forward_solves=sum(c.forward_solves for c in model.body.cells),
                           population_adjoint_solves=sum(c.adjoint_solves for c in model.body.cells))
                for name, model in self.models.items()}

    def save_partial(self):
        save_tree(self.output, 'PARTIAL_LAST_CALL', dict(attempt=self.last_attempt,
                  trace=self.last_trace, reverse=self.last_reverse, counts=self.stats,
                  completed_forward_work=self.work, completed_reverse_work=self.reverse_work,
                  body_counters=self.body_counters()))

    def close(self):
        try:
            self.stream.flush(); os.fsync(self.stream.fileno()); self.stream.close()
        except BaseException as exc:
            self.io_failures.append(type(exc).__name__)
            raise


class Trajectory:
    """One fit's all-parameter, gradient and Adam trajectories, including failures."""
    def __init__(self, parameters):
        self.parameters = {name: [p.copy()] for name, p in parameters.items()}
        self.gradients = {name: [] for name in parameters}
        self.first, self.second, self.clocks = {}, {}, []
        self.gradient_steps, self.completed_steps = [], []

    def gradient(self, values, step):
        for name, value in values.items():
            self.gradients[name].append(value.copy())
        self.gradient_steps.append(step)

    def updated(self, parameters, adam, step):
        for name, value in parameters.items():
            self.parameters[name].append(value.copy())
        for name in adam.names:
            self.first.setdefault(name, []).append(adam.first[name].copy())
            self.second.setdefault(name, []).append(adam.second[name].copy())
        self.clocks.append(dict(adam.steps))
        self.completed_steps.append(step)

    def arrays(self, parameters):
        def stack(values, shape):
            return np.stack(values) if values else np.empty((0, *shape), dtype=np.float64)
        return dict(parameters={name: stack(rows, parameters[name].shape) for name, rows in self.parameters.items()},
                    gradients={name: stack(rows, parameters[name].shape) for name, rows in self.gradients.items()},
                    adam_first={name: stack(rows, parameters[name].shape) for name, rows in self.first.items()},
                    adam_second={name: stack(rows, parameters[name].shape) for name, rows in self.second.items()},
                    gradient_steps=self.gradient_steps, completed_steps=self.completed_steps, clocks=self.clocks)
