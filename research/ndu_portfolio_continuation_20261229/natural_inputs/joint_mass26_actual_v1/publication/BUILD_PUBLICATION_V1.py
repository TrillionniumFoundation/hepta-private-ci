"""Snapshot accepted Joint26 originals without importing or rerunning science."""
import hashlib
import json
from pathlib import Path
import re
import stat

W = Path('/workspace/scratch/ca8ebade3ce1')
B = W / 'runtime_compute'
P = Path(__file__).resolve().parent
PREFIX = 'research/ndu_portfolio_continuation_20261229/natural_inputs/joint_mass26_actual_v1'
S = P / 'snapshot' / PREFIX
ROOTS = (
    ('science_source', W / 'general_persistent/joint_mass_sensitivity_qualification_source_v1'),
    ('transport_history/v1', B / 'joint_mass26_local_transport_source_v1'),
    ('transport/v2', B / 'joint_mass26_local_transport_source_v2'),
    ('actual', B / 'execution/joint_mass26_actual_local_v1'),
    ('host', B / 'joint_mass26_local_launch_record_v1'),
    ('runtime_review/build_v1', B / 'joint_mass26_local_build_evidence_v1'),
    ('runtime_review/build_v2', B / 'joint_mass26_local_build_evidence_v2'),
    ('runtime_review/actual', B / 'execution/joint_mass26_actual_readback_v1'),
    ('reviews/root/source', W / 'root_reviews/joint26_source_v1'),
    ('reviews/root/transport_v1', W / 'root_reviews/joint26_transport_v1'),
    ('reviews/root/transport_v2', W / 'root_reviews/joint26_transport_v2'),
    ('reviews/root/actual', W / 'root_reviews/joint26_actual_v1'),
)
PINS = {
    'actual/science/QUALIFICATION.json': 'e3e274aea33736db497245e52f4c2765d481626eac0596371a757b21c0c36c0f',
    'actual/RUN_RECEIPT.json': '44f37dfacec157e348b603a493968ed45bebda7389001dcffcd2bc919adc4935',
    'actual/ARTIFACT_MANIFEST.json': '131f8cb2dc6f870aafa8a4f1e3a1760426856a15cdacf8a6db532da87e898d1a',
    'reviews/root/actual/ROOT_ACTUAL_READBACK_V1.json': 'f40d41295d9e1ad6fa190c4b557e817d5996e5d86a35390b8b1cf3529bddd1d0',
}
GROUPS = []


def check(condition, label):
    if condition is not True:
        raise ValueError(label)


def identity(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
            'git_blob_sha1': hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest(),
            'lines': len(data.splitlines())}


def add_group(title, names, files, mechanically_repeated=()):
    check(bool(names), 'EMPTY_GROUP')
    number = len(GROUPS) + 1
    handwriting = 0
    for name in names:
        row = files[name]
        check('logical_group' not in row, 'DUPLICATE_GROUP')
        row['logical_group'] = number
        prose = Path(name).suffix in ('.py', '.md', '.patch') or name.endswith('MANUAL_FINDINGS_V1.json')
        row['new_handwritten_lines'] = row['lines'] if prose else 0
        if name in mechanically_repeated:
            row['new_handwritten_lines'] = 0
            row['mechanical_exact_copy_of'] = name.replace('transport/v2/', 'transport_history/v1/', 1)
        handwriting += row['new_handwritten_lines']
    check(handwriting < 500, 'GROUP_500_LINES:' + title)
    GROUPS.append({'number': number, 'title': title, 'paths': names, 'new_handwritten_lines': handwriting})


def main():
    check(not S.exists(), 'FRESH_PUBLICATION_SNAPSHOT')
    sources = {}
    data_by_name = {}
    for prefix, root in ROOTS:
        check(root.is_dir(), 'SOURCE_DIRECTORY:' + str(root))
        for path in sorted(root.rglob('*')):
            check(not path.is_symlink(), 'SOURCE_SYMLINK')
            if path.is_dir():
                continue
            check(stat.S_ISREG(path.stat().st_mode), 'SOURCE_REGULAR')
            name = prefix + '/' + path.relative_to(root).as_posix()
            check(name not in sources, 'DUPLICATE_PATH')
            sources[name] = path
    sources['README_ZH.md'] = P / 'README_ZH.md'
    sources['publication/BUILD_PUBLICATION_V1.py'] = Path(__file__).resolve()
    files = {}
    secret = re.compile(r'(?i)(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|Bearer\s+[A-Za-z0-9._-]{12,}|"(?:launch_nonce|access_token|refresh_token|private_key|password)"\s*:\s*"[^\"]+")')
    for name, path in sources.items():
        data = path.read_bytes()
        text = data.decode('utf-8')
        check(secret.search(text) is None, 'PRIVATE_CREDENTIAL_FIELD:' + name)
        files[name] = {'relative_path': name, 'source_path': str(path),
                       'repository_path': PREFIX + '/' + name, **identity(data)}
        data_by_name[name] = data
    for name, digest in PINS.items():
        check(files[name]['sha256'] == digest, 'ACCEPTED_PIN:' + name)
    manifest = json.loads(data_by_name['actual/ARTIFACT_MANIFEST.json'])
    actual_names = {n.removeprefix('actual/') for n in files if n.startswith('actual/')}
    check(actual_names == {r['path'] for r in manifest['files_excluding_self']} | {'ARTIFACT_MANIFEST.json'},
          'ACTUAL_EXACT_FILE_SET')
    check(len(actual_names) == manifest['files_including_self'] == 114, 'ACTUAL_COUNT')
    for row in manifest['files_excluding_self']:
        item = files['actual/' + row['path']]
        check(item['bytes'] == row['bytes'] and item['sha256'] == row['sha256'], 'ACTUAL_MANIFEST_PIN')
    q = json.loads(data_by_name['actual/science/QUALIFICATION.json'])
    check(q['passed'] is True and q['candidate_calls_attempted'] == 26 and q['reference_calls_attempted'] == 8,
          'ORIGINAL_QUALIFICATION')
    check(q['candidate_work_attempts'] == 6911 and q['reference_arithmetic_steps'] == 4138, 'ORIGINAL_WORK')
    root_review = json.loads(data_by_name['reviews/root/actual/ROOT_ACTUAL_READBACK_V1.json'])
    check(root_review['all_checks_pass'] is True and root_review['checks_count'] == 1218
          and root_review['recorded_tool_exit']['exit_code'] == 0, 'ROOT_ACTUAL_ACCEPTANCE')
    science = 'science_source/'
    add_group('Preserve the exact finite joint-mass candidate core',
        [n for n in files if n.startswith(science + 'science_repo/joint_mass_sensitivity_v1/')], files)
    add_group('Preserve fixed fixtures and independent polynomial reference',
        [n for n in files if n.startswith(science + 'qualification_reference/')], files)
    qp = science + 'science_repo/joint_mass_qualification_v1/'
    for title, names in (
        ('Freeze qualification contract, clock and wire', ['__init__.py','q_contract.py','q_clock.py','q_wire.py']),
        ('Preserve admission and create-only evidence', ['q_admission.py','q_evidence.py']),
        ('Preserve case collection and exact comparisons', ['q_checks.py','q_collect.py']),
        ('Preserve post-seal reference order and final deadline', ['q_oracle.py','q_run.py','qualify.py']),
    ):
        add_group(title, [qp + n for n in names], files)
    add_group('Preserve original theory, protocol and source revisions',
        [n for n in files if n.startswith(science) and 'logical_group' not in files[n]], files)
    t = 'transport_history/v1/'
    for title, names in (
        ('Preserve historical first-error supervisor and file I/O', ['completion_supervisor.py','actions_io.py']),
        ('Preserve historical source binding, driver and result checker', ['local_binding.py','local_driver.py','result_checks.py']),
    ):
        add_group(title, [t + n for n in names], files)
    add_group('Preserve the unexecuted V1 builder and metadata',
        [n for n in files if n.startswith(t) and 'logical_group' not in files[n]], files)
    repeated = []
    for n in files:
        if n.startswith('transport/v2/'):
            old = n.replace('transport/v2/', 'transport_history/v1/', 1)
            if old in files and data_by_name[n] == data_by_name[old]:
                repeated.append(n)
    add_group('Preserve the exact V2 flag correction and unchanged runtime copies',
        [n for n in files if n.startswith('transport/v2/')], files, repeated)
    add_group('Retain every original scientific result, partial and host stream',
        [n for n in files if n.startswith(('actual/', 'host/'))], files)
    add_group('Preserve actual build and read-only reader history',
        [n for n in files if n.startswith('runtime_review/')], files)
    add_group('Preserve independent ROOT science source review',
        [n for n in files if n.startswith('reviews/root/source/')], files)
    add_group('Preserve independent ROOT V1 refusal and V2 final gate',
        [n for n in files if n.startswith(('reviews/root/transport_v1/', 'reviews/root/transport_v2/'))], files)
    add_group('Preserve independent ROOT actual readback and original checks',
        [n for n in files if n.startswith('reviews/root/actual/')], files)
    add_group('Document exact actual scope and reproducible publication mapping',
        ['README_ZH.md','publication/BUILD_PUBLICATION_V1.py'], files)
    check(all('logical_group' in row for row in files.values()), 'UNGROUPED_FILE')
    for name, data in data_by_name.items():
        target = S / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            check(stream.write(data) == len(data), 'SNAPSHOT_SHORT_WRITE')
        check(target.read_bytes() == data, 'SNAPSHOT_BYTES')
    value = {'schema':'hepta.joint26.accepted-publication-manifest.v1', 'prefix':PREFIX,
             'files':list(files.values()), 'groups':GROUPS,
             'original_files_count':len(files), 'original_bytes':sum(r['bytes'] for r in files.values()),
             'all_originals_before_after_exact':True, 'scientific_calls_during_publication':0,
             'private_media_or_weights_included':False, 'maximum_new_handwritten_lines':max(g['new_handwritten_lines'] for g in GROUPS),
             'original_source_only_and_pending_fields_preserved':True,
             'root_actual_review_sha256':PINS['reviews/root/actual/ROOT_ACTUAL_READBACK_V1.json']}
    mdata = (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()
    with (S / 'PUBLICATION_MANIFEST_V1.json').open('xb') as stream:
        check(stream.write(mdata) == len(mdata), 'MANIFEST_WRITE')
    number = len(GROUPS) + 1
    files['PUBLICATION_MANIFEST_V1.json'] = {'relative_path':'PUBLICATION_MANIFEST_V1.json',
        'source_path':str(S / 'PUBLICATION_MANIFEST_V1.json'), 'repository_path':PREFIX + '/PUBLICATION_MANIFEST_V1.json',
        **identity(mdata), 'logical_group':number, 'new_handwritten_lines':0}
    GROUPS.append({'number':number,'title':'Index every original and publication budget','paths':['PUBLICATION_MANIFEST_V1.json'],'new_handwritten_lines':0})
    for name, path in sources.items():
        check(path.read_bytes() == data_by_name[name], 'SOURCE_AFTER_CHANGED:' + name)
    upload = {'schema':'hepta.joint26.publication-upload-index.v1', 'prefix':PREFIX,
        'snapshot_root':str(S),'files':list(files.values()),'groups':GROUPS,
        'files_total':len(files),'total_bytes':sum(r['bytes'] for r in files.values()),
        'maximum_new_handwritten_lines':max(g['new_handwritten_lines'] for g in GROUPS),
        'original_sources_before_after_exact':True,'publication_manifest':identity(mdata),'git_mutations':0}
    with (P / 'UPLOAD_INDEX_V1.json').open('x') as stream:
        json.dump(upload,stream,ensure_ascii=False,indent=2)
        stream.write('\n')
    print(json.dumps({k:upload[k] for k in ['files_total','total_bytes','maximum_new_handwritten_lines','publication_manifest']}))


if __name__ == '__main__':
    main()
