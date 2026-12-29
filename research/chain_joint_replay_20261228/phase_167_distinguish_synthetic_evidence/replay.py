"""Read 20 text artifacts as inert data. Run the independent auditor only."""
from pathlib import Path
import base64,json,subprocess,sys,tempfile,zlib
p=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory()as tmp:
    w=Path(tmp)
    data=json.loads(zlib.decompress(base64.b64decode((p/'material.zb64').read_bytes(),validate=True)))
    if len(data)!=20:raise ValueError('files')
    for n,v in data.items():
        if n!=Path(n).name or n in ('','.','..'):raise ValueError('name')
        with (w/n).open('xb') as f:f.write(v.encode())
    raw=subprocess.check_output([sys.executable,'-IBO',str(p/'check.py'),str(w)],cwd=p)
    if raw!=(p/'verified.json').read_bytes():raise ValueError('independent replay')
    sys.stdout.buffer.write(raw)
