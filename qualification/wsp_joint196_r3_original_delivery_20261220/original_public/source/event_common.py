"""Identity, numerical profile and byte-preserving IO for a new v2 event."""
import ctypes
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys
from io import BytesIO

import numpy as np
import scipy
import scipy.optimize

from joint_curvature_compiler import canonical, write_json


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load_npz(path):
    with np.load(BytesIO(Path(path).read_bytes()), allow_pickle=False) as data:
        return {key: data[key].copy() for key in data.files}


def read_json(path):
    raw = Path(path).read_bytes()
    return json.loads(gzip.decompress(raw) if str(path).endswith('.gz') else raw)


def exact_input_root(root):
    return Path(root) / 'inputs/base'


def actual_profile(root):
    vendor = exact_input_root(root) / 'private/source/vendor'
    sys.path.insert(0, str(vendor))
    from original import numeric_profile
    profile = numeric_profile(np)
    if sys.platform != 'linux' or sys.float_info.radix != 2 or sys.float_info.mant_dig != 53:
        raise ValueError('Linux IEEE binary64 runtime required')
    library = ctypes.CDLL(None)
    fun = library.fegetround
    fun.argtypes, fun.restype = [], ctypes.c_int
    rounding = int(fun())
    if rounding != 0:
        raise ValueError('FE_TONEAREST required')
    profile.update(scipy=scipy.__version__, float_radix=sys.float_info.radix,
                   float_mant_dig=sys.float_info.mant_dig,
                   float_max_exp=sys.float_info.max_exp,
                   active_fegetround=rounding, fe_tonearest_linux_abi=0)
    return profile


def check_profile(root):
    value = actual_profile(root)
    if value != read_json(Path(root) / 'NUMERIC_PROFILE_FROZEN.json'):
        raise ValueError('new event numerical profile changed')
    return value


def check_files(root, manifest_name, relative_base=''):
    manifest = read_json(Path(root) / manifest_name)
    pins = []
    for item in manifest['files']:
        rel = Path(item['path'])
        if rel.is_absolute() or '..' in rel.parts:
            raise ValueError('invalid manifest path')
        raw = (Path(root) / relative_base / rel).read_bytes()
        if len(raw) != item['bytes'] or sha(raw) != item['sha256']:
            raise ValueError('identity mismatch: ' + str(rel))
        pins.append({'path': str(rel), 'bytes': len(raw), 'sha256': sha(raw)})
    return pins


def verify_event(root, protocol_sha):
    root = Path(root)
    raw = (root / 'PROTOCOL_FROZEN.json').read_bytes()
    if sha(raw) != protocol_sha:
        raise ValueError('protocol identity mismatch')
    protocol = json.loads(raw)
    if str(root.resolve()) != protocol['fixed_root']:
        raise ValueError('wrong new event root')
    for name, key in [('INPUT_MANIFEST.json', 'input_manifest_sha256'),
                      ('SOURCE_MANIFEST.json', 'source_manifest_sha256'),
                      ('COMPARISON_INPUTS_MANIFEST.json', 'comparison_manifest_sha256'),
                      ('NUMERIC_PROFILE_FROZEN.json', 'numeric_profile_sha256'),
                      ('EXPECTED_PRECHECK_SUMMARY.json', 'expected_precheck_sha256')]:
        if sha((root / name).read_bytes()) != protocol[key]:
            raise ValueError('frozen binding changed: ' + name)
    source = check_files(root, 'SOURCE_MANIFEST.json')
    inputs = check_files(root, 'INPUT_MANIFEST.json', 'inputs')
    comparison = check_files(root, 'COMPARISON_INPUTS_MANIFEST.json')
    profile = check_profile(root)
    return protocol, {'source': source, 'inputs': inputs,
                      'comparison': comparison, 'profile': profile}


def durable_json(path, value, compressed=False):
    receipt = write_json(path, value, compressed)
    with Path(path).open('rb') as handle:
        os.fsync(handle.fileno())
    if sha(Path(path).read_bytes()) != receipt['sha256']:
        raise ValueError('output readback mismatch')
    return receipt
