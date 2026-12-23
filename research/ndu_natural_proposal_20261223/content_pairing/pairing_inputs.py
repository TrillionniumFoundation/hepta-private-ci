"""Pinned immutable inputs for the training-only saved-content diagnostic.
This module has no model, optimizer, generator, or codec execution at import.
"""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

ROOT = Path(__file__).resolve().parent
FILES = {
    'pairing_inputs.py', 'pairing_scores.py', 'run_content_pairing.py',
    'qualify_pairing.py', 'entrypoint.py', 'PROTOCOL.json', 'IMPLEMENTATION_PLAN_ZH.md', 'README_ZH.md',
    'inherited/audit_bank.py', 'inherited/audit_bundle.py', 'inherited/audit_codec.py',
}
HELPERS = {
    'inherited/audit_bank.py': '0e7b298c9dc9076b262f726fd99f38461dde1f03af478a5bfe10268e699c50f2',
    'inherited/audit_bundle.py': '3972d948775e5362c1c4af2ffd3320eb5a91a154f378f1454e0f6eb5532b5c3b',
    'inherited/audit_codec.py': 'f6c0107008610a3a7bfd5292869ca421ee90c88770f0926dd031502fcf6feedb',
}
FIELDS = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
MODES = ('text', 'image', 'audio', 'video')
CONTEXTS = tuple(range(8, 16))
CHECKPOINTS = (
    ('initial', 'actual/initial', 'initial'),
    ('head8', 'actual/supervised_08', 'supervised_08'),
    ('head32', 'actual/supervised_32', 'supervised_32'),
    ('joint1', 'actual/joint_01', 'joint_01'),
    ('joint2', 'actual/joint_02', 'joint_02'),
)
FORBIDDEN = {'torch', 'numpy', 'scipy', 'mpmath', 'neural_media_model',
             'neural_media_codecs', 'proposal_worker', 'proposal_train', 'solver'}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       ensure_ascii=True, allow_nan=False) + '\n').encode('ascii')


def parse(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            need(key not in result, 'Duplicate JSON field')
            result[key] = value
        return result
    def nonfinite(_value):
        raise ValueError('Nonfinite JSON constant')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)


def stamp(info):
    return {key: getattr(info, key) for key in FIELDS}


def read_original(path, cap, expected=None):
    path = Path(path)
    need(path.is_absolute() and path.resolve() == path, 'Canonical absolute original path')
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and 0 <= before.st_size <= cap, 'Bounded regular single-link original')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        need(stamp(os.fstat(stream.fileno())) == stamp(before), 'Original opened inode')
        raw = stream.read(cap + 1)
        need(len(raw) == before.st_size and stamp(os.fstat(stream.fileno())) == stamp(before),
             'Complete unchanged original file read')
    need(stamp(path.lstat()) == stamp(before), 'Original path unchanged during read')
    observed = identity(raw)
    need(expected is None or observed == expected, 'Externally pinned complete original bytes')
    return raw, dict(observed, stat=stamp(before))


def guard_output(path, protected):
    path = Path(path).absolute()
    need(path.resolve() == path and not path.exists() and not path.is_symlink(),
         'Fresh canonical output before any mkdir')
    for original in protected:
        original = Path(original).resolve()
        scope = original if original.is_dir() else original.parent
        need(not path.is_relative_to(scope) and not scope.is_relative_to(path),
             'Output cannot overlap source or immutable original directories')
    return path


def source_snapshot(expected_sha256):
    raw, manifest_id = read_original(ROOT / 'SOURCE_MANIFEST.json', 65536)
    need(identity(raw)['sha256'] == expected_sha256, 'Externally fixed complete source closure')
    manifest = parse(raw)
    need(set(manifest) == {'schema', 'files'}
         and manifest['schema'] == 'natural-content-pairing-source-v1'
         and set(manifest['files']) == FILES, 'Exact closed pairing source namespace')
    words, observed = {'SOURCE_MANIFEST.json': raw}, {'SOURCE_MANIFEST.json': manifest_id}
    for name in sorted(FILES):
        words[name], observed[name] = read_original(ROOT / name, 262144, manifest['files'][name])
    for name, digest in HELPERS.items():
        need(identity(words[name])['sha256'] == digest, 'Unmodified inherited helper source')
    protocol = parse(words['PROTOCOL.json'])
    need(protocol['schema'] == 'saved-training-content-pairing-prospective-v1'
         and protocol['split'] == 'train' and protocol['context_indices'] == list(CONTEXTS)
         and [(v['label'], v['prefix'], v['checkpoint_stem']) for v in protocol['checkpoints']]
         == list(CHECKPOINTS), 'Fixed all-five training design')
    return words, observed, protocol


def enable_helpers():
    need(not any(name.split('.')[0] in FORBIDDEN for name in sys.modules),
         'Fresh standard-library-only diagnostic')
    helper_root = ROOT / 'inherited'
    sys.path.insert(0, str(helper_root))
    for name in ('audit_bundle', 'audit_bank', 'audit_codec'):
        need(name not in sys.modules, 'Inherited helper cannot be preloaded elsewhere')
    import audit_bank
    import audit_bundle
    import audit_codec
    for module in (audit_bank, audit_bundle, audit_codec):
        need(Path(module.__file__).resolve() == helper_root / (module.__name__ + '.py'),
             'Actual helper import origin is the pinned copy')
    return audit_bank, audit_bundle, audit_codec


def select_training_targets(manifest, expected):
    """Pure metadata selection; never opens a file and rejects eval selections."""
    packets = manifest.get('packets')
    need(manifest.get('schema') == 'epic16-neural-media-bank-v1'
         and type(packets) is list and len(packets) == 16, 'Complete original bank metadata')
    need([p.get('split') for p in packets] == ['eval'] * 8 + ['train'] * 8,
         'Unchanged fixed split and context ordering')
    selected, names = [], []
    for index in CONTEXTS:
        packet = packets[index]
        need(packet['split'] == 'train' and type(packet.get('targets')) is list
             and len(packet['targets']) == 4, 'Only four clean targets for each training context')
        rows = []
        for descriptor in packet['targets']:
            need(type(descriptor) is dict and set(descriptor) == {'name', 'bytes', 'sha256'}
                 and descriptor == expected.get(descriptor.get('name')),
                 'Target descriptor belongs to fixed complete bank identity map')
            name = descriptor['name']
            need(type(name) is str and name.isascii() and not name.startswith('/')
                 and '\\' not in name and all(p not in ('', '.', '..') for p in name.split('/'))
                 and type(descriptor['bytes']) is int and 0 <= descriptor['bytes'] <= 32768,
                 'Bounded canonical training target member')
            rows.append(dict(descriptor))
            names.append(name)
        selected.append({'context_index': index, 'targets': rows})
    need(len(set(names)) == 32, 'Exactly32distinct training target originals')
    return selected


class Inputs:
    def __init__(self, protocol, codec, capture=None):
        self.protocol, self.codec, self.capture = protocol, codec, capture
        self.opened, self.original_words, self.accesses = {}, {}, []
        self.after_opened = {}
        self.bundle = None

    def load(self, request, bank_api, bundle_api):
        protocol, codec = self.protocol, self.codec
        bank = Path(request['bank_root'])
        need(bank.is_absolute() and bank.resolve() == bank and bank.is_dir(),
             'Canonical private original bank root')
        self.bank_root = bank
        for role in ('archive', 'audit_terminal', 'audit_control'):
            need(type(request[role]) is str and Path(request[role]).is_absolute(),
                 'Explicit original prerequisite paths')
        control_raw = self.take(request['audit_control'], 65536, protocol['prerequisite_audit']['control'])
        self.take(request['audit_terminal'], 1048576, protocol['prerequisite_audit']['terminal'])
        control = parse(control_raw)
        need(control['schema'] == 'first-proposal-audit-and-output-gate-control-v1'
             and control['passed'] is True and type(control['audit_exit_code']) is int
             and control['audit_exit_code'] == 0 and type(control['gate_exit_code']) is int
             and control['gate_exit_code'] == 0 and control['automatic_retry'] is False
             and control['original_science_reexecuted'] is False
             and control['archive'] == protocol['original_archive']
             and control['source_manifest']['sha256']
             == protocol['prerequisite_audit']['source_manifest_sha256'],
             'Exact prior complete a16 audit and real exit control; not rerun here')
        result_raw = self.take(bank / 'result.json', 262144, protocol['original_bank']['result'])
        expected = bank_api.expected_files(result_raw)
        need(len(expected) == 295
             and bundle_api.sha(bundle_api.canonical(expected))
             == protocol['original_bank']['whole_identity_sha256'],
             'Pinned prior whole-bank descriptor map, without opening its eval files')
        manifest_raw = self.take(bank / 'BANK_MANIFEST.json', 262144, protocol['original_bank']['manifest'])
        selected = select_training_targets(parse(manifest_raw), expected)
        self.targets, self.target_ids, self.target_descriptors = [], [], selected
        for packet in selected:
            decoded, digests = [], []
            for mode, descriptor in enumerate(packet['targets']):
                path = bank / descriptor['name']
                raw = self.take(path, 32768, {k: descriptor[k] for k in ('bytes', 'sha256')},
                                require_private=True)
                item = codec.decode(mode, raw)
                need(item[0] is True, 'Original clean training target decodes validly')
                decoded.append(item)
                digests.append(descriptor['sha256'])
                self.accesses.append({'context_index': packet['context_index'], 'split': 'train',
                                      'kind': 'target', 'modality': MODES[mode],
                                      'name': descriptor['name'], **identity(raw)})
            self.targets.append(tuple(decoded))
            self.target_ids.append(digests)
        need(len(self.accesses) == 32 and len(self.opened) == 36,
             'Only2audit originals,2bank metadata and32train targets opened')
        self.bundle = bundle_api.Bundle(request['archive'], protocol['original_archive']['sha256'])
        need(self.bundle.before[4] == protocol['original_archive']['bytes'], 'Original full ZIP length')
        self.bundle.complete_manifest()
        expected_trees = {prefix + '/tree_%02d.json' % index
                          for _label, prefix, _stem in CHECKPOINTS for index in range(8)}
        observed_trees = {name for name in self.bundle.files
                          if name.startswith('actual/') and '/tree_' in name and name.endswith('.json')}
        need(observed_trees == expected_trees, 'Exactly the five fixed eight-tree groups')
        self.archive_before = {'sha256': protocol['original_archive']['sha256'],
                               'bytes': self.bundle.before[4], 'members': len(self.bundle.files),
                               'all_member_CRC_SHA_verified': True}

    def take(self, path, cap, expected, require_private=False):
        path = Path(path)
        if require_private:
            info = path.lstat()
            need(info.st_uid == os.geteuid() and not info.st_mode & 0o077,
                 'Private original training target permissions')
        raw, observed = read_original(path, cap, expected)
        key = str(path)
        need(key not in self.opened, 'No repeated semantic input opening')
        self.opened[key] = observed
        self.original_words[key] = raw
        if self.capture is not None:
            self.capture('external_inputs/%02d.original.bin' % (len(self.opened) - 1), raw)
        return raw

    def postcheck(self):
        after = {}
        self.after_opened = after
        for index, (name, expected) in enumerate(self.opened.items()):
            raw, after[name] = read_original(name, max(expected['bytes'], 1048576))
            if raw != self.original_words[name] and self.capture is not None:
                self.capture('changed_external_inputs/%02d.original.bin' % index, raw)
            need(raw == self.original_words[name] and after[name] == expected,
                 'Every opened original target/prerequisite remains byte/stat identical')
        need(len(self.accesses) == 32 and all(row['split'] == 'train' for row in self.accesses),
             'Exact training target access boundary; no evaluation decode')
        need(not any(name.split('.')[0] in FORBIDDEN for name in sys.modules),
             'No neural, optimizer, solver or producer imports')
        need(self.bundle is not None, 'A complete original archive was admitted')
        self.bundle.close_checked()
        self.bundle = None
        return {'opened_originals': after, 'target_accesses': self.accesses,
                'new_train_target_files': 32, 'new_bank_metadata_files': 2,
                'target_decoding_for_offline_quality': True,
                'new_evaluation_files_opened': 0, 'new_evaluation_semantic_reads': 0,
                'new_damaged_input_files_opened': 0, 'new_embedding_files_opened': 0,
                'original295bank_verification_inherited_not_reexecuted': True,
                'all_opened_bytes_and_stats_unchanged': True}

    def close(self):
        if self.bundle is not None:
            self.bundle.close()
            self.bundle = None
