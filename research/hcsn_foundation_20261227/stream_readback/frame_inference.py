"""Local, opt-in HCSN forward over a preapproved one-shot frame stream.

All computations remain tentative up to final EOF and flat digest comparison.
The host supplies the authoritative manifest, layout and byte limit for one
immutable snapshot and remains responsible for request and version approvals.
"""
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path

import numpy as np

from event_rows import forward, require
from export_index import project
from tools.hcsn.direct_stem_20261227 import program
from tools.hcsn.foundation_20261227.artifacts import read_manifest, verify_checkpoint


@dataclass(frozen=True)
class Pins:
    manifest: str
    index: str
    flat: str
    physical_bytes: int

    def __post_init__(self):
        for value in (self.manifest, self.index, self.flat):
            require(type(value) is str and len(value) == 64 and
                    all(c in '0123456789abcdef' for c in value), 'digest')
        require(type(self.physical_bytes) is int and 0 < self.physical_bytes <= 5 << 30,
                'supported physical extent')


def inventory(root, pins):
    """Check the fixed direct-stem profile and its published frame projection."""
    root = Path(root)
    manifest = read_manifest(root)
    count = manifest['counts']
    require(count['physical_bytes'] == pins.physical_bytes and count['buffer_scalars'] == 0,
            'byte limit or buffers')
    with (root/'manifest.json').open('rb') as handle:
        raw = handle.read((32 << 20)+1)
    require(len(raw) <= 32 << 20 and sha256(raw).hexdigest() == pins.manifest, 'manifest')
    require(read_manifest(root) == manifest, 'immutable manifest')
    require(sha256(project(manifest, bytes.fromhex(pins.manifest))).hexdigest() == pins.index,
            'projection')
    program.check_upstream_source()
    meta = manifest['metadata']
    config = program.config_for(meta['preset'])
    require(set(meta) == program.METADATA_KEYS and meta['config'] == asdict(config)
            and meta['schema'] == program.SCHEMA and meta['source'] == program.UPSTREAM
            and meta['compiler_source_sha256'] == program.compiler_source_hash()
            and meta['construction'] == program.construction_contract()
            and meta['ideal_bounds'] == program.ideal_bounds(config)
            and meta['typed_contract'] == program.head_contract()
            and meta['interpretation'] == program.INTERPRETATION, 'event profile')
    bounds = meta['assigned_f32_rownorm_bound_before_execution_roundoff']
    require(set(bounds) == {'input_max_row_l1','out_max_row_l1','hidden_abs'}
            and all(type(x) in (float, int) and 0 <= x < float('inf') for x in bounds.values())
            and bounds['hidden_abs'] < 8
            and bounds['hidden_abs'] == bounds['input_max_row_l1'] +
            3.75 * config.layers**.5 * bounds['out_max_row_l1'], 'declared bound')
    for t, spec in zip(manifest['tensors'], program.tensor_specs(config), strict=True):
        require((t['name'], t['shape'], t['numel'], t['category'], t['owner'], t['assignment'])
                == (spec.name, list(spec.shape), spec.numel, spec.category, spec.owner,
                    spec.assignment), 'direct tensor order')
        require(all(c['file_bytes'] == 128 + 4*c['count'] for c in t['chunks']),
                'flat NPY frame extent')
    return manifest, raw, config


def _fill(stream, buf):
    dest = memoryview(buf).cast('B')
    while dest:
        n = stream.readinto(dest)
        require(type(n) is int and 0 < n <= len(dest), 'incomplete frame')
        dest = dest[n:]


def consume(stream, root, pins, inputs, *, state=None, mirror=None):
    """Read one ordered NPY sequence. An optional fresh private mirror is for parity tests.

    The caller must discard the entire private mirror on any failure. No data
    is published, no checkpoint is selected and no request is authorized here.
    """
    manifest, raw, config = inventory(root, pins)
    require(inputs.shape[0] * inputs.shape[1] <= 4096, 'research input budget')
    if mirror is not None:
        mirror = Path(mirror)
        mirror.mkdir(mode=0o700)
    rows = iter(manifest['tensors'])
    flat = sha256()
    frame_count = byte_count = scalar_count = nonzero = 0

    def read(name, shape):
        nonlocal frame_count, byte_count, scalar_count, nonzero
        t = next(rows)
        require(t['name'] == name and tuple(t['shape']) == shape, 'read order')
        data = np.empty(t['numel'], dtype='<f4')
        tensor_hash = sha256()
        for c in t['chunks']:
            count, start = c['count'], c['offset']
            header = bytearray(128)
            _fill(stream, header)
            body = ("{'descr': '<f4', 'fortran_order': False, 'shape': (%s,), }" % count).encode()
            require(header == b'\x93NUMPY\x01\x00v\x00'+body.ljust(117, b' ')+b'\n', 'NPY v1 header')
            piece = data[start:start+count]
            _fill(stream, piece)
            view = memoryview(piece).cast('B')
            check = sha256(header)
            check.update(view)
            require(check.hexdigest() == c['sha256'], 'frame bytes')
            require(np.isfinite(piece).all() and np.count_nonzero(piece) == c['nonzero'],
                    'frame scalar counts')
            if mirror is not None:
                with (mirror/c['file']).open('xb') as dest:
                    dest.write(header)
                    dest.write(view)
            tensor_hash.update(view)
            flat.update(view)
            frame_count += 1
            byte_count += 128 + len(view)
            scalar_count += count
            nonzero += c['nonzero']
        require(tensor_hash.hexdigest() == t['payload_sha256'], 'tensor digest')
        return data.reshape(shape)

    out = forward(config, read, inputs, state)
    require(next(rows, None) is None and stream.read(1) == b'', 'end of stream')
    counts = manifest['counts']
    require(flat.hexdigest() == pins.flat and byte_count == pins.physical_bytes
            and counts['parameter_scalars'] == scalar_count
            and counts['nonzero_parameter_scalars'] == nonzero
            and counts['chunks'] == frame_count, 'final receipt')
    if mirror is not None:
        with (mirror/'manifest.json').open('xb') as f:
            f.write(raw)
        require(verify_checkpoint(mirror) == manifest, 'mirror')
    obs = [len(manifest['tensors']), frame_count, len({t['owner'] for t in manifest['tensors']}),
           byte_count, scalar_count, 0, nonzero, 0]
    return out, obs
