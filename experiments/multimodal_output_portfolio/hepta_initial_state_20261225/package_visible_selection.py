"""Bind frozen weights and policies to the complete retained cloud archive."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def basename(name):
    if not isinstance(name, str) or Path(name).name != name or name in ('', '.', '..'):
        raise ValueError('expected one artifact basename')
    return name


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--cloud-run', type=Path, required=True)
    parser.add_argument('--archive-sha256', required=True)
    parser.add_argument('--policy', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    library = json.loads((args.cloud_run/'LIBRARY_SAVE_RECEIPT.json').read_text())
    archive = args.cloud_run/basename(library['file_name'])
    archive_sha = sha(archive.read_bytes())
    if archive_sha != args.archive_sha256 or archive.stat().st_size != library['file_size_bytes']:
        raise ValueError('raw archive identity differs')
    payloads = {}
    with zipfile.ZipFile(archive) as original:
        manifest = json.loads(original.read('MANIFEST.json'))
        expected = {row['path'] for row in manifest['files']} | {'MANIFEST.json'}
        if len(original.namelist()) != len(expected) or set(original.namelist()) != expected:
            raise ValueError('original manifest membership differs')
        for row in manifest['files']:
            raw = original.read(row['path'])
            if len(raw) != row['bytes'] or sha(raw) != row['sha256']:
                raise ValueError('original payload differs: '+row['path'])
        for name in ('checkpoint.npz', 'run_summary.json', 'training_history.json'):
            payloads[name] = original.read('results/training/'+name)
        for name in ('FROZEN_PROVENANCE.json', 'EXECUTION.json', 'ENVIRONMENT.json',
                     'INPUT_MANIFEST.json', 'MANIFEST.json', 'logs/training.stdout', 'logs/training.stderr'):
            payloads['cloud/'+name] = original.read(name)
    summary = json.loads(payloads['run_summary.json'])
    selection_raw = (args.policy/'selection.json').read_bytes()
    selection = json.loads(selection_raw)
    parity_raw = (args.policy/'execution_parity.json').read_bytes()
    parity = json.loads(parity_raw)
    if (selection['confirmation_read'] or selection['confirmation_metrics_computed']
            or summary['confirmation_forward_examples'] != 0 or parity['confirmation_read']):
        raise ValueError('publication requires no confirmation access')
    if (selection['model_checkpoint_sha256'] != sha(payloads['checkpoint.npz'])
            or selection['model_run_summary_sha256'] != sha(payloads['run_summary.json'])
            or parity['selection_sha256'] != sha(selection_raw)
            or parity['checkpoint_sha256'] != selection['model_checkpoint_sha256']):
        raise ValueError('frozen model/selection/execution identity differs')
    payloads['selection.json'], payloads['execution_parity.json'] = selection_raw, parity_raw
    laws = basename(selection['validation_laws_path'])
    payloads[laws] = (args.policy/laws).read_bytes()
    if sha(payloads[laws]) != selection['validation_laws_sha256']:
        raise ValueError('validation laws differ')
    for candidate in selection['candidates']:
        if candidate['policy_path'] is not None:
            name = basename(candidate['policy_path'])
            payloads[name] = (args.policy/name).read_bytes()
            if sha(payloads[name]) != candidate['policy_sha256']:
                raise ValueError('candidate policy differs')
    package_manifest = {'schema': 'hepta.frozen-output-selection-package.v1',
                        'files': {name: {'bytes': len(raw), 'sha256': sha(raw)}
                                  for name, raw in sorted(payloads.items())}}
    args.output.mkdir(parents=True)
    bundle = args.output/'frozen_model_and_policy.zip'
    with zipfile.ZipFile(bundle, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as output:
        for name, raw in sorted(payloads.items()):
            output.writestr(name, raw)
        output.writestr('PACKAGE_MANIFEST.json', json.dumps(package_manifest, indent=2)+'\n')
    for name, raw in (('selection.json', selection_raw), ('run_summary.json', payloads['run_summary.json']),
                      ('execution_parity.json', parity_raw)):
        (args.output/name).write_bytes(raw)
    publication = {'schema': 'hepta.visible-selection-publication.v1',
                   'training_source_commit': '170b3a48fc84a7d570e2bb6a00ad967a1efab9f6',
                   'fitter_source_commit': '40f21f7272b02c6e70fd0a237420f6eff1838530',
                   'archive': {'filename': archive.name, 'sha256': archive_sha,
                               'bytes': archive.stat().st_size,
                               'library_file_id': library['library_file_id'],
                               'payload_files_verified': len(manifest['files'])},
                   'git_bundle': {'filename': bundle.name, 'bytes': bundle.stat().st_size,
                                  'sha256': sha(bundle.read_bytes())},
                   'selection_sha256': sha(selection_raw),
                   'selected_candidate_id': selection['selected_candidate_id'],
                   'checkpoint_sha256': sha(payloads['checkpoint.npz']),
                   'confirmation_read': False,
                   'raw_state_exports': 'critic_fit.npz and validation.npz remain in the complete '
                                        'original Library ZIP; hashes are in run_summary.json',
                   'source_sha256': sha(Path(__file__).read_bytes()),
                   'result_scope': 'validation selection and actual execution parity; confirmation pending'}
    (args.output/'PUBLICATION.json').write_text(json.dumps(publication, indent=2)+'\n')
    print(json.dumps(publication, indent=2))


if __name__ == '__main__':
    main()
