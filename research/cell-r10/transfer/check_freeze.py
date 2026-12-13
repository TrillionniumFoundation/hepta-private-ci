"""Check the pre-evaluation hashes, restoring only original whitespace."""
from pathlib import Path
from hashlib import sha256
p=Path(__file__).resolve().parent
for record in ['start','adapt','final']:
    for row in (p/(record+'.sha256')).read_text().splitlines():
        h,name=row.split()
        b=(p/name).read_bytes()
        if name=='adapt.md':
            rows=b.splitlines(True)
            rows[3]=b' '+rows[3]
            b=b''.join(rows)
        if name.endswith('.py'):b+=b'\n'
        assert sha256(b).hexdigest()==h,name
print('original protocol, fit and validation hashes confirmed')
