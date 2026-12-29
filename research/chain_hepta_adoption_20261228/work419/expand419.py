"""Restore a self-contained SQLite fixture made from the four synthetic snapshots."""
from pathlib import Path
import base64,hashlib
p=Path(__file__).resolve().parent
b=base64.b64decode((p/'detached419.b64').read_text().strip(),validate=True)
if hashlib.sha256(b).hexdigest()!='08284a78ebf8ac523d40d0809241c8675e0df434f1f9e1313aa7a9fa49312d91':raise ValueError('receipt')
f=p/'detached419.db.gz'
if not f.exists():
    with f.open('xb')as fp:fp.write(b)
if f.read_bytes()!=b:raise ValueError('existing bytes')
