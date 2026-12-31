"""One ordinary ZIP byte stream, fourteen contiguous files; not a multi-disk ZIP."""
import hashlib
import io
import os
from pathlib import Path
import stat
import zipfile
from ng_io import PART, META, need, same, read, pin, parse, encode, inventory, Writer, relative

PARTS = 14
ZIP_CAP = PART * PARTS


class SplitSink:
    def __init__(self, writer):
        self.writer = writer
        self.pos = 0
        self.hasher = hashlib.sha256()
        self.names = ['ORIGINALS.part%02d' % i for i in range(PARTS)]
        for name in self.names:
            writer.append(name, b'')

    def tell(self):
        return self.pos

    def write(self, raw):
        raw = bytes(raw)
        need(self.pos + len(raw) <= ZIP_CAP, 'LOGICAL_ZIP_CAP')
        size = len(raw)
        while raw:
            index, offset = divmod(self.pos, PART)
            take = min(len(raw), PART - offset)
            block = raw[:take]
            self.writer.append(self.names[index], block)
            self.hasher.update(block)
            self.pos += take
            raw = raw[take:]
        return size

    def flush(self):
        for name in self.names:
            if name in self.writer.fds:
                os.fsync(self.writer.fds[name])


def parts_manifest(writer, sink, complete, members, error):
    writer.finish()
    rows, offset, h = [], 0, hashlib.sha256()
    for i, name in enumerate(sink.names):
        raw, t = read(writer.root / name, PART)
        rows.append({'index': i, 'name': name, 'offset': i * PART,
                     'pin': pin(raw), 'token': t})
        h.update(raw)
        offset += len(raw)
    need(all(r['pin']['bytes'] == min(PART, max(0, offset-i*PART)) for i, r in enumerate(rows)),
         'CONTIGUOUS_PHYSICAL_PREFIX')
    if complete:
        need(offset == sink.pos and h.hexdigest() == sink.hasher.hexdigest(), 'WHOLE_LOGICAL_SHA')
    return {'schema': 'ng.archive-parts.v1', 'complete': complete, 'single_disk_zip': True,
            'part_bytes': PART, 'part_count': PARTS, 'logical_cap': ZIP_CAP,
            'logical': {'bytes': offset, 'sha256': h.hexdigest()}, 'parts': rows,
            'members': members if complete else None, 'error': error,
            'third_complete_zip_file_created': False, 'root_actual_admission': None}


def close_archive(out):
    raw_root = out / 'raw'
    rows = inventory(raw_root)
    need(len(rows) <= 256 and sum(r['pin']['bytes'] for r in rows.values()) <= 40 << 20,
         'ALL_RAW_ORIGINALS_CAP')
    writer = Writer(out, ZIP_CAP, 256 << 10, names=16)
    sink = SplitSink(writer)
    complete, error = False, None
    try:
        with zipfile.ZipFile(sink, 'w', compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
            for name, row in sorted(rows.items()):
                relative(name)
                body, t = read(raw_root / name, PART)
                need(same(pin(body), row['pin']) and same(t, row['token']), 'ARCHIVE_SOURCE_UNCHANGED')
                info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = (stat.S_IFREG | 0o600) << 16
                archive.writestr(info, body)
        sink.flush()
        need(same(inventory(raw_root), rows), 'ARCHIVE_ALL_SOURCE_AFTER')
        complete = True
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc)[:4096]}
    manifest = parts_manifest(writer, sink, complete, rows, error)
    if complete:
        # Only a bounded in-memory view, never another complete archive file.
        try:
            whole = b''.join(read(out / r['name'], PART)[0] for r in manifest['parts'])
            with zipfile.ZipFile(io.BytesIO(whole)) as archive:
                infos = archive.infolist()
                need(len(infos) == len(rows) and [i.filename for i in infos] == sorted(rows)
                     and not archive.comment, 'COMPLETE_ZIP_NAMESPACE')
                for info in infos:
                    need(info.compress_type == zipfile.ZIP_STORED and not info.is_dir()
                         and not info.flag_bits & 1, 'STORED_FILE')
                    need(same(pin(archive.read(info)), rows[info.filename]['pin']), 'ALL_ZIP_CRC_SHA_EOF')
            need(whole[-22:-18] == b'PK\x05\x06' and whole[-2:] == b'\0\0', 'ZERO_COMMENT_EOCD_EOF')
        except BaseException as exc:
            manifest['complete'] = False
            manifest['members'] = None
            manifest['error'] = {'type': type(exc).__name__, 'message': str(exc)[:4096]}
    writer.json('ORIGINALS.manifest.json', manifest, closing=True)
    writer.finish()
    return manifest


def validate_package(raw, manifest_sha):
    need(len(raw) <= 1 << 20, 'SOURCE_ARCHIVE_CAP')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        names = [x.filename for x in infos]
        need(len(infos) <= 64 and len(names) == len(set(names)) and not archive.comment
             and sum(x.file_size for x in infos) <= 1 << 20, 'SOURCE_ZIP_SIZE_NAMESPACE')
        bodies = {}
        for info in infos:
            relative(info.filename)
            need(info.compress_type == zipfile.ZIP_STORED and not info.is_dir()
                 and not info.flag_bits & 1 and stat.S_ISREG(info.external_attr >> 16), 'SOURCE_ZIP_ENTRY')
            bodies[info.filename] = archive.read(info)
    mf_raw = bodies['SOURCE_MANIFEST.json']
    need(pin(mf_raw)['sha256'] == manifest_sha, 'SOURCE_ARCHIVE_MANIFEST')
    mf = parse(mf_raw)
    need(mf['schema'] == 'ng.finite.source.v1' and mf['actual'] is None
         and set(bodies) == set(mf['files']) | {'SOURCE_MANIFEST.json'}, 'SOURCE_ARCHIVE_ALL_MEMBERS')
    need(all(same(pin(bodies[n]), p) for n, p in mf['files'].items()), 'SOURCE_ARCHIVE_ALL_PINS')
    need(raw[-22:-18] == b'PK\x05\x06' and raw[-2:] == b'\0\0', 'SOURCE_ZIP_EOF')
    return bodies
