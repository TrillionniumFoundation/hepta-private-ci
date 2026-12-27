"""Bounded exact-byte IO and source interfaces. No entropy or model call at import."""
from pathlib import Path, PurePosixPath
from fractions import Fraction
import ast
import base64
import copy
import gzip
import hashlib
import io
import json
import math
import os
import stat
import struct
import sys
import types
import zipfile
import zlib

MODELS = ('e6', 'rn32', 'adam')
LAWS = ('own', 'independent')
DOMAINS = ('iid', 'ood')
MAX_LAW_STATES = 65536
MAX_WORLD_STATES = 5461
MAX_BITS = 16384
FRAME = struct.Struct('<4sHQQ32s')


def need(value, message):
    if not value:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'),
                      allow_nan=False).encode()


def token(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def bounded_read(path, limit, expected=None):
    fd = os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= limit, 'bounded ordinary single-link file')
        chunks, remaining = [], before.st_size
        while remaining:
            b = os.read(fd, min(65536, remaining))
            need(bool(b), 'complete fixed input')
            chunks.append(b)
            remaining -= len(b)
        need(not os.read(fd, 1) and token(before) == token(os.fstat(fd)), 'stable file')
        raw = b''.join(chunks)
        if expected is not None:
            need(pin(raw) == expected, 'exact fixed file identity: '+str(path))
        return raw, token(before)
    finally:
        os.close(fd)


def decompress(raw, cap, wbits=zlib.MAX_WBITS):
    decoder = zlib.decompressobj(wbits)
    out = decoder.decompress(raw, cap+1)
    need(len(out) <= cap and not decoder.unconsumed_tail, 'bounded decompressed prefix')
    out += decoder.flush(cap+1-len(out))
    need(len(out) <= cap and decoder.eof and not decoder.unused_data, 'one complete bounded stream')
    return out


def json_gzip(raw):
    return json.loads(decompress(raw, 4 << 20, 16+zlib.MAX_WBITS))


class Inputs:
    def __init__(self, root, spec):
        self.root, self.spec, self.reads = Path(root), spec, {}
        need(len(spec) <= 16 and sum(x['bytes'] for x in spec.values()) <= 8 << 20,
             'unchanged official private input limits')
        for role, item in spec.items():
            need(set(item) == {'name', 'bytes', 'sha256'} and item['name'] == Path(item['name']).name,
                 'one declared private basename')
            need(0 <= item['bytes'] <= 4 << 20, 'private member extent')
            if item['bytes'] == 0:
                need(role in {*(f'G_graph_{i:02d}' for i in range(4)),
                              *(f'E_projection_{i:02d}' for i in range(3))}
                     and item['sha256'] == pin(b'')['sha256'],
                     'only actually frozen empty upstream frame parts are virtual zero bytes')

    def read(self, role):
        item = self.spec[role]
        if item['bytes'] == 0:
            # Official private manifests require positive-size members. Empty
            # upstream parts have exactly one possible byte string; their real
            # collected identities remain in the frozen index and upstream map.
            self.reads[role] = {'file':item['name'], 'pin':pin(b''), 'virtual_empty':True}
            return b''
        raw, observed = bounded_read(self.root/item['name'], 4 << 20,
                                    {k: item[k] for k in ('bytes', 'sha256')})
        self.reads[role] = {'file': item['name'], 'pin': pin(raw), 'stat': list(observed)}
        return raw

    def check_unchanged(self, budget):
        for ordinal, role in enumerate(sorted(self.reads)):
            budget('final_input_readback', ordinal)
            item = self.spec[role]
            if item['bytes'] == 0:
                need(self.reads[role].get('virtual_empty') and self.reads[role]['pin'] == pin(b''),
                     'unchanged canonical empty upstream bytes')
                continue
            raw, observed = bounded_read(self.root/item['name'], 4 << 20,
                                        {k: item[k] for k in ('bytes', 'sha256')})
            need(list(observed) == self.reads[role]['stat'], 'same input inode at completion')


class Outputs:
    def __init__(self, root, budget, declared_names, maximum=(32 << 20)-(2 << 20)):
        self.root, self.budget, self.maximum = Path(root), budget, maximum
        self.total, self.files, self.reserved, self.claimed = 0, {}, {}, set()
        need(len(declared_names) <= 30 and len(set(declared_names)) == len(declared_names),
             'official two receipts reserved within32 artifacts')
        # Exact empty placeholders retain ordinary collectability after a failed
        # prefix. A claimed path is never reopened for another write.
        for name in declared_names:
            need(name == Path(name).name, 'declared output basename')
            fd = os.open(str(self.root/name), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            try:
                os.fsync(fd)
                self.reserved[name] = token(os.fstat(fd))
            finally:
                os.close(fd)

    def claim(self, name):
        need(name in self.reserved and name not in self.claimed, 'one declared output claim')
        fd = os.open(str(self.root/name), os.O_WRONLY | os.O_NOFOLLOW)
        try:
            info = os.fstat(fd)
            need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
                 token(info) == self.reserved[name] and info.st_size == 0, 'same untouched reserved inode')
        except BaseException:
            os.close(fd)
            raise
        self.claimed.add(name)
        return fd

    def put(self, name, raw, limit=4 << 20):
        need(name == Path(name).name and name not in self.files, 'create-only output basename')
        need(type(raw) is bytes and len(raw) <= limit, 'single artifact cap')
        need(self.total+len(raw) <= self.maximum, 'self-imposed aggregate artifact cap')
        fd = self.claim(name)
        try:
            view = memoryview(raw)
            while view:
                n = os.write(fd, view[:65536])
                need(n > 0, 'complete output write')
                view = view[n:]
            os.fsync(fd)
        finally:
            os.close(fd)
        observed, _ = bounded_read(self.root/name, limit, pin(raw))
        need(observed == raw, 'full artifact readback')
        self.total += len(raw)
        self.files[name] = pin(raw)
        return dict(name=name, **pin(raw))

    def json(self, name, value, limit=4 << 20):
        return self.put(name, canonical(value)+b'\n', limit)

    def readback_all(self, budget):
        records, total = {}, 0
        for ordinal, name in enumerate(sorted(self.reserved)):
            budget('whole_declared_artifact_readback', ordinal)
            raw, now = bounded_read(self.root/name, 4 << 20)
            need(now[:2] == self.reserved[name][:2], 'same exclusive owned output inode')
            total += len(raw)
            records[name] = pin(raw)
            if name in self.files:
                need(records[name] == self.files[name], 'completed output byte identity')
        need(total <= self.maximum, 'self-imposed artifact aggregate with2MiB official reserve')
        self.total = total
        return records


class FrameSink:
    """Lossless compressed frames across a fixed, predeclared artifact set.

    Every completed frame is fsynced; the fixed files retain any failed prefix.
    A final index is written only after complete byte readback. Compression is
    bounded by the same science CPU/wall gates; no truncation or frame dropping.
    """
    def __init__(self, outputs, prefix, parts, part_bytes, frame_cap=16 << 20):
        self.out, self.prefix, self.count, self.part_bytes = outputs, prefix, parts, part_bytes
        self.frame_cap, self.records, self.bytes = frame_cap, [], 0
        self.paths = [outputs.root/('%s_PART_%02d.bin' % (prefix, i)) for i in range(parts)]
        self.fds = []
        try:
            for p in self.paths:
                self.fds.append(outputs.claim(p.name))
        except BaseException:
            for fd in self.fds:
                os.close(fd)
            raise
        self.used = [0]*parts
        self.closed = False

    def add(self, name, raw):
        self.out.budget('before_frame', len(self.records))
        need(not self.closed and name not in {x['name'] for x in self.records}, 'unique open frame')
        name_raw = name.encode('utf-8')
        need(0 < len(name_raw) <= 256 and type(raw) is bytes and len(raw) <= self.frame_cap,
             'bounded frame name and complete body')
        compressed = zlib.compress(raw, 6)
        body = FRAME.pack(b'GVF1', len(name_raw), len(raw), len(compressed),
                          hashlib.sha256(raw).digest())+name_raw+compressed
        need(self.bytes+len(body) <= self.count*self.part_bytes, 'fixed part extent; no omission')
        need(self.out.total+len(body) <= self.out.maximum, 'aggregate output reservation')
        start, view = self.bytes, memoryview(body)
        touched = set()
        while view:
            i = self.bytes//self.part_bytes
            amount = min(len(view), self.part_bytes-self.used[i], 65536)
            n = os.write(self.fds[i], view[:amount])
            need(n > 0, 'complete frame write')
            self.used[i] += n
            self.bytes += n
            self.out.total += n
            view = view[n:]
            touched.add(i)
        for i in touched:
            os.fsync(self.fds[i])
        self.records.append({'name': name, 'offset': start, 'extent': len(body),
                             'raw': pin(raw), 'compressed': pin(compressed)})
        self.out.budget('after_frame', len(self.records))

    def json(self, name, value):
        self.add(name, canonical(value))

    def finish(self):
        need(not self.closed, 'one sink finalization')
        for fd in self.fds:
            os.fsync(fd)
            os.close(fd)
        self.closed = True
        parts, aggregate = [], hashlib.sha256()
        for i, path in enumerate(self.paths):
            self.out.budget('part_readback', i)
            raw, _ = bounded_read(path, self.part_bytes)
            need(len(raw) == self.used[i], 'complete part prefix')
            aggregate.update(raw)
            self.out.files[path.name] = pin(raw)
            parts.append({'name': path.name, **pin(raw)})
        need(self.out.total <= self.out.maximum, 'all parts included in aggregate cap')
        index = {'schema': 'fresh64-lossless-frames-v1', 'prefix': self.prefix,
                 'parts': parts, 'part_bytes_cap': self.part_bytes, 'bytes': self.bytes,
                 'sha256': aggregate.hexdigest(), 'frames': self.records,
                 'all_part_bytes_read_back': True}
        receipt = self.out.json(self.prefix+'_INDEX.json', index, 256 << 10)
        self.out.budget('index_readback_finished', len(self.records))
        return index, receipt

    def close_prefix(self):
        if not self.closed:
            for fd in self.fds:
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
            self.closed = True


def read_frames(inputs, index_role, part_roles, budget, frame_cap=16 << 20):
    index = json.loads(inputs.read(index_role))
    need(index['schema'] == 'fresh64-lossless-frames-v1' and index['all_part_bytes_read_back'],
         'completed original frame index')
    need(len(index['parts']) == len(part_roles), 'complete declared part list')
    chunks = []
    for role, item in zip(part_roles, index['parts']):
        raw = inputs.read(role)
        need(pin(raw) == {k: item[k] for k in ('bytes', 'sha256')}
             and inputs.spec[role]['name'] == item['name'], 'each original part binding')
        chunks.append(raw)
    stream = b''.join(chunks)
    need(len(stream) == index['bytes'] and hashlib.sha256(stream).hexdigest() == index['sha256'],
         'whole frame stream binding')
    offset, names = 0, set()
    for ordinal, row in enumerate(index['frames']):
        budget('frame_decode', ordinal)
        need(row['offset'] == offset and offset+FRAME.size <= len(stream), 'exact frame boundary')
        magic, nname, raw_size, compressed_size, sha = FRAME.unpack_from(stream, offset)
        need(magic == b'GVF1' and 0 < nname <= 256 and raw_size <= frame_cap,
             'bounded complete frame header')
        end = offset+FRAME.size+nname+compressed_size
        need(end <= len(stream) and row['extent'] == end-offset, 'frame extent')
        name = stream[offset+FRAME.size:offset+FRAME.size+nname].decode('utf-8', 'strict')
        need(name == row['name'] and name not in names, 'frame identity/order')
        names.add(name)
        compressed = stream[offset+FRAME.size+nname:end]
        need(pin(compressed) == row['compressed'], 'compressed original bytes')
        raw = decompress(compressed, raw_size)
        need(len(raw) == raw_size and hashlib.sha256(raw).digest() == sha
             and pin(raw) == row['raw'], 'lossless original frame bytes')
        offset = end
        yield name, raw
    need(offset == len(stream), 'no unindexed trailing bytes')


def sources(inputs, cfg, work, budget):
    """Extract exact source assets; no arbitrary ZIP member import or traversal."""
    raw = inputs.read('original_sources')
    root = Path(work)/'original_source_closure'
    root.mkdir(mode=0o700, exist_ok=False)
    expected = cfg['original_source_members']
    total = 0
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        need(len(archive.infolist()) == len(expected)
             and set(archive.namelist()) == set(expected), 'complete fixed original source ZIP')
        for ordinal, name in enumerate(sorted(expected)):
            budget('original_source_extract', ordinal)
            part = PurePosixPath(name)
            need(not part.is_absolute() and all(x not in ('', '.', '..') for x in part.parts),
                 'fixed relative source member')
            info = archive.getinfo(name)
            need(not info.is_dir() and info.file_size == expected[name]['bytes'] <= 2 << 20,
                 'source member extent')
            b = archive.read(info)
            total += len(b)
            need(total <= 1 << 20 and pin(b) == expected[name], 'source bytes match frozen pins')
            p = root/name
            p.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with p.open('xb') as f:
                f.write(b)
                f.flush()
                os.fsync(f.fileno())
            need(bounded_read(p, 2 << 20, expected[name])[0] == b, 'source complete readback')
    return root


def interfaces(np, source_root, interface_source):
    module = types.ModuleType('frozen_fresh_interfaces_v100')
    module.__file__ = str(Path(source_root)/'fresh_interfaces_4304.py')
    exec(compile(interface_source, module.__file__, 'exec'), module.__dict__)
    # Only this source-bound loader is used; old hardcoded history/samplers are never called.
    return module.load_interfaces(np, root=source_root)


def unpack_models(inputs, np, cfg):
    result = {}
    for name in MODELS:
        raw = inputs.read('model_'+name)
        need(pin(raw) == cfg['model_pins'][name], 'three frozen endpoint identities')
        artifact = json_gzip(raw)
        need(artifact['family'] == 'renewal' and artifact['n_grid'] == 31
             and artifact['head_dimensions'] == [85, 48, 4], 'original renewal family/layout')
        n = artifact['network']
        need(set(n) == {'w1', 'b1', 'w2', 'b2'}, 'network schema')
        for key, shape in (('w1', (48, 85)), ('b1', (48,)), ('w2', (4, 48)), ('b2', (4,))):
            a = np.asarray(n[key], dtype='<f8')
            need(a.shape == shape and np.isfinite(a).all(), 'finite original tensor')
        result[name] = artifact
    a, b = result['e6'], result['rn32']
    need(canonical({k: v for k, v in a.items() if k != 'network'}) ==
         canonical({k: v for k, v in b.items() if k != 'network'}), 'all nonnetwork parent fields protected')
    for key in ('w1', 'b1'):
        need(np.asarray(a['network'][key], dtype='<f8').tobytes() ==
             np.asarray(b['network'][key], dtype='<f8').tobytes(), 'body original words protected')
    need(np.asarray(a['network']['w2'][3], dtype='<f8').tobytes() ==
         np.asarray(b['network']['w2'][3], dtype='<f8').tobytes()
         and struct.pack('<d', a['network']['b2'][3]) == struct.pack('<d', b['network']['b2'][3]),
         'Belief49 original words protected')
    return result


def f64bytes(values, count):
    need(len(values) == count and all(math.isfinite(float(x)) for x in values), 'complete finite returned words')
    return struct.pack('<'+'d'*count, *values)


def first_legal(q, mask):
    need(len(q) == len(mask) == 6 and any(mask) and all(type(x) is bool for x in mask), 'full legal axis')
    winner = None
    for a, legal in enumerate(mask):
        if legal and (winner is None or q[a] > q[winner]):
            winner = a
    return winner


def frac(value):
    need(type(value) in (float, int) and math.isfinite(value), 'finite saved binary64 word')
    f = float(value)
    need(type(value) is not int or int(f) == value, 'exact integer to F64')
    return bounded(Fraction(f))


def dependency(inputs, cfg, stage):
    raw = inputs.read('prior_'+stage+'_result')
    final_raw = inputs.read('prior_'+stage+'_finalization')
    final, result = json.loads(final_raw), json.loads(raw)
    need(result['schema'] == 'fresh64-stage-result-v1' and result['stage'] == stage
         and result['completed'] and result['eligible_for_next_stage'], 'complete prior stage')
    need(final['schema'] == 'fresh64-stage-finalization-v1' and final['completed']
         and final['stage'] == stage and final['result']['bytes'] == len(raw)
         and final['result']['sha256'] == pin(raw)['sha256'], 'prior finalization binds full RESULT')
    frozen = cfg['upstream'][stage]
    need(pin(raw) == frozen['result'] and pin(final_raw) == frozen['finalization']
         and frozen['authority_exit_code'] == 0 and frozen['collected'] is True
         and frozen['released'] is True, 'frozen actually observed control closure')
    need(result['protocol_sha256'] == frozen['protocol_sha256']
         and result['cloud_sha256'] == frozen['cloud_sha256'], 'upstream source/contract identity')
    return result


def bounded(value):
    need(type(value) is Fraction and abs(value.numerator).bit_length() <= MAX_BITS
         and value.denominator.bit_length() <= MAX_BITS, 'finite exact rational bit budget')
    return value
