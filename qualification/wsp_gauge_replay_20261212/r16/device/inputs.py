from pathlib import Path as P
import json,os,hashlib,sys,base64,gzip,io
import numpy as np
from decimal import Decimal as dec
os.umask(0o077)
d=P.home()/'work/wsp-r16-8952ab745b2f'
root=d/'merged'
sha=lambda b:hashlib.sha256(b).hexdigest()
def pin(p,h):
 b=p.read_bytes();assert sha(b)==h;return b
def emit(x):
 b=io.BytesIO();np.savez(b,**x);a=b.getvalue()
 print('BUNDLE',sha(a),base64.b64encode(gzip.compress(a,mtime=0)).decode())
a=json.loads(pin(root/'merged.json','8158b1401ffff610e3fd720e4f2d442775a9b4f3d324b1f45f910e22f74bf21b'))
rec=json.loads(pin(root/'provenance.json','bc6afa38828174958090887ba528467abc5fe3d8d0749fe507de7e96de163f1b'))
provs={x[0]:x[1]=='fresh'for x in rec}
assert all(a['files'][k]['sha']==h for k,_,h in rec)
slots=[s for u in a['days']for s in u['slots']]
ix=np.array([i for i,x in enumerate(slots)if x is not None])
assert len(ix)==935 and len(slots)==1248
raw=np.array([[[t,int(dec(b)*100000),int(dec(c)*100000)]for t,b,c in slots[i]['state']['quotes']]for i in ix],dtype='<i4')
anc=np.array([slots[i]['state']['anchor_ms'] for i in ix],dtype='<i8')
f=np.array([provs["%s-%02d.bi5"%(u['day'],u['start_hour'])]for u in a['days']])
assert f.sum()==75
tick_deltas=np.diff(raw,axis=1)
assert np.max(abs(tick_deltas))<=32767
emit(dict(first=raw[:,0],delta=tick_deltas.astype('<i2'),anchor=anc,ix=ix,fresh=f,order=json.dumps([(u['day'],u['start_hour'],u['part'])for u in a['days']]),files=json.dumps(rec)))
