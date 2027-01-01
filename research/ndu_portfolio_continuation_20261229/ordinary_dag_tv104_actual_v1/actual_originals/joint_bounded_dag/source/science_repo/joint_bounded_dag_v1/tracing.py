"""Shared-work tracing; no local budget or clock is constructed."""
from categorical256_ndu_interval_v1 import interval_fixed as f
from .inherited_arithmetic import Arithmetic, _ALLOWED


class Trace:
    def __init__(self, work, progress):
        self.work, self.p = work, progress

    def step(self, name, function, units=1, arguments=()):
        p = self.p
        p.location, p.last_arguments = name, arguments
        p.steps_attempted += 1
        self.work.check()
        self.work.take("bounded_dag." + name, units)
        result = function()
        p.last_value = result
        p.steps_completed += 1
        self.work.check()
        return result

    def take(self, name, units=1):
        self.work.take(name, units)

    def check(self):
        self.work.check()

    def atomic(self, name, reservation, function, argument):
        self.p.location = name
        record = dict(kind=name, argument=argument, result=None, completed=False)
        self.p.last_atomic = record
        def capture(value):
            result = function(value)
            record.update(result=result, completed=True)
            return result
        return self.work.atomic(name, reservation, capture, argument)


class TracedArithmetic(Arithmetic):
    def __init__(self, trace):
        super().__init__(trace)
        self.trace = trace

    def call(self, name, *arguments):
        if name not in _ALLOWED:
            raise ValueError("CLOSED_PRIMITIVE_SET")
        if name == "sqrt_bounds":
            return self.work.atomic(name, 1, f.sqrt_bounds, arguments[0])
        return self.trace.step(name, lambda: getattr(f, name)(*arguments),
                               arguments=arguments)

    def interval(self, lo, hi):
        return self.trace.step("interval", lambda: f.Interval(lo, hi),
                               arguments=(lo, hi))
