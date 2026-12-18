"""Fixed recovered-trained / derived / compiled-Q by old / compiled-B study."""
import copy
from fractions import Fraction as F
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import struct
import subprocess
import sys
import time
import traceback


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def words(model):
    n = model['network']
    result = [x for row in n['w1'] for x in row] + n['b1']
    result += [x for row in n['w2'] for x in row] + n['b2']
    assert len(result) == 4324
    return result


def changed(a, b):
    return [i for i, (x, y) in enumerate(zip(words(a), words(b)))
            if struct.pack('<d', x) != struct.pack('<d', y)]


def with_belief(model, belief):
    result = copy.deepcopy(model)
    result['network']['w2'][3] = copy.deepcopy(belief['network']['w2'][3])
    result['network']['b2'][3] = belief['network']['b2'][3]
    return result


def law_signature(result):
    names = ('native_state_index', 'state', 'state_key_hex', 'state_sha256',
             'legal', 'branches', 'verifier_endpoint_f64_le_hex')
    rows = [[{k: r[k] for k in names} for r in w['rows']] for w in result['worlds']]
    return sha(encoded(rows))


def main():
    root = Path(sys.argv[1])
    raw_plan = (root / 'PLAN.json').read_bytes()
    assert sha(raw_plan) == sys.argv[2]
    plan = json.loads(raw_plan)
    for name, digest in plan['sources'].items():
        assert sha((root / name).read_bytes()) == digest
    os.umask(0o077)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    output = root / 'output'
    output.mkdir(mode=0o700)
    start = time.monotonic()
    cpu_start = resource.getrusage(resource.RUSAGE_CHILDREN)
    inputs = {}
    report = {'schema': 'hepta.fit53-recovered-trained-native-anchor.v1',
              'status': 'running', 'plan_sha256': sha(raw_plan),
              'new_fits': 0, 'artifact_mutations': 0, 'candidate_selection': False,
              'historically_disclosed_domain': True, 'environment': 'fixed-learned-model-law',
              'variants': []}
    try:
        for name, pin in plan['inputs'].items():
            p = Path(pin['path'])
            a = p.stat()
            raw = p.read_bytes()
            b = p.stat()
            assert (a.st_ino, a.st_mtime_ns, a.st_size) == (b.st_ino, b.st_mtime_ns, b.st_size)
            assert len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], name
            inputs[name] = raw
        trained, derived, belief, combined = [json.loads(inputs[n]) for n in
                                               ('trained', 'derived', 'belief', 'combined')]
        q_indices = list(range(4128, 4272)) + [4320, 4321, 4322]
        assert changed(trained, derived) == q_indices
        b_indices = changed(derived, belief)
        assert len(b_indices) == 12 and all(4272 <= i < 4320 or i == 4323 for i in b_indices)
        assert len(changed(derived, combined)) == 58
        trained_b = with_belief(trained, belief)
        compiled_q = with_belief(combined, trained)
        models = [('trained_q_trained_b', inputs['trained']),
                  ('trained_q_compiled_b', encoded(trained_b)),
                  ('derived_q_trained_b', inputs['derived']),
                  ('derived_q_compiled_b', inputs['belief']),
                  ('compiled_q_trained_b', encoded(compiled_q)),
                  ('compiled_q_compiled_b', inputs['combined'])]
        assert [n for n, _ in models] == plan['variant_order']
        report['word_differences_from_trained'] = {
            n: changed(trained, json.loads(raw)) for n, raw in models}
        report['word_differences_from_derived'] = {
            n: changed(derived, json.loads(raw)) for n, raw in models}
        targets = json.loads(inputs['targets'])
        worlds = [{'public_json': inputs['public_' + wid].decode(),
                   'expected_public_sha256': sha(inputs['public_' + wid])}
                  for wid in ('0000', '0032')]
        expected_law = None
        for label, candidate in models:
            m = json.loads(candidate)
            nonnetwork = copy.deepcopy(m)
            nonnetwork['network'] = trained['network']
            assert nonnetwork == trained
            request = encoded({'original_json': inputs['trained'].decode(),
                               'expected_original_sha256': sha(inputs['trained']),
                               'candidate_json': candidate.decode(),
                               'expected_candidate_sha256': sha(candidate), 'worlds': worlds})
            before = time.monotonic()
            run = subprocess.run([plan['inputs']['reader']['path']], input=request,
                                 capture_output=True, timeout=45)
            elapsed = time.monotonic() - before
            (output / (label + '.response.json.gz')).write_bytes(gzip.compress(run.stdout, mtime=0))
            (output / (label + '.stderr')).write_bytes(run.stderr)
            assert run.returncode == 0 and len(run.stdout) <= 8 * 1024 * 1024, label
            result = json.loads(run.stdout)
            assert result['source_identity'] == plan['reader_source_identity']
            assert result['original_sha256'] == sha(inputs['trained'])
            assert result['candidate_sha256'] == sha(candidate)
            assert len(result['worlds']) == len(targets) == 2
            laws = law_signature(result)
            if expected_law is None:
                expected_law = laws
            assert laws == expected_law
            mismatches = 0
            actions = []
            single = []
            for wi, (world, target) in enumerate(zip(result['worlds'], targets)):
                assert world['public_sha256'] == target['public_sha256']
                assert len(world['rows']) == len(target['rows']) == (442 if wi == 0 else 350)
                selected = []
                for row, (index, state_sha, target_action) in zip(world['rows'], target['rows']):
                    assert row['native_state_index'] == index and row['state_sha256'] == state_sha
                    scores = struct.unpack('<6d', bytes.fromhex(row['candidate_scores_f64_le_hex']))
                    action = max((a for a in range(6) if row['legal'][a]), key=lambda a: (scores[a], -a))
                    assert row['candidate_action'] == action
                    mismatches += action != target_action
                    selected.append(action)
                actions.append(selected)
                quality = world['quality']
                assert quality['states_enumerated'] == len(world['rows'])
                assert quality['complete_requested_cohort_evaluated'] and len(quality['worlds']) == 1
                single.append(quality)
            mean_lo = sum(F.from_float(x['worlds'][0]['root_gross_gain']['lo']) for x in single) / 2
            mean_hi = sum(F.from_float(x['worlds'][0]['root_gross_gain']['hi']) for x in single) / 2
            record = {'name': label, 'candidate_sha256': sha(candidate), 'candidate_bytes': len(candidate),
                      'changed_words_from_trained': len(report['word_differences_from_trained'][label]),
                      'changed_words_from_derived': len(report['word_differences_from_derived'][label]),
                      'request_sha256': sha(request), 'response_sha256': sha(run.stdout),
                      'response_bytes': len(run.stdout), 'law_signature_sha256': laws,
                      'actions_sha256': sha(encoded(actions)), 'mismatches_to_combined_target': mismatches,
                      'cohort_quality': result['cohort_quality'], 'per_world_quality': single,
                      'diagnostic_mean_root_gain': {'lo': str(mean_lo), 'hi': str(mean_hi),
                                                    'display': [float(mean_lo), float(mean_hi)]},
                      'full_returned_row_count': sum(map(len, actions)), 'elapsed_seconds': elapsed,
                      'native_wall_seconds': result['wall_seconds']}
            report['variants'].append(record)
            with (output / 'PREFIX.jsonl').open('ab') as f:
                f.write(encoded(record) + b'\n')
                f.flush()
                os.fsync(f.fileno())
            print(json.dumps({'name': label, 'accepted': record['cohort_quality']['accepted'],
                              'diagnostic_mean_gain': record['diagnostic_mean_root_gain']['display'],
                              'changed_from_trained': record['changed_words_from_trained']}), flush=True)
        assert report['variants'][0]['diagnostic_mean_root_gain']['lo'] == '0'
        assert report['variants'][0]['diagnostic_mean_root_gain']['hi'] == '0'
        assert report['variants'][-1]['mismatches_to_combined_target'] == 0
        for name, pin in plan['inputs'].items():
            assert Path(pin['path']).read_bytes() == inputs[name], name
        report.update({'inputs_unchanged': True, 'status': 'completed', 'native_reader_calls': 6,
                       'returned_state_rows': 4752, 'law_identical_across_variants': True})
    except BaseException as error:
        report.update({'status': 'failed', 'error': repr(error), 'traceback': traceback.format_exc()})
    finally:
        report['wall_seconds'] = time.monotonic() - start
        end = resource.getrusage(resource.RUSAGE_CHILDREN)
        report['child_cpu_seconds'] = end.ru_utime + end.ru_stime - cpu_start.ru_utime - cpu_start.ru_stime
        raw = encoded(report)
        (output / 'RESULT.json').write_bytes(raw)
        print(json.dumps({'status': report['status'], 'variants': len(report['variants']),
                          'result_sha256': sha(raw), 'wall_seconds': report['wall_seconds'],
                          'error': report.get('error')}), flush=True)
    if report['status'] != 'completed':
        raise SystemExit(2)


if __name__ == '__main__':
    main()
