"""Reconstruct one stripped blank line from pre-run preparation code, verify all original hashes."""
from pathlib import Path
import hashlib
base=Path(__file__).resolve().parents[1]
for folder in ('blind','blind2','blind3'):
    p=base/folder
    for line in (p/'freeze.sha256').read_text().splitlines():
        digest,name=line.split()
        data=(p/name).read_bytes()
        if (folder,name)==('blind','prepare.py'):
            data+=b'\n'
        assert hashlib.sha256(data).hexdigest()==digest,(folder,name)
    print(folder,'frozen protocol OK')
