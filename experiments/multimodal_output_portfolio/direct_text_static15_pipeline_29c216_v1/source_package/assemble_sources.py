"""Author-only exact file copy/hash assembly; never imports candidate sources."""
from pathlib import Path
import hashlib
import json
import os

ROOT = Path('/workspace/scratch/29c21622cfa1')
HERE = Path(__file__).resolve().parent
OUT = HERE / 'source'
DIRECT = Path('/workspace/scratch/93254713cb3c/hepta-private-ci/experiments/multimodal_output_portfolio/supervised_direct_once_20261227_9325')
PARENT = ROOT / 'ndu_independent_direct_once_v1/source/dependencies/parent'
REFERENCE = ROOT / 'root_direct_shared_text_construct_v2/first_reference_v2'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def put(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError('No overwrite of a different existing source: ' + str(path))
    else:
        with path.open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise OSError('Whole source readback')


def main():
    inherited = {}
    for root, prefix, expected in (
        (PARENT, 'vendor_parent', '128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0'),
        (DIRECT / 'frozen_source', 'vendor_direct', 'ff67d70f003666e92e0908be2a337e084b6cc687549b6a595ca4b51ab97db155'),
    ):
        raw = (root / 'SOURCE_MANIFEST.json').read_bytes()
        if pin(raw)['sha256'] != expected:
            raise ValueError('Frozen parent manifest')
        mf = json.loads(raw)
        for name, want in mf['files'].items():
            data = (root / name).read_bytes()
            if pin(data) != want:
                raise ValueError('Frozen source member: ' + name)
            put(OUT / prefix / name, data)
            inherited[prefix + '/' + name] = {'original_path': str(root / name), **want}
        put(OUT / prefix / 'SOURCE_MANIFEST.json', raw)
        inherited[prefix + '/SOURCE_MANIFEST.json'] = {'original_path': str(root / 'SOURCE_MANIFEST.json'), **pin(raw)}

    records = {
        'public_binding': ROOT / 'ndu_mm4_supervised_training_v1/source/bindings/PUBLIC_INPUT_BINDING.original.json',
        'after_manifest': DIRECT / 'original/CHECKPOINTS.json',
        'after_npz': DIRECT / 'original/NEW11_AFTER.npz',
        'hard_after': DIRECT / 'original/HARD_AFTER.json',
        'payload_comparisons': DIRECT / 'original/ALL_HARD_PAYLOAD_COMPARISONS.json',
        'old_status': DIRECT / 'original/STATUS.json',
        'old_reader_result': DIRECT / 'independent_readback/RESULT.json',
        'old_admission': DIRECT / 'original/ADMISSION.json',
        'reference_result': REFERENCE / 'RESULT.json',
        'parameters': REFERENCE / 'PARAMETERS.json',
        'T_weight': REFERENCE / 'T_weight.f64le',
        'T_bias': REFERENCE / 'T_bias.f64le',
    }
    for row in range(2):
        records['raw_after_' + str(row)] = ROOT / 'root_direct_text_boundary_actual_v1/original/science' / ('RAW_after_%d.json' % row)
        for slot in range(4):
            records['ref_%d_%d' % (slot, row)] = REFERENCE / ('REF_%d_%d.RETURN.json' % (slot, row))
    normal_root = ROOT / 'root_supervised_direct_normal_v1'
    for role in ('TRAINING', 'READBACK'):
        for typ in ('STATUS', 'LOGS'):
            records[role.lower() + '_' + typ.lower()] = normal_root / (role + '_' + typ + '_001.original.json')
        for stream in ('stdout', 'stderr'):
            records[role.lower() + '_' + stream] = normal_root / (role + '.' + stream + '.original')
    files = {}
    for key, path in records.items():
        raw = path.read_bytes()
        suffix = '.npz' if key == 'after_npz' else '.f64le' if key in ('T_weight', 'T_bias') else '.raw' if key.endswith(('stdout', 'stderr')) else '.json'
        name = 'data/' + key + suffix
        put(OUT / name, raw)
        files[key] = {'file': name, **pin(raw), 'origin_path': str(path)}
    after_all = json.loads(records['after_manifest'].read_bytes())
    reference = json.loads(records['reference_result'].read_bytes())
    for name in ('T_weight', 'T_bias'):
        if {k: files[name][k] for k in ('bytes', 'sha256')} != {k: reference['parameters'][name][k] for k in ('bytes', 'sha256')}:
            raise ValueError('Exact saved reference parameter identity')
    for row in range(2):
        if {k: files['raw_after_' + str(row)][k] for k in ('bytes', 'sha256')} != reference['inputs']['RAW_after_%d.json' % row]:
            raise ValueError('Exact saved feature/head return identity')
    for item in reference['rows']:
        key = 'ref_%d_%d' % (item['slot'], item['row'])
        if {k: files[key][k] for k in ('bytes', 'sha256')} != {k: item['retained_full_return'][k] for k in ('bytes', 'sha256')}:
            raise ValueError('Exact complete94-class reference return')
    if {k: files['after_npz'][k] for k in ('bytes', 'sha256')} != {k: after_all['after'][k] for k in ('bytes', 'sha256')}:
        raise ValueError('Original full after checkpoint')
    binding = {'schema': 'ndu.direct-text.fixed-static15.frozen-inputs.v1',
        'files': files, 'original_after_metadata': after_all['after'],
        'original_base_identity': after_all['frozen_base_identity'],
        'original_kernel_identity': after_all['frozen_kernel_identity'],
        'source_inheritance': inherited,
        'original_direct_archive': {'bytes': 197206803, 'sha256': '2134a4aa4ad26fbdd5e9190495127b04a4e94be462615922f78ce9874a9327b4'},
        'original_source_sha256': 'ff67d70f003666e92e0908be2a337e084b6cc687549b6a595ca4b51ab97db155',
        'original_parent_sha256': '128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0',
        'original_fixed_terminal_identity': '9cbd73f2116f7c3d9b580d519373cb1d6f5547fcc48ea4268e53767491d40ebd',
        'remote_target_exports_copied_or_opened_by_author': 0,
        'candidate_imports_or_scientific_calls': 0}
    raw = (json.dumps(binding, sort_keys=True, indent=2) + '\n').encode()
    put(OUT / 'DATA_BINDINGS.json', raw)
    print(json.dumps({'inherited_members_including_two_manifests': len(inherited),
                      'fixed_saved_input_files': len(files), 'data_bindings': pin(raw),
                      'candidate_imports_or_calls': 0, 'target_export_source_reads': 0}))


if __name__ == '__main__':
    main()
