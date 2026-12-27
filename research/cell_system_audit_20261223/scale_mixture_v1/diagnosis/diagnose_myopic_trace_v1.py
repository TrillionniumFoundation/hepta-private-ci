"""Read only the frozen trace; no observer, generator, action or training rerun."""
from pathlib import Path
import hashlib
import json
import numpy as np

ROOT = Path('/workspace/scratch/fcf2ff80ef6d')
DEVELOPMENT = ROOT / 'scale-mixture-cloud/collected/retained/science/science_results/development'
OUTPUT = ROOT / 'scale-mixture-validation/MYOPIC_TRACE_DIAGNOSIS.json'
Q, C, N, T = 1 << 24, 167772, 12, 512


def identity(path):
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def runs(mask):
    edges = np.diff(np.r_[False, mask, False].astype(np.int8))
    return list(zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)))


def duration_summary(mask, streams):
    lengths, censored, histogram = [], 0, [0] * 6
    for stream in streams:
        for start, end in runs(mask[stream]):
            length = int(end - start)
            lengths.append(length)
            censored += end == T
            histogram[int(np.searchsorted([1, 4, 16, 64, 256], length, side='left'))] += 1
    return dict(bouts=len(lengths), wrong_steps=sum(lengths), mean=float(np.mean(lengths)) if lengths else 0.,
                median=float(np.median(lengths)) if lengths else 0., max=max(lengths, default=0),
                right_censored=int(censored), histogram_1_2to4_5to16_17to64_65to256_257to512=histogram)


trace_identity = identity(DEVELOPMENT / 'TRACE.npz')
result = json.loads((DEVELOPMENT / 'RESULT.json').read_text())
check = json.loads((ROOT / 'scale-independent-check-v1/CHECK.json').read_text())
assert result['status'] == check['status'] == 'PASS' and trace_identity == result['trace']
with np.load(DEVELOPMENT / 'TRACE.npz', allow_pickle=False) as archive:
    data = {key: archive[key] for key in archive.files}
for array in data.values():
    array.flags.writeable = False
ideal = np.zeros((N, T, 2), dtype=np.int64)
valid = np.zeros((N, T, 2), dtype=bool)
for stream in range(N):
    values, flags = [0, 0], [False, False]
    for step in range(T):
        event, payload = int(data['event'][stream, step]), int(data['payload_code'][stream, step])
        if event == 1:
            if not flags[0]:
                values[0] = payload
            values[1], flags = payload, [True, True]
        elif event == 2:
            values, flags = [0, 0], [False, False]
        ideal[stream, step], valid[stream, step] = values, flags
squared = (data['values'] - ideal[:, :, None, :]) ** 2
flag_wrong = data['flags'] != valid[:, :, None, :]
value_wrong = data['values'] != ideal[:, :, None, :]
wrong = value_wrong | flag_wrong
numeric_loss = squared / (2048 ** 2 * 10)
validity_loss = flag_wrong / 10
slot_loss = numeric_loss + validity_loss
cost = C / Q * data['calls'] / 5


def components(arm, streams):
    streams = np.asarray(streams)
    return [*numeric_loss[streams, :, arm].mean(axis=(0, 1)).tolist(),
            *validity_loss[streams, :, arm].mean(axis=(0, 1)).tolist(), float(cost[streams, :, arm].mean())]


def policy_metrics(arm, streams):
    streams = np.asarray(streams)
    action, event = data['actions'][streams, :, arm], data['event'][streams]
    return dict(components=components(arm, streams),
                projected_calls_total=int(data['calls'][streams, :, arm].sum()),
                projected_calls_per_step=float(data['calls'][streams, :, arm].mean()),
                event_confusion_truth_rows_action_columns=np.bincount((3 * event + action).ravel(), minlength=9).reshape(3, 3).tolist(),
                first_value_wrong_steps=int(value_wrong[streams, :, arm, 0].sum()),
                latest_value_wrong_steps=int(value_wrong[streams, :, arm, 1].sum()),
                validity_wrong_steps_per_slot=int(flag_wrong[streams, :, arm, 0].sum()),
                first_error_duration=duration_summary(wrong[:, :, arm, 0], streams),
                latest_error_duration=duration_summary(wrong[:, :, arm, 1], streams))


all_streams = list(range(N))
overall, by_stream, by_family, by_seed, long_bouts = [], [], [], [], []
for model in range(4):
    margin, risk = 3 * model + 1, 3 * model + 2
    label = str(data['arms'][margin]).rsplit('/', 1)[0]
    delta = slot_loss[:, :, risk] - slot_loss[:, :, margin]
    exact_delta = delta.sum(-1) + cost[:, :, risk] - cost[:, :, margin]
    onset = np.zeros((3, 3), dtype=int)
    recovery = np.zeros((3, 3), dtype=int)
    for stream in all_streams:
        for start, end in runs(wrong[stream, :, risk, 0]):
            e, a = int(data['event'][stream, start]), int(data['actions'][stream, start, risk])
            onset[e, a] += 1
            if end < T:
                recovery[int(data['event'][stream, end]), int(data['actions'][stream, end, risk])] += 1
            long_bouts.append(dict(model=label, stream=stream, seed=int(data['stream_seeds'][stream]),
                                  family=str(data['stream_families'][stream]), start=int(start), end_exclusive=int(end),
                                  length=int(end - start), onset_truth=e, onset_action=a,
                                  first_loss_sum=float(slot_loss[stream, start:end, risk, 0].sum()),
                                  excess_first_loss_sum=float(delta[stream, start:end, 0].sum()),
                                  initial_actual_values=data['values'][stream, start, risk].tolist(),
                                  initial_ideal_values=ideal[stream, start].tolist(),
                                  initial_actual_flags=data['flags'][stream, start, risk].tolist(),
                                  initial_ideal_flags=valid[stream, start].tolist(),
                                  right_censored=bool(end == T)))
    first_locked = (data['flags'][:, :, risk, 0] & valid[:, :, 0] & value_wrong[:, :, risk, 0])
    matching_write_locked = first_locked & (data['event'] == 1) & (data['actions'][:, :, risk] == 1)
    positive_extra = np.maximum(delta, 0).sum(axis=(0, 1))
    negative_extra = np.minimum(delta, 0).sum(axis=(0, 1))
    row = dict(model=label, margin=policy_metrics(margin, all_streams), risk=policy_metrics(risk, all_streams),
               delta_components=(np.asarray(components(risk, all_streams)) - components(margin, all_streams)).tolist(),
               objective_delta=float(exact_delta.mean()), memory_delta=float(delta.sum(-1).mean()),
               positive_slot_excess_sum=positive_extra.tolist(), negative_slot_excess_sum=negative_extra.tolist(),
               action_disagreements=int((data['actions'][:, :, margin] != data['actions'][:, :, risk]).sum()),
               first_wrong_both_valid_steps=int(first_locked.sum()),
               matching_write_still_first_wrong_steps=int(matching_write_locked.sum()),
               first_error_onset_truth_rows_action_columns=onset.tolist(),
               first_error_recovery_truth_rows_action_columns=recovery.tolist())
    overall.append(row)
    for stream in all_streams:
        score_rows = result['per_stream_policy'][12 * stream:12 * stream + 12]
        for arm in (margin, risk):
            observed = sum(components(arm, [stream]))
            assert abs(observed - score_rows[arm]['objective']) < 2e-15
        by_stream.append(dict(model=label, stream=stream, seed=int(data['stream_seeds'][stream]),
                              family=str(data['stream_families'][stream]),
                              margin_components=components(margin, [stream]), risk_components=components(risk, [stream]),
                              objective_delta=float(exact_delta[stream].mean()),
                              first_wrong_steps_margin_risk=[int(wrong[stream, :, a, 0].sum()) for a in (margin, risk)],
                              latest_wrong_steps_margin_risk=[int(wrong[stream, :, a, 1].sum()) for a in (margin, risk)],
                              first_max_duration_margin_risk=[duration_summary(wrong[:, :, a, 0], [stream])['max'] for a in (margin, risk)],
                              action_disagreements=int((data['actions'][stream, :, margin] != data['actions'][stream, :, risk]).sum())))
    for family in dict.fromkeys(data['stream_families'].tolist()):
        indices = np.flatnonzero(data['stream_families'] == family).tolist()
        by_family.append(dict(model=label, family=family, streams=indices,
                              delta_components=(np.asarray(components(risk, indices)) - components(margin, indices)).tolist(),
                              objective_delta=float(exact_delta[indices].mean())))
    for seed in dict.fromkeys(data['stream_seeds'].tolist()):
        indices = np.flatnonzero(data['stream_seeds'] == seed).tolist()
        by_seed.append(dict(model=label, seed=seed,
                            delta_components=(np.asarray(components(risk, indices)) - components(margin, indices)).tolist(),
                            objective_delta=float(exact_delta[indices].mean())))
report = dict(status='COMPLETED_TRACE_ONLY_DIAGNOSTIC', schema='hepta.scale-mixture.myopic-diagnosis.v1',
              source_trace=trace_identity, source_result=identity(DEVELOPMENT/'RESULT.json'),
              independent_check=identity(ROOT/'scale-independent-check-v1/CHECK.json'), analyzer=identity(Path(__file__)),
              observer_executions=0, changed_actions=0, training_runs=0, new_D_runs=0, scientific_E_runs=0, native_calls=0,
              component_order=['first_numeric_loss', 'latest_numeric_loss', 'first_validity_loss', 'latest_validity_loss', 'projected_call_penalty'],
              loss_units='Per observed step: numeric squared code error / (2048^2*10); each wrong validity bit /10; call penalty (167772/2^24)*calls/5.',
              confusion_order=['HOLD', 'WRITE', 'RESET'],
              call_scope='Recorded action-dependent projected MEM calls only. No actual native MEM execution occurred; per-policy CPU was not measured separately.',
              dependence='Within each seed, family variants share event/payload/sensor/nuisance draws. Twelve streams are paired stress cases, not twelve independent IID replications.',
              causal_limit='Observed trajectory and deterministic memory persistence only. Trace lacks posterior moments/action risk tables; no calibrated-belief/myopia separation or changed-policy closed-loop counterfactual is identified.',
              overall=overall, by_seed=by_seed, by_family=by_family, by_stream=by_stream,
              largest_first_loss_bouts=sorted(long_bouts, key=lambda x:x['excess_first_loss_sum'], reverse=True)[:12],
              longest_first_error_bouts=sorted(long_bouts, key=lambda x:x['length'], reverse=True)[:8])
assert identity(DEVELOPMENT/'TRACE.npz') == trace_identity
with OUTPUT.open('x') as stream:
    json.dump(report, stream, indent=2, allow_nan=False)
    stream.write('\n')
print(json.dumps({'output':str(OUTPUT), **identity(OUTPUT), 'overall':[{k:r[k] for k in ['model','objective_delta','memory_delta','delta_components','matching_write_still_first_wrong_steps']} for r in overall]}))
