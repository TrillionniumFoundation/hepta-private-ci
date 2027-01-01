"""A shared finite reservation budget and persistent cooperative deadline."""
from time import monotonic_ns
from categorical256_ndu_interval_v1 import interval_fixed as f, elementary as e

MAX_UNITS = 100_000_000
MAX_SECONDS = 300


class BudgetStop(Exception):
    pass


class OptimizationDeadline(TimeoutError):
    pass


class Work:
    def __init__(self, limit, deadline_ns):
        if type(limit) is not int or not 0 <= limit <= MAX_UNITS:
            raise ValueError("bounded integer operation reservation limit required")
        if type(deadline_ns) is not int or deadline_ns.bit_length() > 63:
            raise TypeError("bounded integer monotonic deadline required")
        self.started_ns = monotonic_ns()
        if deadline_ns - self.started_ns > MAX_SECONDS * 1_000_000_000:
            raise ValueError("deadline exceeds the supported 300-second horizon")
        self.limit, self.deadline_ns = limit, deadline_ns
        self.units = self.attempted_units = self.calls = 0
        self.expired = False
        self.by_kind, self.library_observed, self.secondary = {}, {}, []

    def check(self):
        if self.expired or monotonic_ns() >= self.deadline_ns:
            self.expired = True
            raise OptimizationDeadline("persistent optimization deadline")

    def take(self, kind, units=1):
        self.check()
        self.calls += 1
        self.attempted_units += units
        if self.units + units > self.limit:
            raise BudgetStop("reservation exhausted before " + kind)
        self.units += units
        self.by_kind[kind] = self.by_kind.get(kind, 0) + units

    def _before(self):
        return {**{"fixed." + k: v for k, v in f.WORK.items()},
                **{"elementary." + k: v for k, v in e.WORK.items()}}

    def _observe(self, before):
        after = self._before()
        if set(before) != set(after):
            raise ArithmeticError("pinned library work schema changed")
        for key, value in after.items():
            if type(value) is not int or value < before[key]:
                raise ArithmeticError("library counters were reset or corrupted")
            self.library_observed[key] = self.library_observed.get(key, 0) + value - before[key]

    def atomic(self, kind, reservation, function, argument):
        self.take(kind, reservation)
        before = self._before()
        primary = None
        try:
            result = function(argument)
        except BaseException as exc:
            primary = exc
            raise
        finally:
            try:
                self._observe(before)
                self.check()
            except BaseException as secondary:
                if primary is None:
                    raise
                try:
                    if len(self.secondary) < 16:
                        self.secondary.append(type(secondary).__name__)
                except BaseException:
                    pass
        return result

    def snapshot(self):
        return dict(reserved_units=self.units, attempted_units=self.attempted_units,
            reservation_limit=self.limit, metered_entries=self.calls,
            by_kind=dict(self.by_kind), library_observed=dict(self.library_observed),
            elapsed_ns=monotonic_ns() - self.started_ns, deadline_ns=self.deadline_ns,
            expired=self.expired, secondary_types=tuple(self.secondary),
            counter_scope="single isolated thread; inherited library is not reset")
