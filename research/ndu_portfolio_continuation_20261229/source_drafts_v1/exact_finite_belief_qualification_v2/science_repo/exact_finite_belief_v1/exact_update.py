"""One exact finite joint-kernel prediction/update; never evaluates NDU or a critic."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json

from .contract import RECORD_BYTES, SCHEMA, Work, admit


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def canonical(value, work):
    work.charge('serializations')
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'),
                     ensure_ascii=True, allow_nan=False).encode('ascii')
    work.charge('serialized_bytes', len(raw))
    if len(raw) > RECORD_BYTES:
        work.fail('RECORD_BYTES')
    return raw


def digest(raw, work):
    work.charge('hash_calls')
    work.charge('hash_bytes', len(raw))
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class BeliefResult:
    status: str
    outcome_keys: tuple
    predicted_q: tuple
    branch_posteriors: tuple
    reachable: tuple
    observed_outcome: tuple | None
    observed_q: Fraction | None
    posterior: tuple | None
    next_visible_state: str | None
    next_step: int | None
    bindings: tuple
    work: tuple
    input_record: bytes
    result_record: bytes
    result_sha256: str


def update(value):
    work = Work()
    data = admit(value, work)
    prior_wire = {'hidden_states': data.hidden_states, 'prior': [pair(x) for x in data.prior]}
    kernel_wire = {'hidden_states': data.hidden_states, 'actions': data.actions,
        'outcomes': data.outcomes, 'kernel': [[[[pair(v) for v in column]
        for column in row] for row in action_rows] for action_rows in data.kernel]}
    request = dict(schema=SCHEMA, **prior_wire,
        **{k: v for k, v in kernel_wire.items() if k != 'hidden_states'},
        selected_action=data.selected_action, observed_outcome=data.observed_outcome,
        context=dict(data.context), origins=dict(data.origins))
    input_record = canonical(request, work)
    work.request_sha256 = digest(input_record, work)
    bindings = {'request_sha256': work.request_sha256,
        'prior_content_sha256': digest(canonical(prior_wire, work), work),
        'kernel_content_sha256': digest(canonical(kernel_wire, work), work),
        'action_content_sha256': digest(canonical({'action': data.selected_action,
            'origin': dict(data.origins)['action_sha256'], 'context': dict(data.context)}, work), work),
        'observation_content_sha256': digest(canonical({'observed': data.observed_outcome,
            'origin': dict(data.origins)['observation_sha256'], 'context': dict(data.context)}, work), work)}
    work.normalized(data.prior)
    for action_rows in data.kernel:
        for row in action_rows:
            work.normalized(v for column in row for v in column)
    q_values, posteriors, reachable = [], [], []
    selected = data.kernel[data.selected_index]
    for y in range(len(data.outcomes)):
        mass = []
        for next_x in range(len(data.hidden_states)):
            total = work.zero()
            for x in range(len(data.hidden_states)):
                total = work.add(total, work.multiply(data.prior[x], selected[x][next_x][y]))
            mass.append(total)
        q = work.zero()
        for value in mass:
            q = work.add(q, value)
        work.charge('support_checks')
        positive = q.numerator > 0
        posterior = tuple(work.divide(v, q) for v in mass) if positive else None
        if posterior is not None:
            work.normalized(posterior)
        q_values.append(q)
        posteriors.append(posterior)
        reachable.append(positive)
    work.normalized(q_values)
    idx = data.observed_index
    status = 'PREDICTED_ONLY' if idx is None else ('UPDATED' if reachable[idx] else 'SUPPORT_MISMATCH')
    observed_q = None if idx is None else q_values[idx]
    posterior = None if idx is None else posteriors[idx]
    next_visible = data.observed_outcome[0] if status == 'UPDATED' else None
    next_step = dict(data.context)['step'] + 1 if status == 'UPDATED' else None
    result = dict(schema='hepta.exact-finite-belief.result.v1', status=status,
        bindings=bindings, context=dict(data.context), origins=dict(data.origins),
        predicted=[dict(outcome=key, q=pair(q), reachable=live,
            posterior=None if post is None else [pair(v) for v in post])
            for key, q, live, post in zip(data.outcomes, q_values, reachable, posteriors)],
        observed_outcome=data.observed_outcome, observed_q=None if observed_q is None else pair(observed_q),
        posterior=None if posterior is None else [pair(v) for v in posterior],
        next_visible_state=next_visible, next_step=next_step,
        work_before_result_encoding=dict(work.snapshot()),
        provenance_authenticated=False, actual_encoder_connected=False, critic_evaluated=False,
        natural_kernel_error=None, learned_prior_error=None, calibration_coverage=None,
        physical_cost=None, integer_limb_work=None)
    result_record = canonical(result, work)
    result_sha = digest(result_record, work)
    return BeliefResult(status, data.outcomes, tuple(q_values), tuple(posteriors), tuple(reachable),
        data.observed_outcome, observed_q, posterior, next_visible, next_step,
        tuple(sorted(bindings.items())), work.snapshot(), input_record, result_record, result_sha)
