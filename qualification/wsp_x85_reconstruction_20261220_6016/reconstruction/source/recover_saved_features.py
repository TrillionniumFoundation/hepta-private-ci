"""Read immutable saved inputs/features. No public43, represent, H or model.

Public43 reconstruction and baseline hidden checks require a separate reviewed
computation. This stage only copies existing words and checks frozen identities.
"""
import ast
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import struct
import tarfile
import time
import zipfile

ROOT = Path(__file__).resolve().parent
DOWNLOAD = Path('/tmp/wsp601614-x85-source-downloads-20261220')
PREVIOUS = Path('/tmp/wsp601614-closed2288-necessary-outer-preparation-20261218-v2')
DESIGN_NAME = 'Hepta_Fit53_Reachable_Root_Repair_161_Full_Evidence_20261217.private.zip'
FRESH_NAME = 'Hepta_Fit53_Five_Endpoint_Fresh128_Original_Full_Evidence_20261218.private.zip'
DESIGN_BASE = 'hepta-reachable-root-repair-2a7-v1/'
CAPTURE_BASE = PREVIOUS/'recovered_capture16/verified_originals/output'
OUTPUT = ROOT/'saved_feature_recovery'
START = time.monotonic()
CPU = time.process_time()
COUNTS = {'new_public43': 0, 'new_represent': 0, 'new_hidden48': 0,
          'new_head_forward': 0, 'new_Actor': 0, 'new_DP': 0,
          'new_optimizer': 0, 'new_backward': 0, 'new_world': 0,
          'new_label': 0, 'new_weight_candidate': 0,
          'world_sources_read': 0, 'row_identity_checks': 0,
          'fresh_saved_q_word_checks': 0, 'copied_mass_bank_F64_words': 0}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def pinned(path, size, digest):
    raw = path.read_bytes()
    need(len(raw) == size and sha(raw) == digest, 'file identity: ' + str(path))
    return raw


def npy(raw):
    stream = io.BytesIO(raw)
    need(stream.read(6) == b'\x93NUMPY', 'NPY magic')
    version = stream.read(2)
    need(version in (b'\1\0', b'\2\0'), 'NPY version')
    size = struct.unpack('<H' if version == b'\1\0' else '<I',
                         stream.read(2 if version == b'\1\0' else 4))[0]
    header = ast.literal_eval(stream.read(size).decode('latin1'))
    need(set(header) == {'descr', 'fortran_order', 'shape'} and not header['fortran_order'],
         'bounded plain contiguous NPY')
    need(header['descr'] in ('<f8', '<i4', '<i8', '|u1', '|b1'), 'numeric dtype')
    element = {'<f8': 8, '<i4': 4, '<i8': 8, '|u1': 1, '|b1': 1}[header['descr']]
    payload = stream.read()
    need(len(payload) == math.prod(header['shape']) * element, 'NPY payload length')
    return header, payload


def npz(raw, selected):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(len(z.namelist()) == len(set(z.namelist())), 'unique NPZ names')
        return {name: npy(z.read(name + '.npy')) for name in selected}


def array(item, dtype, shape):
    header, raw = item
    need(header == {'descr': dtype, 'fortran_order': False, 'shape': shape},
         'exact array shape/dtype')
    return raw


def verified_tar(raw):
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as t:
        members = t.getmembers()
        need(all(x.isfile() and Path(x.name).name == x.name for x in members), 'flat data-only tar')
        need(len({x.name for x in members}) == len(members), 'unique tar members')
        manifest_raw = t.extractfile('WORLD_CONTENT_MANIFEST.json').read()
        manifest = json.loads(manifest_raw)
        selected = {}
        for e in manifest['files']:
            b = t.extractfile(e['path']).read()
            need(len(b) == e['bytes'] and sha(b) == e['sha256'], 'world member pin')
            if e['path'] in ('INPUTS.private.json.gz', 'FULL_FORWARD.private.npz'):
                selected[e['path']] = b
        need(set(selected) == {'INPUTS.private.json.gz', 'FULL_FORWARD.private.npz'},
             'saved world input and features')
        return selected, sha(manifest_raw)


def write(name, raw):
    p = OUTPUT/name
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('xb') as f:
        f.write(raw)
    return {'path': str(p), 'bytes': len(raw), 'sha256': sha(raw)}


need(not OUTPUT.exists(), 'recovery output must be fresh; no repeated overwrite')
design_raw = pinned(DOWNLOAD/DESIGN_NAME, 69732150,
                    'abbd17fa389f1b155f0a89b744cd80b877b3df20fa2bc81ff662df6f501d7dce')
fresh_raw = pinned(DOWNLOAD/FRESH_NAME, 18125986,
                   '1c8a0394d047e56c602a5e319ecb9f1b8af12ca399821c39ea4bffc26a9511ee')
combined_raw = pinned(CAPTURE_BASE/'COMBINED2288_PROTECTED_INPUTS.private.npz', 933616,
                      '02713e60d9a4bad094adbb36e48ae9fbbb96b82d47694303e12f4c68434200cd')
identities_raw = pinned(CAPTURE_BASE/'COMBINED2288_ROW_IDENTITIES.json', 199502,
                        '532c35ffc953b190090b15266cda62008c927a29b4ce04ea2cfd5e6e21c7e5f6')
identities = json.loads(identities_raw)['rows']
need(len(identities) == 2288, 'original row count')
data = npz(combined_raw, ['hidden49', 'BP4_q', 'masks', 'desired_actions',
                        'world_indices', 'local_states', 'global_ids', 'domain'])
hidden = array(data['hidden49'], '<f8', (2288, 49))
scores = array(data['BP4_q'], '<f8', (2288, 6))
masks = array(data['masks'], '|b1', (2288, 6))
labels = array(data['desired_actions'], '|u1', (2288,))
domains = array(data['domain'], '|u1', (2288,))
world_indices = struct.unpack('<2288i', array(data['world_indices'], '<i4', (2288,)))
local_states = struct.unpack('<2288i', array(data['local_states'], '<i4', (2288,)))
global_ids = struct.unpack('<2288q', array(data['global_ids'], '<i8', (2288,)))
need(domains == bytes(1387) + bytes([1])*901, 'same frozen partitions')
need(len(set(zip(domains, world_indices, local_states))) == 2288, 'distinct complete identities')

mass_bank_rows = [None]*2288
selected_states = [None]*2288
row_map = [None]*2288
world_records = []
source_pins = []
with zipfile.ZipFile(io.BytesIO(design_raw)) as dz, zipfile.ZipFile(io.BytesIO(fresh_raw)) as fz:
    dm = json.loads(dz.read(DESIGN_BASE + 'ARCHIVE_CONTENT_MANIFEST.json'))
    fm = json.loads(fz.read('ALL_EVIDENCE_MANIFEST.json'))
    for archive, prefix, manifest in ((dz, DESIGN_BASE, dm), (fz, '', fm)):
        for e in manifest['files']:
            b = archive.read(prefix + e['path'])
            need(len(b) == e['bytes'] and sha(b) == e['sha256'], 'complete source archive manifest')
    dm = {e['path']: e for e in dm['files']}
    fm = {e['path']: e for e in fm['files']}
    design_scope = json.loads(dz.read(DESIGN_BASE + 'WORLD_SCOPE.json'))['worlds']
    need(len(design_scope) == 161, 'original design world order')
    fresh_names = sorted(n for n in fz.namelist() if n.startswith('run/worlds/') and n.endswith('.tar.gz'))
    need(len(fresh_names) == 128, 'complete original fresh128 set')
    for n in ('joint_deploy.py', 'joint_task.py', 'legacy_task.py', 'ORIGINAL_SOURCE_PINS.json'):
        name = 'inputs/original_sources/' + n
        a, b = dz.read(DESIGN_BASE+name), fz.read(name)
        need(a == b, 'same original source across domains')
        source_pins.append(write('original_sources/'+n, a))
    template = dz.read(DESIGN_BASE+'inputs/parent_template.private.json.gz')
    need(template == fz.read('inputs/parent_template.private.json.gz'), 'same physical template bytes')
    artifact = json.loads(gzip.decompress(template))
    physical_id = sha(canonical({k: v for k, v in artifact.items() if k != 'network'}))
    need(physical_id == '1a1feb47e0c83daf9bce1b451c3934702e7e87c84de5e351e15dcf3fb6cec5aa',
         'original nonnetwork physical template')
    source_pins.append(write('original_sources/parent_template.private.json.gz', template))
    source_pins.append(write('ORIGINAL_DESIGN_PROFILE.json', dz.read(DESIGN_BASE+'NUMERIC_PROFILE_FROZEN.json')))
    source_pins.append(write('ORIGINAL_FRESH_PROFILE.json', fz.read('NUMERIC_PROFILE_FROZEN.json')))
    fresh_offset = 0
    for domain in (0, 1):
        scope = design_scope if domain == 0 else fresh_names
        for wi, entry in enumerate(scope):
            positions = [i for i in range(2288) if domains[i] == domain and world_indices[i] == wi]
            need(positions, 'every frozen source world has a selected row')
            if domain == 0 and entry['stratum'] == 'old33':
                key = entry['key']
                input_name = 'inputs/old33/worlds/'+key+'.json.gz'
                feature_name = 'inputs/old33/prior/'+key+'.npz'
                input_raw = dz.read(DESIGN_BASE+input_name)
                feature_raw = dz.read(DESIGN_BASE+feature_name)
                source = {'archive': DESIGN_NAME, 'input_member': DESIGN_BASE+input_name,
                          'feature_member': DESIGN_BASE+feature_name,
                          'input_pin': dm[input_name], 'feature_pin': dm[feature_name]}
                feature_names = ['mass', 'bank']
            else:
                key = entry['key'] if domain == 0 else Path(entry).stem.removesuffix('.tar')
                archive_name = 'inputs/new128/'+key+'.tar.gz' if domain == 0 else entry
                archive_raw = dz.read(DESIGN_BASE+archive_name) if domain == 0 else fz.read(archive_name)
                members, world_manifest = verified_tar(archive_raw)
                input_raw, feature_raw = members['INPUTS.private.json.gz'], members['FULL_FORWARD.private.npz']
                source = {'archive': DESIGN_NAME if domain == 0 else FRESH_NAME,
                          'world_archive_member': DESIGN_BASE+archive_name if domain == 0 else archive_name,
                          'world_archive_sha256': sha(archive_raw),
                          'world_content_manifest_sha256': world_manifest,
                          'input_member': 'INPUTS.private.json.gz',
                          'feature_member': 'FULL_FORWARD.private.npz'}
                feature_names = ['common_mass', 'common_bank', 'legal_masks']
                if domain == 1:
                    feature_names.append('matched_bp4_f32__q')
            world = json.loads(gzip.decompress(input_raw))
            n = len(world['states'])
            offset = entry['offset'] if domain == 0 else fresh_offset
            if domain == 0:
                need(n == entry['states'] and world['root'] == entry['root'], 'original design scope')
                need(sha(canonical({k: world[k] for k in ('public', 'states', 'masks', 'root', 'raw_laws')}))
                     == entry['state_mask_law_identity'], 'design original full state-mask-law binding')
            else:
                fresh_offset += n
            arrays = npz(feature_raw, feature_names)
            mass = array(arrays[feature_names[0]], '<f8', (n, 33))
            bank = array(arrays[feature_names[1]], '<f8', (n, 9))
            stored_masks = array(arrays['legal_masks'], '|b1', (n, 6)) if 'legal_masks' in arrays else None
            stored_scores = array(arrays['matched_bp4_f32__q'], '<f8', (n, 6)) if domain == 1 else None
            source.update({'domain': domain, 'world_index': wi, 'world_key': key,
                           'state_count': n, 'global_offset': offset,
                           'input_bytes': len(input_raw), 'input_sha256': sha(input_raw),
                           'feature_bytes': len(feature_raw), 'feature_sha256': sha(feature_raw),
                           'feature_members': feature_names[:2]})
            world_records.append({'domain': domain, 'world_index': wi, 'world_key': key,
                                  'public': world['public'], 'source': source})
            write('original_world_inputs/'+str(domain)+'_'+key+'.json.gz', input_raw)
            for i in positions:
                identity = identities[i]
                si = local_states[i]
                need(0 <= si < n and global_ids[i] == offset + si, 'exact world/state/global map')
                need(identity['state'] == si and identity['world_index'] == wi and
                     identity['global_state'] == global_ids[i] and
                     identity['domain'] == ('design161' if domain == 0 else 'fresh128'), 'JSON/NPZ identity agrees')
                if domain == 1:
                    need(identity['world'] == key, 'fresh original world key')
                mask = bytes(int(v) for v in world['masks'][si])
                need(all(type(v) is bool for v in world['masks'][si]) and mask == masks[i*6:(i+1)*6],
                     'same physical legal-mask row')
                if stored_masks is not None:
                    need(mask == stored_masks[si*6:(si+1)*6], 'source saved legal masks')
                if stored_scores is not None:
                    need(stored_scores[si*48:(si+1)*48] == scores[i*48:(i+1)*48], 'original BP4 six scores bit equal')
                    COUNTS['fresh_saved_q_word_checks'] += 6
                row = mass[si*264:(si+1)*264] + bank[si*72:(si+1)*72]
                need(len(row) == 336 and all(math.isfinite(x[0]) for x in struct.iter_unpack('<d', row)),
                     'exact finite 42 stored words')
                mass_bank_rows[i] = row
                selected_states[i] = {'row': i, 'domain': domain, 'world_index': wi, 'state': si,
                                      'state_record': world['states'][si]}
                row_map[i] = {'row': i, 'original_identity': identity, 'world_key': key,
                              'input_sha256': source['input_sha256'], 'feature_sha256': source['feature_sha256'],
                              'state_record_sha256': sha(canonical(world['states'][si])),
                              'mass_bank42_word_sha256': sha(row),
                              'hidden49_word_sha256': sha(hidden[i*392:(i+1)*392]),
                              'BP4_q_word_sha256': sha(scores[i*48:(i+1)*48])}
                COUNTS['row_identity_checks'] += 1
                COUNTS['copied_mass_bank_F64_words'] += 42
            COUNTS['world_sources_read'] += 1
    need(fresh_offset == 56392, 'full frozen fresh128 state catalogue size')

need(COUNTS['row_identity_checks'] == 2288 and all(x is not None for x in mass_bank_rows),
     'complete preserved row order')
pins = []
pins.append(write('MASS_BANK42.f64le', b''.join(mass_bank_rows)))
pins.append(write('BASELINE_H49.f64le', hidden))
pins.append(write('BASELINE_Q6.f64le', scores))
pins.append(write('MASKS.uint8', masks))
pins.append(write('LABELS.uint8', labels))
pins.append(write('STATE_RECORDS.private.json.gz', gzip.compress(canonical({'worlds': world_records,
    'rows': selected_states}), compresslevel=9, mtime=0)))
pins.append(write('ROW_MAP.private.json.gz', gzip.compress(canonical({'rows': row_map}), compresslevel=9, mtime=0)))
pins.append(write('ORIGINAL_ROW_IDENTITIES.json', identities_raw))
bp4 = pinned(PREVIOUS/'inputs/BP4.safetensors', 17592,
             '1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134')
pins.append(write('BP4.safetensors', bp4))
pins.append(write('WORLD_SOURCE_PINS.json', canonical({'worlds': [x['source'] for x in world_records]})))
receipt = {'schema': 'hepta.x85.saved-physical-features-recovery.v1',
           'status': 'ALL_2288_SAVED_FEATURE_WORDS_AND_SOURCE_IDENTITIES_RECOVERED',
           'physical_template_identity': physical_id,
           'source_archives': [{'name': DESIGN_NAME, 'bytes': len(design_raw), 'sha256': sha(design_raw)},
                               {'name': FRESH_NAME, 'bytes': len(fresh_raw), 'sha256': sha(fresh_raw)}],
           'source_manifest_entries_verified': {'design161': 2485, 'fresh128': 353},
           'counts': COUNTS, 'files': pins, 'original_source_files': source_pins,
           'public43_reconstruction_completed': False, 'baseline_hidden_comparison_completed': False,
           'original_numeric_platform_equivalence_claim': False,
           'note': 'Existing feature words copied; original source/profile evidence retained. H comparison and any representation edits require separately reviewed computation.',
           'CPU_seconds': time.process_time()-CPU, 'wall_seconds': time.monotonic()-START}
write('RECOVERY_RESULT.json', canonical(receipt))
print(json.dumps(receipt, sort_keys=True, indent=2))
