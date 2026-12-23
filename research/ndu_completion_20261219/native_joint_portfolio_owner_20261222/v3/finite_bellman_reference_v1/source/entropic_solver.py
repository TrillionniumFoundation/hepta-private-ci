"""Finite DAG interval backups. No discount, contraction, or Native F64 claim."""
from fractions import Fraction
import resource
import time
import interval_math as im
from mp1_graph import ContractError, Q32, TERMINAL, from_word, require


class Budget:
    def __init__(self, limits):
        self.limits, self.atoms, self.ticks = limits, 0, 0
        self.wall_start, self.cpu_start = time.monotonic_ns(), time.process_time_ns()
        self.previous_tick = im.tick
        def guarded_tick(name, amount=1):
            self.check()
            require(self.ticks + amount <= limits["interval_ticks"], "INTERVAL_TICK_LIMIT")
            self.ticks += amount
            self.previous_tick(name, amount)
        im.tick = guarded_tick

    def check(self):
        require(time.monotonic_ns() - self.wall_start <= self.limits["program_wall_seconds"] * 10**9,
                "PROGRAM_WALL_LIMIT")

    def admit_atoms(self, count):
        self.check()
        require(self.atoms + count <= self.limits["backup_atom_visits"], "BACKUP_ATOM_LIMIT")
        self.atoms += count

    def snapshot(self):
        return dict(wall_ns=time.monotonic_ns() - self.wall_start,
                    cpu_ns=time.process_time_ns() - self.cpu_start,
                    rss_peak_process_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    admitted_backup_atom_visits=self.atoms, interval_ticks=self.ticks,
                    interval_counts=dict(im.COUNTS))

    def restore_tick(self):
        im.tick = self.previous_tick


def usage(before, after):
    out = {key: after[key] - before[key] for key in
           ("wall_ns", "cpu_ns", "admitted_backup_atom_visits", "interval_ticks")}
    out["rss_peak_process_kib"] = after["rss_peak_process_kib"]
    out["interval_counts"] = {key: value - before["interval_counts"].get(key, 0)
                             for key, value in after["interval_counts"].items()}
    return out


def interval_record(record):
    require(type(record) is dict and set(record) == {"lo", "hi", "denominator_power"}
            and type(record["denominator_power"]) is int
            and record["denominator_power"] == im.BITS, "INTERVAL_RECORD")
    return im.Interval(int(record["lo"]), int(record["hi"]))


def ratio_text(value):
    return str(value.numerator) + "/" + str(value.denominator)


def backup(action, continuations, eta_word, budget):
    budget.admit_atoms(len(action["atoms"]))
    xs = [im.Interval.ratio(atom["reward_raw"], Q32) + continuations[atom["next_state_id"]]
          for atom in action["atoms"]]
    if len(xs) == 1 or all(x.lo == x.hi == xs[0].lo for x in xs):
        return xs[0]
    eta = im.Interval.fraction(Fraction.from_float(from_word(eta_word)))
    center = im.Interval(min(x.lo for x in xs), min(x.lo for x in xs))
    moment = im.ZERO
    for atom, x in zip(action["atoms"], xs):
        moment = moment + im.exp(-(eta * (x - center))).times(atom["count"])
    moment = moment.over(action["sample_count"])
    # The vendor ce() helper divides by 5; it is deliberately never called.
    ce = center + (-im.log(moment)) / eta
    return im.Interval(max(ce.lo, min(x.lo for x in xs)),
                       min(ce.hi, max(x.hi for x in xs)))


def certify_argmax(table):
    lower_max = max(value.lo for value in table.values())
    excluded = [key for key, value in table.items() if value.hi < lower_max]
    if len(table) == 1:
        return dict(status="certified_singleton", action=next(iter(table)), excluded_actions=excluded)
    for key, value in table.items():
        upper_other = max(other.hi for name, other in table.items() if name != key)
        if value.lo > upper_other:
            return dict(status="certified_strict_unique", action=key, excluded_actions=excluded,
                        separation_lower=ratio_text(Fraction(value.lo - upper_other, im.SCALE)))
    return dict(status="unresolved_overlap", action=None, excluded_actions=excluded,
                unresolved_actions=[key for key in table if key not in excluded])


def evaluate(graph, index, budget, trace, fixed_values=None):
    """fixed_values=None computes V*; otherwise computes T(bar V), never V*."""
    values, tables, certificates = {TERMINAL: im.ZERO}, {}, {}
    quantity = "optimal_value" if fixed_values is None else "frozen_target_math_backup"
    for sid in index["order"]:
        budget.check()
        start = budget.snapshot()
        row = dict(state_id=sid, rank=index["nodes"][sid]["rank"], quantity=quantity,
                   status="evaluating", q={}, native_numeric_error_certified=False)
        trace.append(row)
        table = tables[sid] = {}
        try:
            for action in index["nodes"][sid]["actions"]:
                value = backup(action, values if fixed_values is None else fixed_values,
                               graph["eta_bits_hex"], budget)
                table[action["action_id"]] = value
                row["q"][action["action_id"]] = value.record()
            values[sid] = im.Interval(max(v.lo for v in table.values()), max(v.hi for v in table.values()))
            certificates[sid] = certify_argmax(table)
            row.update(status="enclosed", value=values[sid].record(),
                       value_width=ratio_text(Fraction(values[sid].hi - values[sid].lo, im.SCALE)),
                       argmax=certificates[sid])
        except Exception as error:
            row.update(status="unresolved_error", error_type=type(error).__name__, error=str(error))
            raise
        finally:
            row["usage"] = usage(start, budget.snapshot())
    return dict(values=values, tables=tables, certificates=certificates, quantity=quantity)


def point_map(words):
    return {sid: im.Interval.binary64(from_word(word)) for sid, word in words.items()}
