"""Fresh generated tests consume the already sealed model exactly once."""
import json
import platform
import resource
import time
import numpy as np
from run import BASE, TorchStem, check_freeze, now, sha, write
from models import mechanism_states, predictions, queries, scores, source_stem_features
from replay import export_replay
from streams import data_identity, fresh_stream, horizon_view


def evaluate(plan):
    frozen = check_freeze()
    artifact = json.loads((BASE / 'TRAINED_MODEL.json').read_text())
    seal = json.loads((BASE / 'TRAINING_SEAL.json').read_text())
    model_sha = sha(BASE / 'TRAINED_MODEL.json')
    if seal['model_sha256'] != model_sha or seal['freeze_sha256'] != frozen:
        raise ValueError('training seal mismatch')
    if (BASE / 'EVALUATION_STARTED.json').exists():
        raise ValueError('evaluation already started; preserve prior execution')
    write(BASE / 'EVALUATION_STARTED.json', dict(started_utc=now(), model_sha256=model_sha,
        freeze_sha256=frozen, test_streams_previously_generated=0))
    clock = time.perf_counter()
    stem = TorchStem()
    reports, replays = [], []
    for profile in plan['tests']:
        full, target, kind, corrupted = fresh_stream(plan, profile)
        reference_predictions = None
        for gap in profile['gaps']:
            x, lengths, hidden_kind, changes = horizon_view(full, kind, corrupted, profile['prefix_length'], gap)
            identity = data_identity(x, lengths, target)
            tick = time.perf_counter()
            states = mechanism_states(x, lengths, artifact['gate'], plan['input_contract'])
            scan_seconds = time.perf_counter() - tick
            tick = time.perf_counter()
            direct = source_stem_features(stem, x, lengths, plan['execution']['evaluation_chunk_tokens'])
            direct_seconds = time.perf_counter() - tick
            pred = predictions(states, x, lengths, artifact, direct)
            if set(pred) != set(plan['methods']):
                raise ValueError('method set differs from frozen plan')
            if reference_predictions is None:
                reference_predictions = pred
            query = queries(x, lengths)
            labels = hidden_kind == 1
            report = dict(schema='hepta.memory-hold.fresh-evaluation.v1', profile=profile['name'], gap=gap,
                input=identity, model_sha256=model_sha, freeze_sha256=frozen,
                legitimate_writes=int(labels.sum()), corrupted_markers=int(changes.sum()),
                gate_false_positives=int((states['gates'] & ~labels).sum()),
                gate_false_negatives=int((~states['gates'] & labels).sum()),
                oracle_marker_false_positives=int((states['oracle_gates'] & ~labels).sum()),
                smallest_absolute_gate_logit=float(np.min(np.abs(states['logits']))),
                hold_payload_changes=states['held_payload_changes'],
                hard_query_uninitialized=int((~np.any(states['hard_valid'] & (query > 0), axis=1)).sum()),
                window_query_uninitialized=int((~np.any(states['window_valid'] & (query > 0), axis=1)).sum()),
                learned_probability_on_nonwrite=dict(min=float(states['probabilities'][~labels].min()),
                    mean=float(states['probabilities'][~labels].mean()), max=float(states['probabilities'][~labels].max())),
                batched_all_memory_mechanisms_seconds=scan_seconds, direct_source_consumer_seconds=direct_seconds,
                targets=target.tolist(), results=[dict(method=n, **scores(pred[n], target),
                    maximum_prediction_change_vs_first_horizon=float(np.max(np.abs(pred[n] - reference_predictions[n]))),
                    predictions=pred[n].tolist()) for n in plan['methods']])
            path = BASE / (profile['name'] + '.gap' + str(gap) + '.json')
            write(path, report)
            reports.append(dict(path=path.name, bytes=path.stat().st_size, sha256=sha(path),
                profile=profile['name'], gap=gap, actual_events=identity['actual_events']))
            if gap == max(profile['gaps']):
                replays.append(export_replay(profile, x, states, model_sha, identity))
    result = dict(schema='hepta.memory-hold.evaluation-complete.v1', finished_utc=now(),
        elapsed_seconds=time.perf_counter() - clock, model_sha256=model_sha, freeze_sha256=frozen,
        reports=reports, actual_test_stream_events=sum(r['actual_events'] for r in reports),
        independent_base_episodes=sum(p['episodes'] for p in plan['tests']),
        horizon_reuse_is_correlated=True, all_methods_retained=True,
        source_consumer_receipt=stem.receipt,
        numeric_state_bytes_per_episode=dict(exact_hard_packed=8, soft_float32_payload=8,
            temporal_q24_i64=16, direct_stem_float32=1024, window8_raw_float32=1024,
            write_mean_int64_sum_and_count=32),
        state_cost_limit='Numeric state only; identity, validity objects, input batch and process costs are separate.',
        process_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        python=platform.python_version(), numpy=np.__version__, torch=artifact['gate']['torch_version'],
        device='cpu', native_execution_claimed=False,
        replay_manifests=[r['profile'] + '.manifest.json' for r in replays])
    write(BASE / 'EVALUATION_COMPLETE.json', result)
    stem.temporary.cleanup()
    return result
