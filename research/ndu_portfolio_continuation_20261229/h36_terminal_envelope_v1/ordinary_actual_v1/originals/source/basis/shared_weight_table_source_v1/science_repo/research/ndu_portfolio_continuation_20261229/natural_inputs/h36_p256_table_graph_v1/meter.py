"""The inherited Work with closed stages, exact reservations and late prefixes."""
from h36_p256_fixed_family_v1.common import begin, entry, fail
from h36_p256_fixed_family_v1.selection import need
from h36_p256_full_graph_v1.meter import COSTS, OPS, STAGES as OLD_STAGES

MAX_STEPS = 260000
STAGES = OLD_STAGES | frozenset((
    "h1_input", "h1_record", "h1_records", "grid_derive", "inverse_record",
    "table_query", "query_index", "policy_size", "chunk_size", "query_bytes",
    "index_bytes", "manifest_size", "table_scope", "counter_check",
    "retention_metadata"))
PARTIAL = frozenset(OPS) | frozenset(("table_query",))


class Meter:
    def __init__(self, work, progress, inputs):
        begin(work, progress, inputs)
        self.work, self.p = work, progress
        progress.update(steps_attempted=0, steps_completed=0,
            operation_attempts={}, operation_returns={}, last_operation=None,
            numeric_provisional=None, numeric_returned=False,
            partial_operations=[], query_values=[], query_indices=[],
            query_pending=None, query_attempts=0, query_returns=0)
        try:
            entry(work, progress)
            self.step("entry", 65536, lambda: None)
        except BaseException as error:
            fail(progress, error)
            raise

    def step(self, kind, units, function, arguments=()):
        need(kind in STAGES or kind in OPS, "CLOSED_TABLE_WORK_KIND")
        need(type(units) is int and 0 < units <= 32*1024*1024,
             "BOUNDED_POSITIVE_RESERVATION")
        p, work = self.p, self.work
        need(p["steps_attempted"] < MAX_STEPS, "TABLE_GRAPH_STEP_CAP")
        p["steps_attempted"] += 1
        p["operation_attempts"][kind] = p["operation_attempts"].get(kind, 0) + 1
        record = dict(kind=kind, arguments=arguments, value=None, returned=False)
        p["last_operation"] = record
        if kind in PARTIAL:
            need(len(p["partial_operations"]) < 16, "PARTIAL_OPERATION_CAP")
            p["partial_operations"].append(record)
        try:
            work.check()
            work.take("h36_table_graph." + kind, units)
            value = function()
            record["value"], record["returned"] = value, True
            p["steps_completed"] += 1
            p["operation_returns"][kind] = p["operation_returns"].get(kind, 0) + 1
            work.check()
            return value
        except BaseException as error:
            self.failed(error)
            raise

    def group(self, name):
        need(type(name) is str and 1 <= len(name) <= 48, "BOUNDED_OPERATION_GROUP")
        self.p["operation_group"] = name
        self.p["partial_operations"] = []

    def call(self, kind, *arguments):
        need(kind in OPS, "FIXED_PRIMITIVE")
        return self.step(kind, COSTS[kind], lambda: OPS[kind](*arguments), arguments)

    def failed(self, error):
        fail(self.p, error)
