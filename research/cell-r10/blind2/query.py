from pathlib import Path
from collections import Counter
import hashlib,sys
d=Path(__file__).resolve().parent
key=sys.argv[1];assert key in ['auto','hia','audit']
ids=(d/(key+'.ids')).read_bytes()
v=list(map(int,ids.split()))
if key!='audit':
    assert len(set(v))==len(v)==32
    assert Counter((i-1)//12 for i in v)=={k:4 for k in range(8)}
else:assert v==list(range(1,97))
with (d/(key+'.locked')).open('x')as f:f.write(hashlib.sha256(ids).hexdigest())
lines=(d/'raw1').read_text().splitlines()
assert len(lines)==96
(d/(key+'.cards')).write_text(''.join(lines[i-1]+'\n'for i in sorted(v)))
print(hashlib.sha256(ids).hexdigest())
