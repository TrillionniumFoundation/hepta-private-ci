"""Root transport/pin join and scalar recount; no candidate imports or replay."""
import hashlib
import io
import json
from fractions import Fraction as F
from pathlib import Path
import zipfile

ROOT = Path('/tmp/ndu_joint_actual_local_r370_282018_v1')


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    receipt = json.loads((ROOT / 'JOINT_RECEIPT.json').read_bytes())
    manifest = json.loads((ROOT / 'JOINT_MANIFEST.json').read_bytes())
    owner = json.loads((ROOT / 'LOCAL_OWNER_RECEIPT.json').read_bytes())
    checks = []

    def check(label, condition):
        checks.append({'id': label, 'pass': bool(condition)})

    check('wrapper_complete', receipt['state'] == 'COMPLETE_FIXED_JOINT_AND_LINK')
    check('local_provenance', owner['execution_environment'] == 'local_provisional_fallback'
          and owner['normal_provider_qualification_complete'] is False
          and owner['normal_hepta_runtime_or_colab_request_dispatched'] is False)
    check('owner_success', owner['returncode'] == 0 and owner['timeout'] is False
          and owner['wrapper_unchanged'] is True)
    for name, expected in receipt['artifact_pins'].items():
        check('artifact:' + name, pin((ROOT / name).read_bytes()) == expected)
    assembled = b''.join((ROOT / name).read_bytes() for name in sorted(manifest['parts']))
    check('whole_original_archive', pin(assembled) == manifest['complete_archive'])
    with zipfile.ZipFile(io.BytesIO(assembled)) as zipped:
        check('archive_crc', zipped.testzip() is None)
        check('unique_member_set', len(zipped.namelist()) == len(manifest['members'])
              and set(zipped.namelist()) == set(manifest['members']))
        for name, expected in manifest['members'].items():
            original = (ROOT / name).read_bytes()
            check('original_member:' + name, zipped.read(name) == original and pin(original) == expected)
    check('before_after_source', receipt['source_identity_before'] == receipt['source_identity_after'])
    for side, members in receipt['source_identity_before'].items():
        spec = receipt['source_archives'][side]
        raw = (Path('/tmp') / spec['name']).read_bytes()
        check('input_archive:' + side, pin(raw) == {k: spec[k] for k in ('bytes', 'sha256')})
        with zipfile.ZipFile(io.BytesIO(raw)) as zipped:
            for name, expected in members.items():
                check('source:' + side + ':' + name,
                      pin(zipped.read(name)) == expected
                      and (ROOT / ('source_' + side) / name).read_bytes() == zipped.read(name))
    recounted = {}
    for relative, count in [('v1_actual/CHECKS.jsonl', 17090),
                            ('v1_saved/AUDIT_CHECKS.jsonl', 20827),
                            ('v11_actual/CHECKS.jsonl', 419)]:
        raw = (ROOT / relative).read_bytes()
        rows = [json.loads(row) for row in raw.splitlines()]
        labels = [row['id'] for row in rows]
        equalities = sum(row['actual'] == row['expected'] for row in rows)
        pass_flags = sum(row['pass'] is True for row in rows)
        check('scalar_recount:' + relative, len(rows) == count == equalities == pass_flags)
        check('unique_check_ids:' + relative, len(labels) == len(set(labels)))
        recounted[relative] = {'rows': len(rows), 'equalities_recomputed': equalities,
                              'pass_flags': pass_flags, **pin(raw)}
    step = json.loads((ROOT / 'v11_actual/C04_STEP.json').read_bytes())
    h = F(step['parameter_step'])
    s = step['S23']
    recomputed = ((F(s['gradient_estimate']) - F(s['gradient_error_radius'])) * h
                  - F(s['full_segment_second_bound']) * h * h / 2)
    check('exact_S23_gain', recomputed == F(s['strict_gain_lower']) > 0)
    t0, t1 = F(1, 4), F(33, 128)
    w0, w1 = (F(1, 2) + t / (t*t + 2) for t in (t0, t1))
    check('exact_mean_gain', (w1 - w0) / 2 == F(step['mean_gain']) == F(1982, 1117281))
    check('exact_variance_drop', (w1 * (1-w1) - w0 * (1-w0)) / 4
          == F(step['variance_change']) < 0)
    check('finite_scope', step['native_head_or_body_update_executed'] is False
          and step['training_steps'] == 0 and step['optimizer_steps'] == 0)
    report = {'schema': 'hepta.shared_latent_joint.root_saved_join.v1',
              'status': 'PASS' if all(c['pass'] for c in checks) else 'FAILED',
              'join_checks': len(checks), 'failed_join_checks': sum(not c['pass'] for c in checks),
              'checks': checks, 'original_check_ledgers': recounted,
              'equality_recounts_are_not_new_independent_scientific_experiments': True,
              'complete_original_output_archive': manifest['complete_archive'],
              'normal_provider_qualification_complete': False,
              'v1_independent_saved_arithmetic_checks': 20827,
              'v11_independent_saved_auditor_pending': True,
              'C04_S23_strict_gain': str(recomputed), 'C04_monotonicity_strict_gain': step['mean_gain'],
              'candidate_imports': 0, 'candidate_replays': 0, 'provider_calls': 0}
    destination = ROOT / 'ROOT_SAVED_JOIN.json'
    with destination.open('x') as handle:
        json.dump(report, handle, sort_keys=True, indent=2)
        handle.write('\n')
    print(json.dumps({k: v for k, v in report.items() if k not in ('checks', 'original_check_ledgers')}))
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
