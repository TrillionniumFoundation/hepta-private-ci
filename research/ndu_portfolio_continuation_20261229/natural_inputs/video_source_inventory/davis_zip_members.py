"""Read explicit version-pinned ZIP members with bounded HTTP ranges and CRC."""
import hashlib
import json
from pathlib import Path
import signal
import struct
import time
import urllib.request
import zlib

URL = 'https://cgl.ethz.ch/Downloads/Data/Davis/DAVIS-data.zip'
ETAG = '"74b4f757-585a1da143ce4"'
OBJECT_BYTES = 1958016855
INVENTORY_SHA = '1ea68648bd1f40e9c75bb28ed34aaf5d14984c7e251722c0620d74b29e9a4838'
PRIVATE_ROOT = Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/private-inputs')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def inventory():
    raw = (PRIVATE_ROOT / 'davis-data-zip-directory-20261229-v1/MEMBER_INVENTORY.json').read_bytes()
    if sha(raw) != INVENTORY_SHA:
        raise ValueError('central-directory inventory changed')
    rows = json.loads(raw)
    if len(rows) != 14038 or len({x['name'] for x in rows}) != 14038:
        raise ValueError('inventory member count or uniqueness changed')
    return {row['name']: row for row in rows}


class RangeReader:
    def __init__(self, byte_cap, seconds):
        self.byte_cap, self.seconds = byte_cap, seconds
        self.started, self.received, self.requests = time.monotonic(), 0, []

    def get(self, start, count):
        remaining = self.seconds - (time.monotonic() - self.started)
        if remaining <= 0 or count <= 0 or self.received + count > self.byte_cap:
            raise ValueError('source transfer time or byte budget exhausted')
        if start < 0 or start + count > OBJECT_BYTES:
            raise ValueError('source range outside pinned object')
        record = dict(start=start, bytes_requested=count, bytes_received=0)
        self.requests.append(record)
        request = urllib.request.Request(URL, headers={
            'Range': f'bytes={start}-{start+count-1}', 'If-Range': ETAG, 'Accept-Encoding': 'identity'})
        with urllib.request.urlopen(request, timeout=min(20, remaining)) as response:
            record.update(status=response.status, etag=response.headers.get('ETag'),
                          content_range=response.headers.get('Content-Range'))
            if response.status != 206 or record['etag'] != ETAG or record['content_range'] != f'bytes {start}-{start+count-1}/{OBJECT_BYTES}':
                raise ValueError('exact range or immutable version mismatch; body not consumed')
            pieces = []
            while record['bytes_received'] < count:
                piece = response.read1(min(65536, count-record['bytes_received']))
                if not piece:
                    break
                pieces.append(piece)
                record['bytes_received'] += len(piece)
                self.received += len(piece)
        if record['bytes_received'] != count:
            raise EOFError('incomplete member range')
        raw = b''.join(pieces)
        record['sha256'] = sha(raw)
        return raw

    def member(self, row):
        header = self.get(row['local_header_offset'], 30)
        signature, version, flags, method, mtime, mdate, crc, csize, usize, nlen, elen = struct.unpack('<4s5H3I2H', header)
        if signature != b'PK\x03\x04' or flags != 0 or method not in (0, 8):
            raise ValueError('unsupported local member header')
        if (flags, method, crc, csize, usize) != tuple(row[k] for k in ('flags','compression_method','crc32','compressed_bytes','uncompressed_bytes')):
            raise ValueError('local and central member fields differ')
        if nlen > 4096 or elen > 65535 or usize > 64*1024*1024:
            raise ValueError('member exceeds declared size budget')
        rest = self.get(row['local_header_offset']+30, nlen+elen+csize)
        if rest[:nlen].decode('cp437') != row['name']:
            raise ValueError('member name mismatch')
        compressed = rest[nlen+elen:]
        if method == 8:
            decoder = zlib.decompressobj(-15)
            raw = decoder.decompress(compressed, usize+1)
            if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
                raise ValueError('member inflate extent mismatch')
        else:
            raw = compressed
        if len(raw) != usize or zlib.crc32(raw) & 0xffffffff != crc:
            raise ValueError('member size or CRC mismatch')
        return raw


def timeout(signum, frame):
    raise TimeoutError('absolute bounded member-source deadline')


def source_texts():
    out = PRIVATE_ROOT / 'davis-source-texts-20261229-v1'
    out.mkdir(parents=True, exist_ok=False)
    rows, reader = inventory(), RangeReader(64*1024, 120)
    targets = ['DAVIS/README.md', 'DAVIS/ImageSets/480p/train.txt', 'DAVIS/ImageSets/480p/val.txt']
    report = dict(schema='hepta.davis-source-text-members.v1', url=URL, etag=ETAG,
        inventory_sha256=INVENTORY_SHA, source_sha256=sha(Path(__file__).read_bytes()),
        cap_bytes=reader.byte_cap, cap_seconds=reader.seconds, completed=False,
        media_members_fetched=False, full_archive_downloaded=False, model_execution=False, members={})
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(reader.seconds)
    try:
        for name in targets:
            raw = reader.member(rows[name]); raw.decode('utf-8')
            destination = out / Path(name).name
            destination.write_bytes(raw)
            report['members'][name] = dict(bytes=len(raw), sha256=sha(raw), path=str(destination), crc32_verified=True)
        report['completed'] = True
    except Exception as error:
        report['error'] = type(error).__name__ + ': ' + str(error)
    finally:
        signal.alarm(0)
    report.update(network_bytes=reader.received, requests=reader.requests, elapsed_seconds=time.monotonic()-reader.started)
    path = out / 'TEXT_MEMBER_RECEIPT.json'; path.write_bytes(canonical(report))
    print(json.dumps(dict(path=str(path), sha256=sha(path.read_bytes()), report=report)), flush=True)


if __name__ == '__main__':
    source_texts()
