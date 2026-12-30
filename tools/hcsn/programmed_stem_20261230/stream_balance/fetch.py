"""Download the pinned public JSON blobs and verify object IDs. No repository credentials."""
from pathlib import Path
import json,sys,urllib.request,base64,hashlib
D=Path(__file__).resolve().parent
if __name__=='__main__':
    root=Path(sys.argv[1])
    root.mkdir(exist_ok=True)
    for oid in json.loads((D/'SOURCES.json').read_bytes()).values():
        file=root/oid
        if file.is_file():data=file.read_bytes()
        else:
            url='https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/'+oid
            with urllib.request.urlopen(url,timeout=45) as f: rec=json.load(f)
            if rec['sha']!=oid or rec['encoding']!='base64':raise ValueError('encoding')
            data=base64.b64decode(''.join(rec['content'].split()),validate=True)
        if hashlib.sha1(b'blob %d\0'%len(data)+data).hexdigest()!=oid:raise ValueError('mismatch')
        if not file.exists():
            with file.open('xb') as f:f.write(data)
        print(oid,len(data))
