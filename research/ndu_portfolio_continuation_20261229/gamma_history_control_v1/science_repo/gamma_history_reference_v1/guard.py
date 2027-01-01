"""Finite reservations for the independent integer reference; no internal Work."""
from contextlib import contextmanager
from fixed_law_multimodal_optimizer_v2.control import Work

def finite_work(work, map_cap):
    if type(work) is not Work:
        raise TypeError("exact original M9 Work required")
    if (type(work.limit) is not int or not 0 <= work.limit <= 100000000
            or type(work.units) is not int or not 0 <= work.units <= work.limit
            or any(type(x) is not int or not 0 <= x < 1 << 63 for x in
                   (work.calls, work.attempted_units, work.started_ns))
            or type(work.deadline_ns) is not int or work.deadline_ns.bit_length() > 63
            or work.deadline_ns - work.started_ns > 300000000000
            or type(work.expired) is not bool
            or work.attempted_units < work.units):
        raise ValueError("finite nonrefundable caller Work fields")
    if (type(work.secondary) is not list or len(work.secondary) > 16
            or any(type(x) is not str or len(x) > 128 for x in work.secondary)
            or type(work.by_kind) is not dict or len(work.by_kind) > map_cap
            or type(work.library_observed) is not dict or len(work.library_observed) > 16):
        raise ValueError("bounded original Work collections")
    for mapping in (work.by_kind, work.library_observed):
        if any(type(k) is not str or not 1 <= len(k) <= 128
               or not k.isascii() or type(v) is not int or not 0 <= v < 1 << 63
               for k, v in mapping.items()):
            raise ValueError("finite Work map key/value fields")
    if sum(work.by_kind.values()) != work.units:
        raise ValueError("nonrefundable Work ledger sum")
    return dict(limit=work.limit, started_ns=work.started_ns,
                deadline_ns=work.deadline_ns, units=work.units, calls=work.calls,
                attempted_units=work.attempted_units, by_kind=dict(work.by_kind),
                library_observed=dict(work.library_observed), secondary=tuple(work.secondary))


def final_work(work, binding):
    current = finite_work(work, 256)
    if any(current[key] != binding[key] for key in ("limit", "started_ns", "deadline_ns")):
        raise ValueError("caller budget/absolute clock identity changed")
    if any(current[key] < binding[key] for key in ("units", "calls", "attempted_units")):
        raise ValueError("caller Work counters decreased")
    for name in ("by_kind", "library_observed"):
        if any(key not in current[name] or current[name][key] < value
               for key, value in binding[name].items()):
            raise ValueError("caller Work ledger reset or refund")
    if current["secondary"][:len(binding["secondary"])] != binding["secondary"]:
        raise ValueError("caller Work secondary prefix changed")
    work.check()



class ReferenceMeter:
    def __init__(self, work, trace):
        if type(work) is not Work or type(trace) is not dict or trace:
            raise TypeError("original caller Work and fresh reference trace required")
        self.binding = finite_work(work, 192)
        self.work, self.trace, self.stack = work, trace, []
        trace.update(returned=False, local_units_by_kind={}, completed_blocks={},
                     partial={}, primary=None, primary_traceback=None, secondary=[],
                     diagnostic_lost=False, entry_units_before=work.units,
                     work_before=work.snapshot())
        work.check()

    def tick(self, kind, count=1):
        self.work.check()
        if type(count) is not int or count < 0 or not self.stack:
            raise ArithmeticError("finite charged reference scope required")
        top = self.stack[-1]
        top[1] += count
        counts = self.trace["local_units_by_kind"]
        counts[kind] = counts.get(kind, 0) + count
        if top[1] > top[2]:
            raise ArithmeticError("reference local reservation exceeded: " + top[0])

    @contextmanager
    def block(self, kind, reservation):
        self.work.take("reference." + kind, reservation)
        frame = [kind, 0, reservation]
        self.stack.append(frame)
        primary = None
        try:
            yield
            self.work.check()
        except BaseException as error:
            primary = error
            raise
        finally:
            try:
                popped = self.stack.pop()
                if popped is not frame:
                    raise ArithmeticError("reference charge stack corrupted")
                self.trace["partial"]["last_block"] = tuple(frame)
                self.work.check()
                if primary is None:
                    done = self.trace["completed_blocks"]
                    done[kind] = done.get(kind, 0) + 1
            except BaseException as secondary:
                if primary is None:
                    raise
                self.secondary("block_final", secondary)

    def secondary(self, stage, error):
        try:
            if len(self.trace["secondary"]) < 16:
                self.trace["secondary"].append((stage, error, error.__traceback__))
            else:
                self.trace["diagnostic_lost"] = True
        except BaseException:
            try:
                self.trace["diagnostic_lost"] = True
            except BaseException:
                pass

    def failed(self, primary):
        try:
            self.trace["primary"] = primary
            self.trace["primary_traceback"] = primary.__traceback__
        except BaseException:
            pass
        def snapshot():
            finite_work(self.work, 256)
            self.trace["work_after_failure"] = self.work.snapshot()
        for stage, action in (
                ("failed_flag", lambda: self.trace.update(returned=False)),
                ("message", lambda: self.trace.update(primary_message=str(primary)[:4096])),
                ("work", snapshot)):
            try:
                action()
            except BaseException as error:
                self.secondary(stage, error)


def integer(value, bits=4096):
    if type(value) is not int or value.bit_length() > bits:
        raise ValueError("bounded exact reference integer required")
    return value

def library_snapshot(work):
    from fixed_law_multimodal_optimizer_v2.control import f, e
    fixed = {"integer_square_root_calls"}
    elementary = {"h_evaluations", "cosh_series_terms", "log_series_terms",
                  "inverse_calls", "inverse_point_calls", "inverse_iterations"}
    for mapping, names in ((f.WORK, fixed), (e.WORK, elementary)):
        if type(mapping) is not dict or len(mapping) != len(names) or set(mapping) != names:
            raise ValueError("original finite library-counter schema")
        if any(type(v) is not int or not 0 <= v < 1 << 64 for v in mapping.values()):
            raise ValueError("original finite library counters")
    return work._before()
