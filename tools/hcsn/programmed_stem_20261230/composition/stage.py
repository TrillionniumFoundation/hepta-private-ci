"""Stage only the eight local test files from a user-supplied SCAN working tree."""
from hashlib import sha1,sha256
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent


def stage(source):
    raw=(HERE/'SOURCE.json').read_bytes()
    if sha256(raw).hexdigest()!='b523badda332a5ec3bc6c0892b77018ff47dbae4dbbc48b2f71a13138f0ab6c3':
        raise ValueError('source pin mismatch')
    files=json.loads(raw)['files']
    for name,identity in files.items():
        body=(source/name).read_bytes()
        tag=sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest()
        if len(body)!=identity['bytes'] or tag!=identity['blob']:
            raise ValueError('unexpected test file: '+name)
        destination=HERE/'.cache'/name
        destination.parent.mkdir(parents=True,exist_ok=True)
        if not destination.exists():
            with destination.open('xb') as f:
                f.write(body)
        if destination.read_bytes()!=body:
            raise ValueError('cache contains different bytes: '+name)
        print(name,tag)


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('usage: stage.py PATH_TO_SCAN')
    stage(Path(sys.argv[1]))
