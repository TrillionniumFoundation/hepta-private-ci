from pathlib import Path as P
import json,sys,os,hashlib,gzip,shutil
os.umask(0o077);d=P.home()/'work/wsp-r16-8952ab745b2f';q=d/'merged'
q.mkdir(exist_ok=True);os.chdir(q);P('ticks').mkdir(exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
def save(p,b):
 if not p.exists():
  with p.open('xb')as f:f.write(b)
 assert p.read_bytes()==b
def raw(p,h):
 b=p.read_bytes();assert sha(b)==h;return b
for k,h in [('plan.json','0e004c146a8c1dce9ed06e47389658ec6e00ecdf09c40168cf983f32e50feb61'),('public_tick_contract.py','55917dd1a1f158b9ef927d70b0c9f1f9d8d7065eddba0cf01f2307df7ad7a24d'),('extract.py','ad0bf5b6849bf27cbaa842078a614417daf4299d48da87009c0c534cdf9fcba8'),('driver.py','73253662813962cb9244ab5133c25a56fc7c6793dd4c9b73b48d50bbadd57eb3')]:
 save(P(k),raw(d/k,h))
sys.path.insert(0,str(q));import driver as g
src={}
for work in [d,d/'supp',d/'repair']:
 for k,t,h in json.loads((work/'provenance.json').read_bytes()):
  if t=='failed':continue
  assert k not in src;src[k]=[k,t,h]
  save(P('ticks')/k,raw(work/'ticks'/k,h))
assert len(src)==312
save(P('provenance.json'),g.pack([src[k]for k in sorted(src)]))
orig=json.loads(raw(d/'inputs.json','033dfaf7a17fb5e44df85414625f1e342bfa307a82edad8c34354cdf621aaad3'))
print('sources',len(src),sum(s[1]=='fresh' for s in src.values()),flush=True)
a,_,_=g.build(False);b=g.pack(a)
assert len(a['days'])==312 and all('n'in x for x in a['files'].values())
y=[];extra=[];un=[]
for i,(n,o) in enumerate(zip(a['days'],orig['days'],strict=True)):
 for j,(s,u) in enumerate(zip(n['slots'],o['slots'],strict=True)):
  if s==u:
   if s:y.append(4*i+j)
  elif s:extra.append(4*i+j)
  else:un.append(4*i+j)
save(P('merged.json'),b)
save(P('extra.json'),g.pack(extra));save(P('same.json'),g.pack(y))
print('matched, new, invalidated',len(y),len(extra),len(un),sha(b),sha(g.pack(extra)),flush=True)
print('meta',sha(P('provenance.json').read_bytes()),sha(g.pack(y)))
