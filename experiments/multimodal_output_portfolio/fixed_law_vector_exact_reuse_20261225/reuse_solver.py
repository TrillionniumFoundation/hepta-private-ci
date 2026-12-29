"""All logical enumeration unchanged; reuse only completed pure numeric backups."""
from fractions import Fraction
from itertools import product
from reuse_dependencies import reference
from reuse_execution import checked
from reuse_cache import NumericalCache
from reuse_index import build_index
from reuse_owner import _wrap

ref = reference()
BOX, admit = ref.admission.BOX, ref.admission.admit
MAX_RECORDS, Continue = ref.contracts.MAX_RECORDS, ref.contracts.Continue
ResourceFailure, Stop = ref.contracts.ResourceFailure, ref.contracts.Stop
exact, work = ref.contracts.exact, ref.contracts.work
load_driver, Trace = ref.kernel.load_driver, ref.recording.Trace
Compiled, Record, record_payload = ref.solver.Compiled, ref.solver.Record, ref.solver.record_payload


def compile_reused(model, hard_work_cap, *, execution, record_limit=MAX_RECORDS, trace=None):
    checked(execution)
    trace = Trace() if trace is None else trace
    if type(trace) is not Trace:
        raise ValueError("The fixed prefix recorder is required")
    ledger = {"record_attempts": 0, "records_completed": 0, "terminal_records": 0,
              "logical_backup_requests": 0, "logical_backup_completed": 0, "risk_terms_completed": 0,
              "actual_backup_attempts": 0, "actual_backup_completed": 0,
              "actual_kernel_attempts": 0, "actual_kernel_completed": 0,
              "actual_coefficient_attempts": 0, "actual_coefficient_completed": 0,
              "cache_hits": 0, "cache_entries": 0, "index_comparisons": 0,
              "index_records_retained": 0, "index_records_omitted": 0}
    trace.emit("before_whole_model_admission")
    try:
        admitted = admit(model)
        work(hard_work_cap)
        if type(record_limit) is not int or not 1 <= record_limit <= MAX_RECORDS:
            raise ValueError("Record limit must be an integer in1..20000")
        trace.emit("model_admitted", model_id=admitted.model_id, cap=hard_work_cap,
                   record_limit=record_limit)
        driver = load_driver()
        cache = NumericalCache(execution, admitted, driver, ledger, trace)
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
                    ledger["logical_backup_requests"] += 1
                    trace.emit("before_logical_backup", node=node_id, action=action.action_id,
                               child_ordinals=tuple(None if c is None else c.ordinal for c in children),
                               nominal=nominal, moments=tuple(moments), ledger=dict(ledger))
                    utility, diagnostic = cache.backup(node_id, action, nominal, children, ordinal)
                    ledger["logical_backup_completed"] += 1
                    trace.emit("logical_backup_returned", diagnostic=diagnostic, utility=utility,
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
        index, certificates = build_index(frontiers, ledger, trace)
        complete = Compiled(admitted, hard_work_cap, frontiers, capacities, ledger, trace)
        return _wrap(complete, index, certificates, execution, cache.snapshot())
    except Exception as error:
        error.vector_ledger = dict(ledger)
        trace.emit("compile_failed", error=repr(error), ledger=dict(ledger))
        raise
