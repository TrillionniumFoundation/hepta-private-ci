"""Two logical cells for a fixed quadratic endpoint map; exact rational updates."""
import hashlib
import json
from fractions import Fraction as F
from quadratic_chart import Work, Rejected, derive_contract, dyadic_round, norm

SCHEMA = "hepta.nonlinear-async-cells.v1"
MAX_EVENTS = 256
MAX_PACKET = 8192


def wire(x):
    return [str(x.numerator), str(x.denominator)]


def encode(value):
    if type(value) is F:
        return wire(value)
    if type(value) is tuple or type(value) is list:
        return [encode(x) for x in value]
    if type(value) is dict:
        return {k: encode(v) for k, v in value.items()}
    return value


def canonical(value):
    return json.dumps(encode(value), sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def instance():
    A = ((F(1), F(0)), (F(0), F(1)))
    Q = (((F(1, 256), F(1, 256)), (F(1, 256), F(1, 256))),
         ((F(1, 64), F(1, 128)), (F(1, 128), F(0))))
    return A, Q, (F(1050881, 16810000), F(0))


def validate_schedule(schedule, B=2):
    if type(B) is not int or B != 2:
        raise Rejected("this implementation has two scalar owners and B=2")
    if type(schedule) is not list or not B <= len(schedule) <= MAX_EVENTS:
        raise Rejected("finite schedule length")
    if any(type(i) is not int or i not in (0, 1) for i in schedule):
        raise Rejected("exact scalar owner")
    for k in range(len(schedule) - B + 1):
        if set(schedule[k:k+B]) != {0, 1}:
            raise Rejected("bounded update coverage violated")
    return schedule


def unique_object(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise Rejected("duplicate JSON key")
        out[k] = v
    return out


def decode_fraction(x, work):
    if type(x) is not list or len(x) != 2 or any(type(t) is not str for t in x):
        raise Rejected("fraction wire shape")
    if any(len(t) > 1024 for t in x):
        raise Rejected("fraction text cap")
    numerator, denominator = int(x[0]), int(x[1])
    if denominator <= 0:
        raise Rejected("positive denominator required")
    value = work.number(F(numerator, denominator))
    if wire(value) != x:
        raise Rejected("noncanonical rational")
    return value


def read_query(raw, context, owner, event, tau, work, counts):
    counts["query_reads_attempted"] += 1
    if type(raw) is not bytes or len(raw) > MAX_PACKET:
        raise Rejected("packet byte cap")
    counts["query_bytes_read"] += len(raw)
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
    if type(obj) is not dict or set(obj) != {"schema", "context", "event", "owner", "reads"}:
        raise Rejected("query fields")
    if raw != canonical(obj):
        raise Rejected("noncanonical JSON bytes")
    if obj["schema"] != "hepta.nonlinear-async-query.v1" or obj["context"] != context:
        raise Rejected("context identity")
    if type(obj["owner"]) is not int or obj["owner"] != owner:
        raise Rejected("query owner")
    if type(obj["event"]) is not int or obj["event"] != event:
        raise Rejected("query event")
    if type(obj["reads"]) is not list or len(obj["reads"]) != 2:
        raise Rejected("read vector dimension")
    values = []
    for j, row in enumerate(obj["reads"]):
        if type(row) is not dict or set(row) != {"coordinate", "state_index", "value"}:
            raise Rejected("read fields")
        stamp = row["state_index"]
        if type(row["coordinate"]) is not int or row["coordinate"] != j:
            raise Rejected("read coordinate")
        if type(stamp) is not int or not max(0, event-tau) <= stamp <= event:
            raise Rejected("message freshness or future timestamp")
        if j == owner and stamp != event:
            raise Rejected("own coordinate must be current")
        values.append(decode_fraction(row["value"], work))
    counts["query_reads_completed"] += 1
    return tuple(values)


def row_value(A, Q, i, z, work, counts):
    counts["row_evaluations_attempted"] += 1
    n = len(z)
    linear = work.total(work.mul(A[i][j], z[j]) for j in range(n))
    quadratic = work.total(work.mul(Q[i][j][k], work.mul(z[j], z[k]))
                           for j in range(n) for k in range(n))
    answer = work.add(linear, quadratic)
    counts["row_evaluations_completed"] += 1
    return answer


def plan_events(contract, tolerance, B, tau, work):
    error = work.mul(2, contract.rho)
    floor = work.div(contract.epsilon, work.sub(1, contract.q))
    if error < floor:
        raise Rejected("initial error envelope below rounding floor")
    rows = []
    for epoch in range(MAX_EVENTS // (B + tau) + 1):
        residual_bound = work.mul(work.add(1, contract.q), error)
        rows.append(dict(epoch=epoch, event_threshold=epoch*(B+tau),
                         error_bound=error, residual_bound=residual_bound))
        if residual_bound <= tolerance:
            return epoch*(B+tau), rows
        error = work.add(work.mul(contract.q, error), contract.epsilon)
    return None, rows


def run_async(*, tau, bits=80, tolerance=F(1, 10**18),
              forced_events=None, source_identities=None, progress=None):
    if progress is None:
        progress = {}
    if type(progress) is not dict or progress:
        raise Rejected("progress must be an empty plain dict")
    progress.update(schema="hepta.nonlinear-async-progress.v1", status="started",
                    stage="preflight", work_created=False,
                    work_snapshot_complete=False, scientific_completed=False)
    try:
        result = _run_async_impl(tau=tau, bits=bits, tolerance=tolerance,
            forced_events=forced_events, source_identities=source_identities,
            progress=progress)
    except BaseException as error:
        progress.update(status="failed", error_type=type(error).__name__,
                        error=str(error), failed_stage=progress.get("stage"))
        raise
    finally:
        work = progress.pop("_work", None)
        if work is not None:
            try:
                progress["work"] = work.snapshot()
                progress["work_snapshot_complete"] = True
            except BaseException as error:
                progress.update(status="failed", snapshot_error_type=type(error).__name__,
                                snapshot_error=str(error))
                raise
    progress["status"] = "completed"
    progress["scientific_completed"] = True
    return result


def _run_async_impl(*, tau, bits=80, tolerance=F(1, 10**18),
                    forced_events=None, source_identities=None, progress):
    if type(tau) is not int or not 0 <= tau <= 16:
        raise Rejected("delay bound")
    if type(bits) is not int or not 1 <= bits <= 256:
        raise Rejected("grid bits")
    if forced_events is not None and (type(forced_events) is not int or not 2 <= forced_events <= MAX_EVENTS):
        raise Rejected("forced event budget")
    if source_identities is None or type(source_identities) is not dict:
        raise Rejected("explicit source identities required")
    if not source_identities or any(type(k) is not str or type(v) is not str or
            len(v) != 64 or any(c not in "0123456789abcdef" for c in v)
            for k, v in source_identities.items()):
        raise Rejected("source identity shape")
    work = Work(max_ops=200000, max_bits=8192)
    progress.update(_work=work, work_created=True, stage="contract")
    counts = dict(query_reads_attempted=0, query_reads_completed=0, query_bytes_read=0,
                  row_evaluations_attempted=0, row_evaluations_completed=0,
                  update_rows_attempted=0, update_rows_completed=0,
                  final_audit_rows_attempted=0, final_audit_rows_completed=0,
                  logical_query_bytes=0, logical_reply_bytes=0,
                  messages_serialized=0, events_completed=0)
    progress["counts"] = counts
    tolerance = work.number(tolerance)
    if tolerance <= 0:
        raise Rejected("positive tolerance")
    A, Q, d = instance()
    A, Q, d, contract = derive_contract(A, Q, d, F(1, 4),
                                      F(1, 1 << (bits+1)), work)
    B = 2
    progress["stage"] = "planning"
    planned_events, envelopes = plan_events(contract, tolerance, B, tau, work)
    progress["planned_events"] = planned_events
    events = planned_events if forced_events is None else forced_events
    progress["requested_events"] = events
    if type(events) is not int or not 2 <= events <= MAX_EVENTS:
        raise Rejected("no qualified finite event budget")
    schedule = validate_schedule([k % 2 for k in range(events)], B)
    progress["stage"] = "context"
    payload = dict(schema=SCHEMA, parent="explicit-zero-polynomial-parent",
        F="(theta1+theta3^2/4,theta2+theta1*theta3/8)",
        R=((F(1), F(0)), (F(0), F(1)), (F(1, 8), F(1, 8))),
        A=A, Q=Q, d=d, rho=contract.rho, bits=bits, B=B, tau=tau,
        tolerance=tolerance, sources=source_identities)
    context_bytes = canonical(payload)
    context = hashlib.sha256(context_bytes).hexdigest()
    counts["context_serialized_once_bytes"] = len(context_bytes)
    counts["logical_initial_context_bytes_two_recipients"] = 2*len(context_bytes)
    history = [(F(0), F(0))]
    progress["history"] = history
    trace = []
    progress["trace"] = trace
    progress["stage"] = "updates"
    for k, owner in enumerate(schedule):
        progress.update(last_event_attempted=k, last_owner_attempted=owner)
        counts["update_rows_attempted"] += 1
        stamps = [k if j == owner else max(0, k-tau) for j in range(2)]
        query = dict(schema="hepta.nonlinear-async-query.v1", context=context,
            event=k, owner=owner, reads=[dict(coordinate=j, state_index=stamps[j],
                value=history[stamps[j]][j]) for j in range(2)])
        raw = canonical(query)
        counts["messages_serialized"] += 1
        counts["logical_query_bytes"] += len(raw)
        read = read_query(raw, context, owner, k, tau, work, counts)
        if norm(read) > contract.rho:
            raise Rejected("mixed read outside product box")
        value = row_value(A, Q, owner, read, work, counts)
        raw_next = work.add(d[owner], work.sub(read[owner], value))
        rounded = dyadic_round(raw_next, bits, work)
        counts["update_rows_completed"] += 1
        next_z = list(history[-1])
        next_z[owner] = rounded
        next_z = tuple(next_z)
        if norm(next_z) > contract.rho:
            raise Rejected("new coordinate outside proved product box")
        reply = dict(schema="hepta.nonlinear-async-reply.v1",
            context=context, event=k, owner=owner, state_index=k+1, value=rounded)
        reply_raw = canonical(reply)
        if len(reply_raw) > MAX_PACKET:
            raise Rejected("reply byte cap")
        counts["messages_serialized"] += 1
        counts["logical_reply_bytes"] += len(reply_raw)
        history.append(next_z)
        counts["events_completed"] += 1
        trace.append(dict(event=k, owner=owner, read=read, timestamps=stamps,
            raw_update=raw_next, rounded_update=rounded, state=next_z,
            query_sha256=hashlib.sha256(raw).hexdigest(),
            query_bytes=len(raw), reply_sha256=hashlib.sha256(reply_raw).hexdigest(),
            reply_bytes=len(reply_raw)))
    progress["stage"] = "final_audit"
    final = history[-1]
    values = []
    for i in range(2):
        counts["final_audit_rows_attempted"] += 1
        values.append(row_value(A, Q, i, final, work, counts))
        counts["final_audit_rows_completed"] += 1
    progress["stage"] = "postprocess"
    residual = tuple(work.sub(values[i], d[i]) for i in range(2))
    residual_inf = norm(residual)
    posterior = work.div(residual_inf, work.sub(1, contract.q))
    final_epoch = events // (B+tau)
    while len(envelopes) <= final_epoch:
        error = work.add(work.mul(contract.q, envelopes[-1]["error_bound"]), contract.epsilon)
        epoch = len(envelopes)
        envelopes.append(dict(epoch=epoch, event_threshold=epoch*(B+tau), error_bound=error,
            residual_bound=work.mul(work.add(1, contract.q), error)))
    event_bound = envelopes[final_epoch]
    return dict(schema=SCHEMA, status="target_met" if residual_inf <= tolerance else "budget_without_target",
        target_met=residual_inf <= tolerance, synthetic_polynomial=True,
        arbitrary_LLM_qualification=False, physical_network_measured=False,
        logical_cell_count=2, physical_worker_processes=1,
        model_checkpoint_reads=0, autograd_calls=0, derivative_information_used=True,
        old_solver_calls=0, input=dict(tau=tau, bits=bits, tolerance=tolerance),
        context=context, context_payload=payload,
        contract=dict(beta=contract.beta, gamma=contract.gamma, rho=contract.rho,
            epsilon=contract.epsilon, q=contract.q, invariant_slack=contract.invariant_slack),
        planned_events=planned_events, forced_events=forced_events,
        event_bound=event_bound, history=history, trace=trace,
        final_z=final, final_H=tuple(values), residual=residual,
        residual_inf=residual_inf, posterior_distance_bound=posterior,
        protected_output=values[1], counts=counts, work=work.snapshot())
