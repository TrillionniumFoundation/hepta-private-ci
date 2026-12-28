"""Verify saved bridge artifacts and source identities; execute no model or Rust."""

import argparse
import hashlib
import json
from pathlib import Path
import traceback
import zipfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(name):
    return json.loads((HERE / name).read_bytes())


def verify(report):
    def check(name, condition, detail):
        report['checks'].append({'name': name, 'passed': bool(condition), 'detail': detail})
        if not condition:
            raise ValueError(name)

    frozen = read('FROZEN_SOURCES.json')['source_sha256']
    check('frozen_sources', all(digest((ROOT / p).read_bytes()) == h for p, h in frozen.items()), len(frozen))
    protocol = json.loads((ROOT / 'tools/hcsn/editing_continuation_20261228/native_bridge/PROTOCOL.json').read_bytes())
    check('frozen_input_artifacts', all(digest((ROOT / p).read_bytes()) == h for p, h in protocol['frozen_inputs'].items()), len(protocol['frozen_inputs']))
    prior = HERE.parent / 'PUBLICATION_MANIFEST.json'
    check('prior_manifest_identity', digest(prior.read_bytes()) == '08fe5268eb3a909a6aa6d03e646eabb8612a34fdcc98f1e6144de15ab03e91db', str(prior.relative_to(ROOT)))
    prior_items = json.loads(prior.read_bytes())['files']
    check('prior_published_files_unchanged', all((ROOT / x['path']).stat().st_size == x['bytes'] and digest((ROOT / x['path']).read_bytes()) == x['sha256'] for x in prior_items), len(prior_items))

    stage = read('STAGE_1.json')
    staged_raw = (HERE / 'CAPSULE_STAGE_1.zip').read_bytes()
    check('initial_capsule_transfer', len(staged_raw) == stage['archive_bytes'] and digest(staged_raw) == stage['archive_sha256'], len(staged_raw))
    fixture = read('FIXTURE_TRANSFER.json')
    fixture_raw = (HERE / 'FIXTURE_TRANSFER.zip').read_bytes()
    check('fixture_transfer_archive', len(fixture_raw) == fixture['archive_bytes'] and digest(fixture_raw) == fixture['archive_sha256'], len(fixture_raw))
    with zipfile.ZipFile(HERE / 'FIXTURE_TRANSFER.zip') as z:
        check('fixture_transfer_members', set(z.namelist()) == set(fixture['files']) and len(z.namelist()) == len(fixture['files']) and all(digest(z.read(p)) == v['sha256'] and len(z.read(p)) == v['bytes'] for p, v in fixture['files'].items()), len(fixture['files']))
        transferred = [p for p in fixture['files'] if p.startswith('fixtures/')]
        check('transferred_fixtures_still_equal', all((HERE / p).read_bytes() == z.read(p) for p in transferred), len(transferred))

    archive = read('ROG_ORIGINALS.json')
    raw = (HERE / 'ROG_ORIGINALS.zip').read_bytes()
    check('original_archive_identity', len(raw) == archive['archive_bytes'] and digest(raw) == archive['archive_sha256'], len(raw))
    with zipfile.ZipFile(HERE / 'ROG_ORIGINALS.zip') as z:
        members = archive['members']
        check('original_member_inventory', len(z.namelist()) == len(set(z.namelist())) and set(z.namelist()) == set(members), len(members))
        check('all_original_member_bytes', all(len(z.read(p)) == item['bytes'] and digest(z.read(p)) == item['sha256'] for p, item in members.items()), len(members))
        mirrors = [p for p in members if p.startswith(('build_1/', 'build_2/', 'native_qualification/'))]
        check('local_raw_receipt_mirrors', all((HERE / p).read_bytes() == z.read(p) for p in mirrors), len(mirrors))
        capsule = read('CAPSULE_SOURCE.json')
        check('original_crate_sources', all(digest(z.read('source/' + p)) == h == digest((ROOT / p).read_bytes()) for p, h in capsule['original_source_sha256'].items()), len(capsule['original_source_sha256']))
        generated = z.read('source/codex-rs/Cargo.toml')
        check('generated_capsule_workspace', digest(generated) == capsule['generated_workspace_sha256'] == digest((HERE / 'CAPSULE_WORKSPACE.toml').read_bytes()), 'deliberately not the production workspace manifest')
        check('built_native_sources', all(z.read('source/' + p) == (ROOT / p).read_bytes() for p in frozen if '/rust/' in p), 7)

    producer, native, execution = read('fixtures/PRODUCER.json'), read('native_qualification/stdout.json'), read('native_qualification/EXECUTION.json')
    check('producer_source_identity', all(digest((ROOT / p).read_bytes()) == h for p, h in producer['source'].items()), len(producer['source']))
    check('producer_execution_scope', producer['status'] == 'passed' and producer['fresh_body_forward_events'] == 7 and producer['large_body_forward_events'] == 0, 'seven fresh tiny event attempts, saved large replay only')
    check('cases_independent_pin', digest((HERE / 'fixtures/CASES.json').read_bytes()) == execution['cases_sha256'] == producer['cases_sha256'], execution['cases_sha256'])
    check('native_sources_before_after', execution['source_before'] == execution['source_after'] and all((capsule['generated_workspace_sha256'] if p == 'codex-rs/Cargo.toml' else digest((ROOT / p).read_bytes())) == h for p, h in execution['source_before'].items()), len(execution['source_before']))
    check('native_stdout_identity', digest((HERE / 'native_qualification/stdout.json').read_bytes()) == execution['stdout_sha256'], execution['stdout_sha256'])
    check('native_stderr_identity', digest((HERE / 'native_qualification/stderr.txt').read_bytes()) == execution['stderr_sha256'], execution['stderr_sha256'])
    check('single_prescribed_native_run', execution['native_qualification_attempts'] == 1 and execution['returncode'] == 0 and native['passed'] and len(native['checks']) == 45 and all(c['passed'] for c in native['checks']) and len(native['rows']) == 16, '45 checks, 16 saved successful rows')
    build = read('build_2/BUILD.json')
    check('compiled_binary_pin', build['binary']['sha256'] == execution['binary_sha256'] == archive['binary_retained_remotely']['sha256'], 'binary bytes remain on ROG; complete source and lock archived')
    first = read('build_1/BUILD.json')
    check('offline_failure_retained', first['status'] == 'failed' and any(x['returncode'] != 0 for x in first['commands']) and build['returncode'] == 0, 'original failed offline build, then locked dependency fetch/build')
    review = read('SAVED_MATH_REVIEW.json')
    check('independent_review_bound', review['passed'] and review['identities']['stdout'] == execution['stdout_sha256'] and review['identities']['execution'] == digest((HERE / 'native_qualification/EXECUTION.json').read_bytes()) and review['identities']['script'] == digest((HERE / 'review_saved_math.py').read_bytes()), 'saved-data recomputation, zero new model/native/training calls')
    report.update(passed=True, new_body_calls=0, new_native_calls=0, source_sha256=digest(Path(__file__).read_bytes()), original_members=len(archive['members']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    result = {'schema': 'hepta.hcsn.native-event-collection-verification.v1', 'passed': False, 'checks': []}
    try:
        verify(result)
    except Exception:
        result['error'] = traceback.format_exc()
    with Path(args.output).open('x') as out:
        json.dump(result, out, indent=2, sort_keys=True)
        out.write('\n')
    print(json.dumps({'passed': result['passed'], 'checks': len(result['checks']), 'error': result.get('error')}))
    raise SystemExit(0 if result['passed'] else 1)
