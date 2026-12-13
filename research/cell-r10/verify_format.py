"""Record the exact three text canonicalizations made on the R10 Git import."""
import hashlib
from pathlib import Path
P=Path(__file__).resolve().parent
for row in (P/'scale/inputs.before').read_text().splitlines():
    old,rel=row.split()
    v=(P/'scale'/rel).read_bytes()
    if rel in ['../transfer/native.py','../transfer/learn.py','../transfer/walk.c']:
        v+=b'\n'
    assert hashlib.sha256(v).hexdigest()==old,rel
print('R10 pre-import inputs reconstructed exactly')
for manifest in ['transfer/adapt.sha256','transfer/final.sha256']:
    for row in (P/manifest).read_text().splitlines():
        old,rel=row.split()
        v=(P/'transfer'/rel).read_bytes()
        if rel=='adapt.md':
            lines=v.splitlines(keepends=True)
            assert lines[3]==b'\n'
            lines[3]=b' \n'
            v=b''.join(lines)
        else:
            v+=b'\n'
        assert hashlib.sha256(v).hexdigest()==old,rel
print('R10 transfer freeze verified before whitespace normalization')
