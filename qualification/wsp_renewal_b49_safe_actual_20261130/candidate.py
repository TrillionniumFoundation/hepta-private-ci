"""One independent serialized B-only model and original numerical evaluation."""
import json
import os
from pathlib import Path
import numpy as np


def serialized(base, rows, directory, dc, helpers):
    original = dc.head(base)
    radius = dc.exact_radius(original, rows)
    if not radius['within_shared_ball']:
        return None, dict(status='OUTSIDE_ORIGINAL_SHARED_BALL', radius=radius)
    model, checked_radius = dc.model_with_head(base, rows, 'B')
    if checked_radius != radius:
        raise ArithmeticError('exact radius disagreement')
    path = Path(directory) / 'CANDIDATE.model.json.gz'; pin = dc.save(path, model)
    with path.open('rb') as f: os.fsync(f.fileno())
    loaded = dc.read(path); actual = dc.head(loaded)
    if actual.tobytes() != rows.tobytes() or actual[:3].tobytes() != original[:3].tobytes():
        raise ArithmeticError('represented candidate or original Q words changed')
    protected = json.loads(dc.canonical(loaded))
    protected['network']['w2'] = base['network']['w2']; protected['network']['b2'] = base['network']['b2']
    if dc.canonical(protected) != dc.canonical(base):
        raise ArithmeticError('serialized protected field words changed')
    if not dc.exact_radius(original, actual)['within_shared_ball']:
        raise ArithmeticError('roundtrip exceeded exact original radius')
    return actual, dict(status='SERIALIZED_B49_EXACT_BALL_PASSED', radius=radius,
        model={k: pin[k] for k in ('bytes', 'sha256')}, head_sha256=helpers.sha(actual.tobytes()),
        Q147_words_unchanged=True, all_non_head_fields_unchanged=True, complete_model_roundtrip=True)


def evaluate(graph, h, head, old, vg, core, work, prefix, budget, must_flip):
    before = dict(vg.WORK); budget()
    core.charge(work, 'candidate_cached_head_calls_attempted')
    scores, belief, logits = vg.strict_scores(head, h)
    core.charge(work, 'candidate_cached_head_calls_completed')
    prefix.update(scores=scores, belief=belief, logits=logits)
    gate = core.policy_gate(old['detail']['scores'], scores,
        np.asarray(graph['masks'], dtype=bool), np.asarray(graph['terminal'], dtype='<f8'), must_flip)
    budget(); core.charge(work, 'candidate_policy_pairs_attempted')
    report, detail = vg.evaluate(graph, scores, old['detail']['occupancy'])
    core.charge(work, 'candidate_policy_pairs_completed')
    prefix.update(detail=detail, report=report)
    values = core.value_gate(old['detail'], detail, old['report'], report)
    delta = {k: vg.WORK[k] - before[k] for k in before}
    expected = {k: 0 for k in before}; expected.update(readout_forward_calls=1,
        readout_forward_rows=len(h), complete_policy_DPs=1)
    if delta != expected:
        raise ArithmeticError('one candidate cached-head and one policy pair required')
    return dict(policy_gate=gate, value_gate=values, qualified=gate['passed'] and values['passed'],
        report=report, KEEP_report=old['report'], source_work=delta,
        utility_difference=float(report['utility']) - float(old['report']['utility']))


def persist(path, prefix, observed, helpers):
    arrays = {k: prefix[k] for k in ('scores', 'belief', 'logits') if k in prefix}
    arrays.update(prefix.get('detail', {}))
    metadata = dict(observed=observed, completed_detail='detail' in prefix,
        report=prefix.get('report'), arrays={k: dict(shape=list(v.shape), dtype=str(v.dtype),
            sha256=helpers.sha(v.tobytes())) for k, v in arrays.items()})
    raw = (json.dumps(metadata, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    arrays['METADATA_JSON'] = np.frombuffer(raw, dtype='u1')
    with Path(path).open('xb') as f:
        np.savez_compressed(f, **arrays); f.flush(); os.fsync(f.fileno())
