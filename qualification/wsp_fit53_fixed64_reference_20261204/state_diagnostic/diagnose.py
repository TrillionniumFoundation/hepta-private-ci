"""Descriptive fixed-trace failure groups; no model, sampler, or optimizer."""
from collections import defaultdict
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import time
import traceback

ROOT = Path('/home/qian-qi/work/wsp-fit53-new-schedules-20261204-v1')
OUTPUT = Path('/home/qian-qi/work/wsp-fit53-fixed64-state-diagnostic-20261204-v1')
RESULT_SHA = 'c97409c73fa2c4dd7b9448d4e234185279da240828f8e7a9ba3f18b4ade27f56'
SCHEDULE_SHA = '599cfb05beb8bd2d667d048ed68304d9cabe7e7b29a3097bede1d51ddd201b26'
ACTION = ('STOP', 'WAIT', 'READ', 'REPAIR', 'PUT', 'CALL')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(pin):
    raw = Path(pin['path']).read_bytes()
    assert len(raw) == pin['bytes'] and sha(raw) == pin['sha256']
    return json.loads(raw)


def initial():
    return {'count': 0, 'negative': 0, 'nonnegative': 0, 'unresolved': 0,
            'sum_lo': F(0), 'sum_hi': F(0)}


def add(bucket, delta):
    lo, hi = F(delta['lo']), F(delta['hi'])
    assert lo <= hi
    bucket['count'] += 1
    bucket['negative'] += hi < 0
    bucket['nonnegative'] += lo >= 0
    bucket['unresolved'] += lo < 0 <= hi
    bucket['sum_lo'] += lo
    bucket['sum_hi'] += hi


def finish(bucket):
    n = bucket['count']
    return {k: v for k, v in bucket.items() if k not in ('sum_lo', 'sum_hi')} | {
        'mean_lo_exact': str(bucket['sum_lo']/n), 'mean_hi_exact': str(bucket['sum_hi']/n),
        'mean_lo_display': float(bucket['sum_lo']/n), 'mean_hi_display': float(bucket['sum_hi']/n)}


def main():
    started = time.monotonic()
    os.umask(0o077)
    OUTPUT.mkdir(mode=0o700)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS, (1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_CPU, (60, 62))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    def fail(signum, frame):
        raise TimeoutError('diagnostic fixed budget')

    signal.signal(signal.SIGALRM, fail)
    signal.signal(signal.SIGXCPU, fail)
    signal.setitimer(signal.ITIMER_REAL, 90)
    report = {'schema': 'hepta-fit53-fixed64-posthoc-state-diagnostic-v1', 'status': 'RUNNING',
              'started_utc': datetime.now(timezone.utc).isoformat(), 'new_model_calls': 0,
              'new_entropy': 0, 'new_fits': 0, 'posthoc_descriptive_only': True,
              'state_weighting': 'uniform enumerated State counts, not policy visitation probabilities'}
    try:
        raw = (ROOT/'draw_once/evaluation/RESULTS.json').read_bytes()
        assert sha(raw) == RESULT_SHA
        result = json.loads(raw)
        schedule_raw = (ROOT/'draw_once/SCHEDULES.json').read_bytes()
        assert sha(schedule_raw) == SCHEDULE_SHA
        schedules = json.loads(schedule_raw)
        public = {(w['domain'], w['ordinal']): w for w in schedules['worlds']}
        worlds = {(w['domain'], w['ordinal']): w for w in result['worlds']}
        assert len(worlds) == len(public) == 64 and set(worlds) == set(public)
        bindings = json.loads((ROOT/'INPUT_BINDING.json').read_bytes())
        labels = bindings['model_order']
        assert len(labels) == 8 and bindings['model_sha256'] == result['model_sha256']
        pin = bindings['artifacts']['original_protocol']
        protocol = load(dict(pin, path=str(ROOT/'artifacts/original_protocol')))
        groups = defaultdict(initial)
        root_groups = defaultdict(initial)
        root_records = []
        states_checked = 0
        for pair in range(32):
            domain = 'iid' if pair < 16 else 'ood'
            ordinals = [2*(pair % 16), 2*(pair % 16)+1]
            responses = {}
            for j, label in enumerate(labels):
                call = result['native_calls'][8*pair+j]
                assert call['batch'] == pair and call['model'] == label
                response = load(call['response'])
                assert response['candidate_sha256'] == result['model_sha256'][label]
                responses[label] = response
            for position, ordinal in enumerate(ordinals):
                world = worlds[(domain, ordinal)]
                detail = load(world['independent_detail'])
                pub = public[(domain, ordinal)]['public']
                menu = protocol['train_domain' if domain == 'iid' else 'ood_domain']
                styles = []
                for field, source in (('duration', 'durations'), ('read_price', 'prices'),
                                      ('reliability', 'reliabilities'), ('read_delay', 'delays')):
                    count = sum(x == max(menu[source]) for x in pub[field])
                    styles.append((field+'_max_count', 'at_least_3' if count >= 3 else 'less_than_3'))
                total_drive = sum(pub['drive'])
                styles.append(('drive_total_sign', 'negative' if total_drive < 0 else 'positive' if total_drive > 0 else 'zero'))
                styles.append(('prior_distance', str(pub['prior_distance'])))
                for label in labels:
                    audit = responses[label]['worlds'][position]
                    assert audit['public_sha256'] == world['public_json_sha256']
                    rows = audit['rows']
                    delta = detail['all_state_values_and_deltas'][label]['delta_vs_trained']
                    assert len(rows) == len(delta) == world['states']
                    assert detail['model_state_summaries'][label] == world['model_state_summaries'][label]
                    for index, (row, difference) in enumerate(zip(rows, delta, strict=True)):
                        assert row['native_state_index'] == index
                        old, new = ACTION[row['baseline_action']], ACTION[row['candidate_action']]
                        state = row['state']
                        values = [('all', 'all'), ('tick', str(state['tick'])),
                                  ('action_pair', old+'->'+new), ('tick_action_pair', str(state['tick'])+':'+old+'->'+new),
                                  ('pending', 'pending' if state['pending'] is not None else 'none'),
                                  ('broken', 'broken' if state['broken'] else 'intact'),
                                  ('budget', str(state['budget'])), ('history_count', str(len(state['history'])))]
                        for field, value in values:
                            add(groups[(domain, label, field, value)], difference)
                        if index == 0:
                            for field, value in [('all', 'all'), ('action_pair', old+'->'+new), *styles]:
                                add(root_groups[(domain, label, field, value)], difference)
                            root_records.append({'domain': domain, 'ordinal': ordinal, 'model': label,
                                                 'baseline_action': old, 'candidate_action': new,
                                                 'root_gain': difference, 'schedule13_sha256': world['schedule13_sha256']})
                        states_checked += 1
                    total = groups[(domain, label, 'all', 'all')]
                    assert total['negative'] >= 0
        assert states_checked == 234136 and len(root_records) == 512
        report['state_groups'] = [{'domain': k[0], 'model': k[1], 'field': k[2], 'value': k[3], **finish(v)}
                                  for k, v in sorted(groups.items())]
        report['root_groups'] = [{'domain': k[0], 'model': k[1], 'field': k[2], 'value': k[3], **finish(v)}
                                 for k, v in sorted(root_groups.items())]
        report['root_records'] = root_records
        for domain in ('iid', 'ood'):
            subset = [w for w in result['worlds'] if w['domain'] == domain]
            for label in labels:
                allgroup = groups[(domain, label, 'all', 'all')]
                assert allgroup['count'] == sum(w['states'] for w in subset)
                for name, oldname in (('negative', 'negative_states'), ('unresolved', 'unresolved_states')):
                    assert allgroup[name] == sum(w['model_state_summaries'][label]['independent'][oldname] for w in subset)
        assert sha((ROOT/'draw_once/evaluation/RESULTS.json').read_bytes()) == RESULT_SHA
        assert sha((ROOT/'draw_once/SCHEDULES.json').read_bytes()) == SCHEDULE_SHA
        report.update(status='PASS', state_rows=states_checked, model_worlds=512,
                      input_result_sha256=RESULT_SHA, input_schedules_sha256=SCHEDULE_SHA,
                      raw_inputs_unchanged=True, original_18_statistics_modified=False)
    except BaseException as error:
        report.update(status='FAIL', error=repr(error), traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        report.update(finished_utc=datetime.now(timezone.utc).isoformat(), wall_seconds=time.monotonic()-started,
                      cpu_seconds=time.process_time(), peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        b=(json.dumps(report, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
        with (OUTPUT/'DIAGNOSTIC.json').open('xb') as stream:
            stream.write(b); stream.flush(); os.fsync(stream.fileno())
        print(json.dumps({'status':report['status'],'wall_seconds':report['wall_seconds'],'bytes':len(b),
                          'sha256':sha(b),'state_groups':len(report.get('state_groups',[])),
                          'root_groups':len(report.get('root_groups',[])),'error':report.get('error')}))
    if report['status'] != 'PASS':raise SystemExit(1)


if __name__ == '__main__':main()
