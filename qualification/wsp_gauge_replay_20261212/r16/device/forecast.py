# Append to the common checkpoint reader as explained in README.md.
def pick():
 def chk(p,h):return np.load(io.BytesIO(pin(D/p,h)))
 Arms=[]
 for name,h0 in [('surgery1','0498b7d98a1e75bce506dac9125c7cd6539e44ad68b67a237a0b924d1a09a336'),('surgery2','488843bce855ee23816affda3d16d8ba8e1386e8a1dc5a34b7f5bd748e5781ff'),('surgery3','d52cbc96562d84a622f476d84988fe6527049bc23bcb78bd61b728d95f5edfe9')]:
  q=chk(name+'.npz',h0)
  for z,readout,vec in zip(json.loads(str(q['meta'])),q['score'],q['column'],strict=True):
   if z['name']=='project' and z['rank']==144 and z['gap']==6 or z['name']=='Adam768'and z['rank']==144 or z['name']in ('signed0.001','quota0','quota14'):
    col=vec;p=dict(origin)
    p[p3+'A']=torch.from_numpy(((col-w['scorer.3.weight'].numpy().flatten().astype(float))/origin[p3+'B'].item())[None,:]).float()
    m=encode(p);assert sha(m)==z['new']
    with tempfile.TemporaryFile(dir=str(D))as f:
     f.write(m);f.flush();f.seek(0);buf=f.read();assert sha(buf)==z['new'];reopen=load(buf)
     score=rowfn(H,reopen).numpy()
     assert np.array_equal(score,readout)
     f.seek(0);f.write(source);f.flush();f.seek(0)
     assert f.read()==source
    Arms.append((z,readout,reopen))
 assert len(Arms)==10
 return Arms
a=pick();root=D.parent
panels=[];keys=[];Hs=[];ti=[];xx=[]
for d,n,code in ((root,917,'fb368f3571ecc7c74938cdab2c102860c812ae1faf5ef7056c557ecafb2271c0'),(root/'merged',18,'6d6e168d66613f997f25a997df916dcac94b929e945fed8e8d3d1c07e90eb7ce')):
 meta=json.loads(gzip.decompress(pin(d/'panel1248.gz',cfg['panels'][str(n)])))
 assert meta['source']==sha(pin(d/'launch.py',code)) and meta['meta']['adapter']==sha(source)
 assert meta['inputs']==sha((d/'inputs.json').read_bytes()) and len(meta['rows'])==n
 seen=[]
 for nm,digest in meta['blocks']:
  with np.load(io.BytesIO(pin(d/nm,digest)))as q:
   seen.extend(q['ix']);Hs.extend(q['H'])
 assert seen==[q['slot']for q in meta['rows']]
 keys.extend(seen);xx.extend(q['anchor_ms']for q in meta['rows']);ti.extend(q['z'][:7]for q in meta['rows'])
i=np.argsort(keys);ixs=np.array(keys)[i]
assert len(set(ixs))==935;states=torch.tensor(np.asarray(Hs)[i]);z0=np.asarray(ti)[i]
assert np.array_equal(rowfn(states,origin).numpy(),z0)
# Freeze the N-only and the retrospective full-data interventions separately.
res=[]
for z,_,p in a:
 raw=encode(p)
 assert z['new']==sha(raw)
 with tempfile.TemporaryFile(dir=str(D))as f:
  f.write(raw);f.flush();f.seek(0);loaded=load(f.read())
  try:scores=rowfn(states,loaded).numpy()
  finally:
   f.seek(0);f.write(source);f.flush();f.seek(0);assert f.read()==source
  res.append(scores)
assert np.array_equal(rowfn(states,origin).numpy(),z0)and pin(cfg['latest']['path'],sha(source))==source
out=dict(scores=np.array(res),meta=json.dumps([z for z,_,p in a]),ix=ixs,anchor=np.array(xx)[i],parent=z0.astype('<f4'))
buf=io.BytesIO();np.savez(buf,**out);save('fixed16.npz',buf.getvalue());emit(out)
