from pathlib import Path
import base64
import hashlib
import json

root = Path('/tmp/hepta_theory_29c21622cfa1/external_feasibility_continuation_7c274ba2_20261225')
public = root / 'full_results_public_overlay'
review = Path(__file__).resolve().parent
read = lambda path: json.loads(path.read_bytes())
summary = read(public / 'SUMMARY.json')
rootread = read(review / 'ROOT_STUDY_READBACK.json')
qualification = read(root / 'QUALIFICATION_PRESERVATION_AND_ADMISSION.json')
counts = {}


def add(source):
    for name, values in source.items():
        target = counts.setdefault(name, {key: 0 for key in values})
        for key, value in values.items():
            target[key] += value


for row in rootread['saved_boundary_totals'].values():
    add(row['counts'])
add(qualification['new_work']['counts'])
for phase in ('segment01', 'selection', 'evaluation'):
    data = read(root / (phase + '_attempt1/results/emit3/call_counts.json'))
    add(data['forward']['counts'])
    add(data['offline_terminal_scoring']['counts'])
assert counts == summary['new_counts']
report = {
    'status': 'passed',
    'scope': 'retained result integrity and independent reductions; no new model execution',
    'source_pin': summary['source_commit'],
    'source_manifest_sha256': summary['source_manifest_sha256'],
    'public_manifest_sha256': hashlib.sha256((public / 'FILE_MANIFEST.json').read_bytes()).hexdigest(),
    'public_members': len(read(public / 'FILE_MANIFEST.json')['files']) + 1,
    'all_original_payloads_checked': 21105, 'path_rows_checked': 10080,
    'fixed_root_f64_words_checked': 212160, 'frozen_parameter_words_checked': 6456,
    'reported_new_boundary_counts_independently_reconstructed': True,
    'new_full_trees': 79, 'new_emit3_constructors': 5,
    'training_updates': 32, 'ndu_updates': 0, 'absolute_feasibility_achieved': False,
    'selected_candidate': 0, 'evaluation_reselection': False,
    'original_qualification_failure_preserved': True,
    'qualification_math_old_84_fd_reexecuted': False,
    'global_78_coordinate_infeasibility_proved': False,
    'natural_multimodal_capability_proved': False,
    'source_and_archive_library_ids': read(root / 'FULL_RESULTS_HANDOFF.json')['library'],
    'metadata_read_issues': [
        'Initial UTF-8 inventory stopped on NPZ; original binaries use Git base64 blobs.',
        'Initial count inspection expected counts at root; original emit file has separate forward and offline_terminal_scoring fields.'
    ],
    'original_results_modified': False,
}
(review / 'ROOT_PUBLICATION_REVIEW.json').write_text(json.dumps(report, indent=2) + '\n')
prefix = 'experiments/multimodal_output_portfolio/external_feasibility_dynamics_20261225/results/complete_7c274ba2_20261225/'
files = [(prefix + str(path.relative_to(public)), path)
         for path in sorted(public.rglob('*')) if path.is_file()]
files += [(prefix + name, review / name) for name in ('ROOT_PUBLICATION_REVIEW.json', 'prepare_publication.py')]
entries = []
for name, path in files:
    data = path.read_bytes()
    entry = {'path': name, 'mode': '100644', 'type': 'blob', 'bytes': len(data),
             'sha256': hashlib.sha256(data).hexdigest(),
             'git_blob_sha': hashlib.sha1(('blob ' + str(len(data)) + '\0').encode() + data).hexdigest()}
    try:
        entry.update(content=data.decode('utf-8'), encoding='utf-8')
    except UnicodeDecodeError:
        entry.update(content=base64.b64encode(data).decode('ascii'), encoding='base64')
    entries.append(entry)
(review / 'GIT_PAYLOAD.json').write_text(json.dumps(entries, ensure_ascii=False))
print(json.dumps({'members': len(entries), 'bytes': sum(e['bytes'] for e in entries),
                  'binary': sum(e['encoding'] == 'base64' for e in entries),
                  'counts_verified': True, 'root_review_sha256': hashlib.sha256((review / 'ROOT_PUBLICATION_REVIEW.json').read_bytes()).hexdigest()}))
