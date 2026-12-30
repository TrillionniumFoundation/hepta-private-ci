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
pins=json.load(sys.stdin)
allrows={};meta=[]
for f,cnt,src,inp in [(d,917,'fb368f3571ecc7c74938cdab2c102860c812ae1faf5ef7056c557ecafb2271c0','033dfaf7a17fb5e44df85414625f1e342bfa307a82edad8c34354cdf621aaad3'),(root,18,'6d6e168d66613f997f25a997df916dcac94b929e945fed8e8d3d1c07e90eb7ce','e6e592105f19764c316edfff50c2058f35cc6f7b2254bdb1e398c89d165b0c9a')]:
 b=pin(f/'panel1248.gz',pins[str(cnt)]);doc=json.loads(gzip.decompress(b))
 assert doc['inputs']==sha(pin(f/'inputs.json',inp)) and doc['source']==sha(pin(f/'launch.py',src))
 u=doc['meta'];assert u['base']=='9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204'and u['adapter']=='94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'
 assert len(doc['rows'])==len(doc['times'])==doc['count']==cnt
 seen=[]
 for n,h in doc['blocks']:
  with np.load(io.BytesIO(pin(f/n,h)))as chunk:
   seen.extend(chunk['ix'].tolist())
 assert seen==[q['slot']for q in doc['rows']]
 meta.append([cnt,sha(b),doc['inputs'],doc['source'],sum(doc['times']),float(np.median(doc['times'])),u['base'],u['adapter'],u['n_parameter'],doc['blocks']])
 for t in doc['rows']:
  i=t['slot'];assert i not in allrows and slots[i]['state']['anchor_ms']==t['anchor_ms'];allrows[i]=t
assert sorted(allrows)==ix.tolist()
z=np.array([allrows[i]['z']for i in ix],'<f4');assert z.shape==(935,9)and np.isfinite(z).all()
emit(dict(ix=ix,anchor=np.asarray([allrows[i]['anchor_ms']for i in ix]),z=z,meta=json.dumps(meta)))
