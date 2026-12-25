"""Complete public-policy frontiers, exact per-law risks and nominal F64 NDU."""
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from types import MappingProxyType
from vector_admission import BOX, admit
from vector_contracts import MAX_RECORDS, Continue, ResourceFailure, Stop, exact, work
from vector_kernel import backup, load_driver
from vector_recording import Trace


@dataclass(frozen=True)
class Record:
    ordinal: int
    node_id: str
    action_id: str
    law_ids: tuple
    moments: tuple
    utility: float
    max_work: int
    local_work: int
    children: tuple

    @property
    def plan(self):
        return (self.action_id, tuple(None if c is None else c.plan for c in self.children))


def record_payload(record):
    return {"ordinal": record.ordinal, "node": record.node_id, "action": record.action_id,
            "law_ids": record.law_ids, "moments": record.moments, "utility": record.utility,
            "max_work": record.max_work, "local_work": record.local_work,
            "children": tuple(None if c is None else c.ordinal for c in record.children)}


class Compiled:
    def __init__(self, admitted, root_cap, frontiers, capacities, ledger, trace):
        self.admitted, self.root_cap = admitted, root_cap
        self.frontiers = MappingProxyType(dict(frontiers))
        self.capacities = MappingProxyType(dict(capacities))
        self.ledger = MappingProxyType(dict(ledger))
        self.trace = trace
        self._issued = {}
        self._records = {id(r): r for rows in frontiers.values() for r in rows}

    @property
    def records(self):
        return self.frontiers[self.admitted.model.root]

    def select_root(self, moment_bounds, work_cap=None):
        from vector_promises import select_root
        return select_root(self, moment_bounds, work_cap)

    def against_baseline(self, baseline):
        if (type(baseline) is not Record or self._records.get(id(baseline)) is not baseline
                or baseline.node_id != self.admitted.model.root):
            raise ValueError("The baseline must be a complete root witness from this exact compilation")
        return self.select_root(tuple(zip(baseline.law_ids, baseline.moments)))

    def commit_baseline(self, baseline):
        """Start the supplied complete public baseline, without claiming it is optimal."""
        from vector_promises import _issue
        if (type(baseline) is not Record or self._records.get(id(baseline)) is not baseline
                or baseline.node_id != self.admitted.model.root):
            raise ValueError("A complete root baseline from this exact compilation is required")
        return _issue(self, baseline, baseline.law_ids, baseline.moments, self.root_cap)


def compile_model(model, hard_work_cap, *, record_limit=MAX_RECORDS, trace=None):
    trace = Trace() if trace is None else trace
    if type(trace) is not Trace:
        raise ValueError("The fixed prefix recorder is required")
    ledger = {"record_attempts": 0, "records_completed": 0, "terminal_records": 0,
              "implicit_attempted": 0, "implicit_completed": 0, "risk_terms_completed": 0}
    trace.emit("before_whole_model_admission")
    try:
        admitted = admit(model)
        work(hard_work_cap)
        if type(record_limit) is not int or not 1 <= record_limit <= MAX_RECORDS:
            raise ValueError("Record limit must be an integer in1..20000")
        trace.emit("model_admitted", model_id=admitted.model_id, cap=hard_work_cap,
                   record_limit=record_limit)
        driver = load_driver()
        frontiers, capacities = {}, {}

        def reserve(node_id, action_id):
            ledger["record_attempts"] += 1
            trace.emit("before_record", node=node_id, action=action_id, ledger=dict(ledger))
            if ledger["record_attempts"] > record_limit:
                raise ResourceFailure("The complete-frontier record limit was exceeded")
            return ledger["record_attempts"]-1

        def solve(node_id, remaining):
            capacities[node_id] = remaining
            node = admitted.nodes[node_id]
            output = []
            for action in node.actions:
                if action.work > remaining:
                    trace.emit("action_exceeds_remaining_work", node=node_id, action=action.action_id,
                               local_work=action.work, remaining=remaining)
                    continue
                if type(action) is Stop:
                    ordinal = reserve(node_id, action.action_id)
                    record = Record(ordinal, node_id, action.action_id, node.active_ids,
                        tuple(v for _, v in action.moments),
                        admitted.terminal_values[node_id, action.action_id], action.work, action.work, ())
                    ledger["terminal_records"] += 1
                    output.append(record)
                    ledger["records_completed"] += 1
                    trace.emit("record_completed", record=record_payload(record))
                    continue
                if type(action) is not Continue:
                    raise ValueError("An unknown action passed admission")
                choices = tuple((None,) if child is None else solve(child, remaining-action.work)
                                for child in action.children)
                if any(not rows for rows in choices):
                    continue
                risk_rows = dict(action.probabilities)
                nominal = admitted.nominal_probabilities[node_id, action.action_id]
                for children in product(*choices):
                    ordinal = reserve(node_id, action.action_id)
                    moments = []
                    for key in node.active_ids:
                        total = Fraction(0)
                        for event, p in enumerate(risk_rows[key]):
                            if p:
                                child = children[event]
                                if child is None or key not in child.law_ids:
                                    raise ValueError("Positive law mass lost its same-law child coordinate")
                                value = child.moments[child.law_ids.index(key)]
                                term = exact(p*action.cost_factors[event]*value, "risk contribution", positive=True)
                                total = exact(total+term, "composed moment", positive=True)
                                ledger["risk_terms_completed"] += 1
                        moments.append(total)
                    ledger["implicit_attempted"] += 1
                    trace.emit("before_implicit", node=node_id, action=action.action_id,
                               child_ordinals=tuple(None if c is None else c.ordinal for c in children),
                               nominal=nominal, moments=tuple(moments), ledger=dict(ledger))
                    utility, diagnostic = backup(driver, action, nominal, children)
                    ledger["implicit_completed"] += 1
                    trace.emit("implicit_returned", diagnostic=diagnostic, utility=utility,
                               ledger=dict(ledger))
                    if not BOX[0] <= utility <= BOX[1]:
                        raise FloatingPointError("A fee-adjusted continuation exits the inherited child box")
                    maximum = action.work + max(c.max_work for c in children if c is not None)
                    if maximum > remaining:
                        raise AssertionError("A composed policy exceeded its inherited remaining work")
                    record = Record(ordinal, node_id, action.action_id, node.active_ids,
                                    tuple(moments), utility, maximum, action.work, children)
                    output.append(record)
                    ledger["records_completed"] += 1
                    trace.emit("record_completed", record=record_payload(record), driver=diagnostic)
            frontiers[node_id] = tuple(output)
            return frontiers[node_id]

        solve(model.root, hard_work_cap)
        trace.emit("complete_frontier", root_records=len(frontiers[model.root]), ledger=dict(ledger))
        return Compiled(admitted, hard_work_cap, frontiers, capacities, ledger, trace)
    except Exception as error:
        error.vector_ledger = dict(ledger)
        trace.emit("compile_failed", error=repr(error), ledger=dict(ledger))
        raise
