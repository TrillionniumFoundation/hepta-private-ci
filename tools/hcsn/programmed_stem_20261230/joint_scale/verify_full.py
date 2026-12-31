"""Fresh stdlib score cross-check over the retained 1B sweep records."""
from pathlib import Path
import sys,hashlib,json,struct
def digest(b):return hashlib.sha256(b).hexdigest()
if not __debug__:raise RuntimeError('assertions required')
D=Path(__file__).resolve().parent
a=p=Path(sys.argv[1])/'joint'
raw=(a/'project10.f32').read_bytes()
assert digest(raw)==json.loads((D/'HOST_PROJECT_10.json').read_bytes())['score']
v=json.loads((D/'FULL_10.json').read_bytes())
all_scores=bytearray();bits=bytearray()

for i in range(64):
 f='%02d.f32'%i
 n=(p/'sweep10'/f).read_bytes()
 assert digest(n)==(p/'sweep10'/f).with_suffix('.sha256').read_text().strip()
 old=raw[i*len(n):(i+1)*len(n)]
 x=struct.unpack('<71680f',n)
 b=struct.unpack('<71680f',old)
 off=max(abs(j-k) for j,k in zip(x,b))
 row=v['tags'][i]
 assert row['tag']==i and digest(n)==row['score'] and row['flips']==0
 assert row['low']==min(map(abs,x)) and row['high']==max(map(abs,x))
 assert abs(row['drift']-off)<1e-9,(i,row['drift'],off)
 if i<38:
    assert min(map(abs,x))>.9
    assert all((j>0)==(k>0) for j,k in zip(x,b))
    bits.extend(int(j>0) for j in x)
 else:assert max(map(abs,x))<.01
 all_scores+=n
assert digest(all_scores)==v['score'] and digest(bits)==v['decoded'] and bytes(bits)==(a/'read10.u8').read_bytes()
assert digest((p/'10'/'manifest.json').read_bytes())==v['manifest']
print(len(bits),digest(all_scores))
