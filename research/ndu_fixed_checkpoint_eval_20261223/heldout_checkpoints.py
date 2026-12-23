"""Lossless fixed checkpoint reconstruction before any ML module import."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

INITIAL = dict(bytes=3308588, sha256='a20597953b27e4a501612dcc1d159ef64d82b5b0d37b9b352a14ff3d73bc134d')
HEAD8 = dict(bytes=3308588, sha256='90fab334794c9dbfae2b1eaf8d64fd97497cd14ca6c615a53686ac18d24b6654')
LAYOUTS = {
    'initial': dict(bytes=5415, sha256='eecac610ba76e3a4cc78f2f3b418c3cd126aeb2c310d1c387681488764aa9a53'),
    'head8': dict(bytes=5415, sha256='4fc62b34f96f6ebe23bb8e516ec91fd0d2e81177e056a0c987ed1a3e63a3e3d0')}
ARCHIVE = dict(bytes=47396463, sha256='e59ad0d05752501e9519f7cc1b23d8dc2a38e290ae55384a6bc1372bca22100f')
OFFSET, LENGTH, END = 57548, 1118464, 1176012
BLOCKS = ['base.head0_w', 'base.head0_b']
INPUT_NAMES = ('checkpoint-reconstruction.json', 'head8-head0-span.f32le',
               'head8.layout.json', 'initial.f32le', 'initial.layout.json',
               'natural-bank.zip')


def no_ml_imported():
    forbidden = ('torch','numpy','scipy','mpmath')
    if any(name == prefix or name.startswith(prefix+'.')
           for name in sys.modules for prefix in forbidden):
        raise ValueError('Complete checkpoint reconstruction must precede all ML/dependency imports')
    return True


def need(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def strict_json(raw):
    def unique(pairs):
        out = {}
        for k, v in pairs:
            need(k not in out, 'Duplicate JSON key')
            out[k] = v
        return out
    def invalid(_):
        raise ValueError('Nonfinite JSON')
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def read(path, cap):
    path = Path(path)
    need(path.is_absolute() and path.parent.resolve() == path.parent, 'Canonical input parent')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as f:
        before = os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 < before.st_size <= cap, 'Single-link bounded regular input')
        raw = f.read(cap+1)
        after = os.fstat(f.fileno())
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    need(len(raw) == before.st_size and all(getattr(before,k) == getattr(after,k)
         for k in fields), 'Input changed during read')
    return raw


def verify_layouts(initial_raw, head8_raw):
    need(identity(initial_raw) == LAYOUTS['initial'] and identity(head8_raw) == LAYOUTS['head8'],
         'Both complete original layout byte identities required')
    first, second = strict_json(initial_raw), strict_json(head8_raw)
    need(first['sha256'] == INITIAL['sha256'] and second['sha256'] == HEAD8['sha256'],
         'Layout full-checkpoint SHA binding')
    need({k:v for k,v in first.items() if k != 'sha256'} ==
         {k:v for k,v in second.items() if k != 'sha256'}, 'All non-SHA layout metadata equal')
    need(first['arm'] == 'phase_trainable' and first['parameters'] == 827147
         and first['active_parameters'] == 827147 and first['phase']['steps'] == 4
         and first['phase']['train_body'] is True, 'Original phase flags and complete layout')
    rows = first['layout']
    need(type(rows) is list and len(rows) == 19, 'All 19 parameter blocks')
    offset = 0
    for row in rows:
        need(type(row['offset']) is int and type(row['bytes']) is int
             and row['offset'] == offset and row['bytes'] > 0
             and row['requires_grad'] is True, 'Contiguous original parameter layout')
        offset += row['bytes']
    need(offset == INITIAL['bytes'], 'Complete layout byte extent')
    parts = [row for row in rows if row['name'] in BLOCKS]
    need([r['name'] for r in parts] == BLOCKS
         and parts[0]['offset'] == OFFSET
         and parts[0]['bytes'] == 1052672 and parts[0]['shape'] == [16448,16]
         and parts[1]['offset'] == 1110220
         and parts[1]['bytes'] == 65792 and parts[1]['shape'] == [16448]
         and parts[1]['offset']+parts[1]['bytes'] == END, 'Fixed full text-head span')
    return first, second


def reconstruct(initial_raw, head_span, initial_layout, head_layout):
    need(identity(initial_raw) == INITIAL and len(head_span) == LENGTH, 'Exact initial/span byte extent')
    layouts = verify_layouts(initial_layout, head_layout)
    result = initial_raw[:OFFSET] + head_span + initial_raw[END:]
    need(identity(result) == HEAD8, 'Reconstructed complete head8 identity failed')
    need(result[:OFFSET] == initial_raw[:OFFSET] and result[END:] == initial_raw[END:],
         'Non-head bytes differ after reconstruction')
    return result, layouts


def prepare(input_root, expected_rows, store):
    """Native expected_rows binds every private file, including descriptor SHA."""
    no_ml_imported()
    input_root = Path(input_root)
    need(type(expected_rows) is list and len(expected_rows) == 6, 'Six exact native input rows')
    expected = {}
    for row in expected_rows:
        need(type(row) is dict and set(row) == {'name','bytes','sha256'}
             and row['name'] not in expected and type(row['bytes']) is int,
             'Distinct exact private descriptors')
        expected[row['name']] = {k:row[k] for k in ('bytes','sha256')}
    need(tuple(sorted(expected)) == INPUT_NAMES, 'Frozen private-input namespace')
    raw = {}
    for name in INPUT_NAMES:
        if name == 'natural-bank.zip':
            continue
        cap = 16384 if name == 'checkpoint-reconstruction.json' else 4194304
        raw[name] = read(input_root/name, cap)
        need(identity(raw[name]) == expected[name], 'Native-bound private input changed: '+name)
    desc = strict_json(raw['checkpoint-reconstruction.json'])
    fields = {'schema','original_archive','initial','head8','layouts','span',
              'non_span_original_bytes_equal','all_layout_metadata_except_sha_equal'}
    need(type(desc) is dict and set(desc) == fields
         and desc['schema'] == 'lossless-initial-plus-fixed-head0-span-v1'
         and desc['original_archive'] == ARCHIVE
         and desc['initial'] == INITIAL and desc['head8'] == HEAD8
         and desc['layouts'] == LAYOUTS
         and desc['non_span_original_bytes_equal'] is True
         and desc['all_layout_metadata_except_sha_equal'] is True, 'Exact reconstruction description')
    span = dict(offset=OFFSET, bytes=LENGTH, end_exclusive=END, blocks=BLOCKS,
                sha256=hashlib.sha256(raw['head8-head0-span.f32le']).hexdigest())
    need(desc['span'] == span, 'Original head8 span identity')
    rebuilt, layouts = reconstruct(raw['initial.f32le'], raw['head8-head0-span.f32le'],
                                   raw['initial.layout.json'], raw['head8.layout.json'])
    items = {}
    for label, value, layout_raw in (
        ('initial', raw['initial.f32le'], raw['initial.layout.json']),
        ('head8', rebuilt, raw['head8.layout.json'])):
        items[label] = store.write('checkpoints/'+label+'.f32le', value, 4194304)
        store.write('checkpoints/'+label+'.layout.json', layout_raw, 16384)
    store.write('evidence/checkpoint-reconstruction.original.json',
                raw['checkpoint-reconstruction.json'], 16384)
    store.write('evidence/head8-head0-span.original.f32le',
                raw['head8-head0-span.f32le'], 4194304)
    proof = dict(schema='fixed-pair-complete-checkpoint-reconstruction-proof-v1',
        original_archive=ARCHIVE, private_input_identities={k:identity(v) for k,v in raw.items()},
        full_initial_identity=identity(raw['initial.f32le']), full_head8_identity=identity(rebuilt),
        span=span, complete_layout_identities=LAYOUTS,
        all_layout_metadata_except_sha_equal=True, non_span_reconstructed_bytes_equal=True,
        original_packer_non_span_comparison_claim=desc['non_span_original_bytes_equal'],
        full_expected_checkpoint_sha_is_admission=True,
        ML_imported_by_reconstruction=False, floating_parameter_values_decoded=False,
        ML_modules_absent_before_and_after=no_ml_imported())
    store.json('checkpoint_reconstruction.json', proof, 32768)
    return dict(items=items, layouts=dict(zip(('initial','head8'),layouts)), proof=proof)
