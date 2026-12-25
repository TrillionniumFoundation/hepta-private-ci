"""Narrow, hash-bound NPZ admission without NumPy or model imports."""
import ast
import hashlib
import io
import json
import struct
import zipfile
from fractions import Fraction as F
from model_contract import Context, FrozenHead, VISIBLE, MISSING, LOW, SPAN, dyadic_word

ARCHIVE_BYTES = 5214938
ARCHIVE_SHA = '2096a33ece884f222952b8052d838665e11b7407fc864491097551798598fa98'
INPUT_MEMBERS = {
    'results/emit3/originals.npz': (36320, 'e4ffaf828d58b7cc772a6c1a2e89e3e9aac3361ddc89b284330a68c3e930f78b'),
    'results/models/anchor/model.npz': (8678, 'd6ee3a87d6aa11bea80da06cae42859982646fcb5edb2a500e46cba920121bda'),
}
MANIFEST_NAME = 'results/FILE_MANIFEST.json'
MANIFEST_SHA = 'ddd7d70a89e72e3d4107a5641150aedea48be3a02188679c04972881788d9fed'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_bound_archive(path, preserve):
    raw = path.read_bytes()
    if len(raw) != ARCHIVE_BYTES or digest(raw) != ARCHIVE_SHA:
        raise ValueError('The exact frozen fit16 segment01 archive is required')
    selected = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or len(names) > 4096:
            raise ValueError('Original archive members must be unique and bounded')
        manifest_raw = archive.read(MANIFEST_NAME)
        if digest(manifest_raw) != MANIFEST_SHA:
            raise ValueError('Original phase manifest identity mismatch')
        manifest = json.loads(manifest_raw)['files']
        preserve('input/FILE_MANIFEST.original.json', manifest_raw)
        for name, (size, sha) in INPUT_MEMBERS.items():
            data = archive.read(name)
            record = manifest[name.removeprefix('results/')]
            if len(data) != size or digest(data) != sha or record != {'bytes': size, 'sha256': sha}:
                raise ValueError('Original fit-only member identity mismatch')
            preserve('input/'+name.rsplit('/', 1)[1].replace('originals', 'emit3_originals'), data)
            selected[name] = data
    return selected


def npy_payload(raw, shape, dtype):
    if raw[:6] != b'\x93NUMPY' or raw[6:8] not in (b'\x01\x00', b'\x02\x00'):
        raise ValueError('Only the declared NPY versions are admitted')
    width = 2 if raw[6] == 1 else 4
    if len(raw) < 8+width:
        raise ValueError('Truncated NPY header')
    header_size = int.from_bytes(raw[8:8+width], 'little')
    start = 8+width
    if not 1 <= header_size <= 65536 or start+header_size > len(raw):
        raise ValueError('NPY header exceeds its fixed limits')
    header = ast.literal_eval(raw[start:start+header_size].decode('latin1').strip())
    if header != {'descr': dtype, 'fortran_order': False, 'shape': shape}:
        raise ValueError('NPY shape, dtype or layout differs from the frozen contract')
    count = 1
    for length in shape:
        count *= length
    body = raw[start+header_size:]
    if len(body) != count*8:
        raise ValueError('NPY payload length mismatch')
    return body


def open_npz(raw):
    archive = zipfile.ZipFile(io.BytesIO(raw))
    names = archive.namelist()
    if len(names) != len(set(names)) or len(names) > 32:
        raise ValueError('NPZ member identities must be unique and bounded')
    if any(info.file_size > 128*1024 for info in archive.infolist()):
        raise ValueError('NPZ member exceeds fixed uncompressed bound')
    return archive


def f64(archive, name, shape):
    body = npy_payload(archive.read(name+'.npy'), shape, '<f8')
    return tuple(dyadic_word(word[0]) for word in struct.iter_unpack('<Q', body))


def matrix(flat, rows, columns):
    if len(flat) != rows*columns:
        raise ValueError('Matrix layout mismatch')
    return tuple(tuple(flat[i*columns:(i+1)*columns]) for i in range(rows))


def admit(contexts, head, expected_count):
    if type(contexts) is not tuple or len(contexts) != expected_count or not 1 <= expected_count <= 16:
        raise ValueError('The complete declared cohort is required before interval work')
    if type(head) is not FrozenHead:
        raise ValueError('Frozen output and actor weights are required')
    for value, shape in ((head.head_w, (8, 42)), (head.actor_w, (15, 3))):
        if type(value) is not tuple or len(value) != shape[0] or any(
            type(row) is not tuple or len(row) != shape[1] for row in value):
            raise ValueError('Frozen weight matrix shape mismatch')
        if any(type(x) is not F or abs(x) > 16 for row in value for x in row):
            raise ValueError('Frozen weights must be bounded exact rational words')
    for value, size in ((head.head_b, 42), (head.actor_b, 3)):
        if type(value) is not tuple or len(value) != size or any(type(x) is not F or abs(x) > 16 for x in value):
            raise ValueError('Frozen bias layout mismatch')
    for c in contexts:
        if type(c) is not Context:
            raise ValueError('A complete immutable context is required')
        for row, size in ((c.observed, 64), (c.boundary, 8), (c.encoded, 5), (c.alpha, 3)):
            if type(row) is not tuple or len(row) != size or any(type(x) is not F for x in row):
                raise ValueError('Exact context layout mismatch')
        if any(not 0 <= x <= 1 for x in c.observed) or any(c.observed[j] != 0 for j in MISSING):
            raise ValueError('Observed checkerboard input contract violated')
        if any(abs(x) > 1 for x in c.encoded):
            raise ValueError('Encoded input is outside its declared bounded range')
        if any(not LOW-F(1, 10**12) <= x <= LOW+SPAN+F(1, 10**12) for x in c.boundary):
            raise ValueError('Retained prefix is outside its declared boundary admission range')
        if any(x <= 0 for x in c.alpha) or sum(c.alpha) != 1 or type(c.raw_probability_sum) is not F or c.raw_probability_sum <= 0:
            raise ValueError('A positive normalized joint target law is required')
        if type(c.labels) is not tuple or len(c.labels) != 3 or any(type(x) is not int or not 0 <= x < 10 for x in c.labels):
            raise ValueError('Target labels must have the declared finite support')
        if type(c.targets) is not tuple or len(c.targets) != 3:
            raise ValueError('Complete correlated target support is required')
        for target in c.targets:
            if type(target) is not tuple or len(target) != 64 or any(type(x) is not F or not 0 <= x <= 1 for x in target):
                raise ValueError('Target image layout or range mismatch')
            if any(target[j] != c.observed[j] for j in VISIBLE):
                raise ValueError('Completion targets must agree on every observed pixel')


def decode_fit(selected):
    with open_npz(selected['results/emit3/originals.npz']) as archive:
        observed = matrix(f64(archive, 'observed', (16, 64)), 16, 64)
        encoded = matrix(f64(archive, 'encoded', (16, 5)), 16, 5)
        probability = matrix(f64(archive, 'target_probability', (16, 3)), 16, 3)
        target_flat = f64(archive, 'target_images', (16, 3, 64))
        labels_raw = npy_payload(archive.read('target_labels.npy'), (16, 3), '<i8')
        labels = matrix(tuple(v[0] for v in struct.iter_unpack('<q', labels_raw)), 16, 3)
        state_raw = npy_payload(archive.read('initial_state.npy'), (16, 400), '<f8')
        boundary = tuple(tuple(dyadic_word(struct.unpack_from('<Q', state_raw, 8*(400*i+j))[0])
                         for j in range(8)) for i in range(16))
    with open_npz(selected['results/models/anchor/model.npz']) as archive:
        head = FrozenHead(matrix(f64(archive, 'head_w', (8, 42)), 8, 42),
                          f64(archive, 'head_b', (42,)),
                          matrix(f64(archive, 'actor_w', (15, 3)), 15, 3),
                          f64(archive, 'actor_b', (3,)))
    contexts = []
    for i in range(16):
        total = sum(probability[i], F(0))
        if total <= 0:
            raise ValueError('Raw target weights have no positive total mass')
        targets = tuple(tuple(target_flat[(3*i+s)*64:(3*i+s+1)*64]) for s in range(3))
        contexts.append(Context(observed[i], boundary[i], encoded[i], labels[i], targets,
                                tuple(x/total for x in probability[i]), total))
    contexts = tuple(contexts)
    admit(contexts, head, 16)
    return contexts, head
