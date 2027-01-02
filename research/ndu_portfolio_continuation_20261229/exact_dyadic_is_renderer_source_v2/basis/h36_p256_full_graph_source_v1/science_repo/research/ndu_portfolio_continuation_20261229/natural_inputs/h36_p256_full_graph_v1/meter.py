"""The inherited Work, bounded operation totals, and retained late failures."""
from finite_census_interval_v2 import interval_fixed as f
from h36_p256_fixed_family_v1.common import begin, entry, fail
from h36_p256_fixed_family_v1.selection import need

MAX_STEPS = 160000
COSTS = {"point": 2, "rational": 8, "add": 4, "sub": 6, "mul": 16,
         "div": 16, "intersect": 2, "interval": 2}
OPS = {"point": f.point, "rational": f.rational, "add": f.add,
       "sub": f.sub, "mul": f.mul, "div": f.div,
       "intersect": f.intersect, "interval": f.Interval}
STAGES = frozenset(("entry", "profile", "source_bytes", "source_file", "owner_capture",
    "snapshot", "freeze_graph", "raw_node", "raw_edge", "converted_domain",
    "scope", "table_row", "tail_domain", "node_begin", "node_choice",
    "policy_node", "node_commit", "current", "path_slot", "path_record",
    "node_bytes", "chunk_bytes", "policy_bytes", "table_bytes", "source_check",
    "owner_check", "record_bytes", "original_hashes", "finish", "numeric_finish"))


class Meter:
    def __init__(self, work, progress, inputs):
        begin(work, progress, inputs)
        self.work, self.p = work, progress
        progress.update(steps_attempted=0, steps_completed=0,
            operation_attempts={}, operation_returns={}, last_operation=None,
            numeric_provisional=None, numeric_returned=False, partial_operations=[])
        try:
            entry(work, progress)
            self.step("entry", 65536, lambda: None)
        except BaseException as error:
            fail(progress, error)
            raise

    def step(self, kind, units, function, arguments=()):
        need(kind in STAGES or kind in OPS, "CLOSED_WORK_KIND")
        need(type(units) is int and 0 < units <= 32*1024*1024,
             "BOUNDED_POSITIVE_RESERVATION")
        p, work = self.p, self.work
        need(p["steps_attempted"] < MAX_STEPS, "FULL_GRAPH_STEP_CAP")
        p["steps_attempted"] += 1
        p["operation_attempts"][kind] = p["operation_attempts"].get(kind, 0) + 1
        record = dict(kind=kind, arguments=arguments, value=None, returned=False)
        p["last_operation"] = record
        if kind in OPS:
            need(len(p["partial_operations"]) < 16, "PARTIAL_OPERATION_CAP")
            p["partial_operations"].append(record)
        work.check()
        work.take("h36_full_graph." + kind, units)
        value = function()
        record["value"], record["returned"] = value, True
        p["steps_completed"] += 1
        p["operation_returns"][kind] = p["operation_returns"].get(kind, 0) + 1
        work.check()
        return value

    def group(self, name):
        self.p["operation_group"] = name
        self.p["partial_operations"] = []

    def call(self, kind, *arguments):
        need(kind in OPS, "FIXED_PRIMITIVE")
        return self.step(kind, COSTS[kind], lambda: OPS[kind](*arguments), arguments)

    def failed(self, error):
        fail(self.p, error)
