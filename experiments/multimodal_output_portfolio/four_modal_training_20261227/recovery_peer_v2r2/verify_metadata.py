"""Independent source/metadata-only review; never import the candidate."""
from pathlib import Path
from fractions import Fraction
import hashlib
import json
import os

BASE = Path('/workspace/scratch/29c21622cfa1')
NEW = BASE / 'ndu_four_modal_actuator_v2r2_recovery'
OLD = BASE / 'ndu_four_modal_actuator_v2r1_runner'
OUT = Path(__file__).resolve().parent
AUDIT = BASE / 'repo_audit_modal4_B_failure_readonly_v1'
checks = []


def pin(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def load(path):
    return json.loads(path.read_bytes())


def check(name, condition):
    checks.append({'name': name, 'passed': bool(condition)})
    if not condition:
        raise ValueError(name)


def create(name, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()
    path = OUT / name
    with path.open('xb') as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    if path.read_bytes() != raw:
        raise ValueError('Review artifact readback')
    return {'path': str(path), **pin(path)}


def main():
    mf = load(NEW / 'source/SOURCE_MANIFEST.json')['files']
    ef = load(NEW / 'execution/EXECUTOR_MANIFEST.json')['files']
    old_mf = load(OLD / 'source/SOURCE_MANIFEST.json')['files']
    old_ef = load(OLD / 'execution/EXECUTOR_MANIFEST.json')['files']
    handoff = load(NEW / 'HANDOFF.json')
    delivery = load(NEW / 'DELIVERY_MANIFEST.json')['files']
    identities = {}
    for part, files in [('source', mf), ('execution', ef)]:
        for name, expected in sorted(files.items()):
            path = NEW / part / name
            actual = pin(path)
            check('complete-current-file:' + part + '/' + name, actual == expected)
            identities[part + '/' + name] = actual
    for name, expected in sorted(delivery.items()):
        check('delivery:' + name, pin(NEW / name) == expected)
    for key in ('source_manifest', 'executor_manifest', 'delivery_manifest'):
        item = handoff[key]
        check('handoff:' + key, pin(Path(item['path'])) == {k: item[k] for k in ('bytes', 'sha256')})
    for item in handoff['review_files']:
        check('handoff-review:' + item['path'], pin(Path(item['path'])) == {k: item[k] for k in ('bytes', 'sha256')})

    changed_source = sorted(k for k in old_mf if mf.get(k) != old_mf[k])
    changed_exec = sorted(k for k in old_ef if ef.get(k) != old_ef[k])
    added = sorted(set(mf) - set(old_mf))
    check('source80/executor6', (len(mf), len(ef)) == (80, 6))
    check('exact-three-old-source-changes', changed_source == [
        'research/mm4_targets.py', 'runner/mm4_artifacts.py', 'runner/run_modal4.py'])
    check('exact-two-old-executor-changes', changed_exec == ['PLAN.json', 'execute_modal4.py'])
    check('exact-four-source-additions', added == [
        'bindings/RECOVERY_CONTRACT.json', 'bindings/RECOVERY_PRIOR_EXECUTOR_MANIFEST.original.json',
        'bindings/RECOVERY_PRIOR_SOURCE_MANIFEST.original.json', 'runner/mm4_recovery.py'])
    check('no-old-removals-or-extra-executor', set(old_mf) <= set(mf) and set(old_ef) == set(ef))
    inherited = []
    for part, old_files, new_files in [('source', old_mf, mf), ('execution', old_ef, ef)]:
        for name in sorted(set(old_files) & set(new_files)):
            if old_files[name] == new_files[name]:
                check('old-byte-equality:' + part + '/' + name,
                      (OLD / part / name).read_bytes() == (NEW / part / name).read_bytes())
                inherited.append(part + '/' + name)
    check('77-old-members-byte-identical', len(inherited) == 77)
    cores = sorted(k for k in old_mf if k.startswith('core/'))
    check('all11cores-byte-identical', len(cores) == 11 and all('source/' + k in inherited for k in cores))
    for kind, wanted in [('SOURCE', OLD / 'source/SOURCE_MANIFEST.json'),
                         ('EXECUTOR', OLD / 'execution/EXECUTOR_MANIFEST.json')]:
        check('embedded-parent-MF:' + kind,
              (NEW / ('source/bindings/RECOVERY_PRIOR_' + kind + '_MANIFEST.original.json')).read_bytes()
              == wanted.read_bytes())

    contract = load(NEW / 'source/bindings/RECOVERY_CONTRACT.json')
    plan = load(NEW / 'execution/PLAN.json')
    binding = load(NEW / 'templates/ROOT_RECOVERY_INPUT_BINDING.proposed.json')
    request = load(NEW / 'templates/PENDING_NORMAL_REQUEST_B_RECOVERY.json')
    publication = load(NEW / 'templates/ROOT_PUBLICATION_B_RECOVERY.template.json')
    source_sha = pin(NEW / 'source/SOURCE_MANIFEST.json')['sha256']
    executor_sha = pin(NEW / 'execution/EXECUTOR_MANIFEST.json')['sha256']
    check('plan-complete-contract', plan['explicit_source_revision_and_prior_failed_attempt'] == contract)
    keys = ('failed_B_job_id', 'failed_B_root', 'failed_B_normal', 'failed_B_products',
            'science_archive', 'control_archive')
    check('binding-complete-original-failure', binding['prior_failed_B'] == {k: contract[k] for k in keys})
    check('binding-original-input', binding['prior_input_binding'] == contract['prior_input_binding'])
    check('source-and-executor-bindings', all(v['source_manifest_sha256'] == source_sha
        and v['executor_manifest_sha256'] == executor_sha for v in (binding, publication)))
    check('plan-source-and-B-only', plan['source_manifest_sha256'] == source_sha
        and set(plan['stages']) == {'B'} and plan['scientific_stages'] == 1)
    argv = request['args']
    cli = {argv[i]: argv[i + 1] for i in range(3, len(argv), 2)}
    root = plan['root']
    check('request-exact-unique-root-output-key',
        request['cwd'] == root and argv[:3] == ['-I', '-B', root + '/execution/execute_modal4.py']
        and cli['--stage'] == 'B' and cli['--source-root'] == root + '/source'
        and cli['--output'] == plan['stages']['B']['output'] == root + '/first_training_recovery_q1'
        and request['idempotency_key'] == 'ndu-modal4-stage-b-recovery-first-29c21622-20261226-v2r2')
    check('request-actual-pins-pending-not-authorized',
        cli['--source-manifest'] == source_sha and cli['--executor-manifest'] == executor_sha
        and cli['--published-commit'] == publication['commit'] == 'PENDING_ROOT_PUBLICATION'
        and cli['--publication-sha256'] == 'PENDING_ACTUAL_PUBLICATION_SHA256'
        and cli['--input-binding-sha256'] == 'PENDING_ACTUAL_INPUT_BINDING_SHA256'
        and publication['source_full_readback_passed'] is False
        and publication['explicit_recovery_after_source_review'] is False)
    check('resource-contract', request['host'] == 'rog' and request['executable'] == '/usr/bin/python3.14'
        and request['timeout_seconds'] == 1470 and request['memory_max_bytes'] == 2 << 30
        and request['cpu_quota_percent'] == 100 and request['nice'] == 15
        and plan['stages']['B']['child_wait_seconds'] == 1320
        and plan['stages']['B']['cpu_seconds_soft'] == 1250
        and plan['stages']['B']['cpu_seconds_hard'] == 1300
        and plan['stages']['B']['work_seconds_before_subtracting_actual_A_and_failed_B'] == 1200)
    normal_map = {'request': 'NORMAL_REQUEST.actual.json', 'start': 'START.original.tool.json',
                  'status': 'STATUS.latest.tool.json', 'logs': 'LOGS.latest.tool.json'}
    for key, name in normal_map.items():
        check('actual-failed-normal-pin:' + key, pin(AUDIT / 'private' / name)
              == {k: contract['failed_B_normal'][key][k] for k in ('bytes', 'sha256')})
    roots = BASE / 'root_modal4_B_actual_v2r1'
    originals = {'process': 'REMOTE_PROCESS.json', 'phase_control': 'REMOTE_ACTUAL_PHASE_CONTROL.json',
        'study_failed_prefix': 'REMOTE_STUDY_FAILED_PREFIX.json',
        'science_receipt': 'REMOTE_science.RECEIPT.json', 'outer_receipt': 'REMOTE_OUTER_RECEIPT.json'}
    for key, name in originals.items():
        check('actual-failed-product-pin:' + key, pin(roots / name)
              == {k: contract['failed_B_products'][key][k] for k in ('bytes', 'sha256')})
    proc = load(roots / 'REMOTE_PROCESS.json')
    check('failed-B-time-original-word', proc['work_wall_seconds'] == contract['prior_failed_B_work_seconds_from_PROCESS'])
    remaining = Fraction(1200) - Fraction.from_float(110.95357892313041) - Fraction.from_float(proc['work_wall_seconds'])
    check('counts-do-not-hide-failed-attempt', 1102 + 2785 == 3887 and 3887 + 8 == 3895
          and contract['cumulative_named_attempts_with_A_and_failed_B_if_success'] == 3895
          and contract['prior_failed_B_named_attempts'] == 8)
    result = {'schema': 'repo-audit.modal4.B-recovery-metadata-review.v2r2', 'passed': True,
        'checks': checks, 'check_count': len(checks), 'current_identities': identities,
        'source_manifest_sha256': source_sha, 'executor_manifest_sha256': executor_sha,
        'changed_source': changed_source, 'changed_executor': changed_exec, 'added_source': added,
        'byte_identical_inherited_members': inherited, 'core_members': cores,
        'remaining_seconds_before_new_admission_exact_saved_words': {
            'numerator': str(remaining.numerator), 'denominator': str(remaining.denominator),
            'approximate': float(remaining)},
        'candidate_imports': 0, 'candidate_functions_called': 0, 'remote_calls': 0,
        'new_target_or_model_reads': 0, 'scientific_runs': 0, 'candidate_source_modified': False}
    print(json.dumps(create('IDENTITY_AND_BINDING_CHECKS.json', result), sort_keys=True))


if __name__ == '__main__':
    main()
