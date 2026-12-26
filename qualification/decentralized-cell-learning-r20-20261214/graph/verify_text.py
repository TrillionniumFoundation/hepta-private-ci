"""Read-only check of the UTF-8 transport copy. --binary emits verified bytes on stdout."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import sys
import zlib
import zipfile

HERE = Path(__file__).resolve().parent
EXPECTED = '5e0a51d895ca053483b8562cc25acc88401c95fb4e83b4de9f45ee4cac2cac09'
SIZE = 198088


def check(condition,description):
    if not condition:
        raise ValueError(description)


def recover(text):
    payload = ''.join(text.splitlines()).encode('ascii')
    compressed = base64.b64decode(payload,validate=True)
    check(base64.b64encode(compressed)==payload,'noncanonical Base64')
    d = zlib.decompressobj()
    raw = d.decompress(compressed,SIZE+1)
    check(d.eof and not d.unconsumed_tail and not d.unused_data,'compressed stream mismatch')
    check(len(raw)==SIZE and hashlib.sha256(raw).hexdigest()==EXPECTED,'archive identity')
    with zipfile.ZipFile(io.BytesIO(raw),'r') as z:
        check(z.namelist()==['chosen.npy','calls.npy'] and z.testzip() is None,'archive members')
    return raw


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--binary',action='store_true',help='send the verified archive to stdout')
    opt=p.parse_args()
    raw=recover((HERE/'decisions.npz.zlib.b64.txt').read_text(encoding='utf-8'))
    original=HERE/'decisions.npz'
    if original.exists():
        check(original.read_bytes()==raw,'existing decisions.npz differs')
    if opt.binary:
        sys.stdout.buffer.write(raw)
    else:
        print(json.dumps(dict(verified=True,bytes=len(raw),sha256=EXPECTED,
                              existing_archive_compared=original.exists()),sort_keys=True))


if __name__=='__main__':
    main()
