root=D.parent
panels=[];keys=[];Hs=[];Zs=[];Ss=[];ti=[];xx=[]
for d,n,code in ((root,917,'fb368f3571ecc7c74938cdab2c102860c812ae1faf5ef7056c557ecafb2271c0'),(root/'merged',18,'6d6e168d66613f997f25a997df916dcac94b929e945fed8e8d3d1c07e90eb7ce')):
 meta=json.loads(gzip.decompress(pin(d/'panel1248.gz',cfg['panels'][str(n)])))
 assert meta['source']==sha(pin(d/'launch.py',code)) and meta['meta']['adapter']==sha(source)
 assert meta['inputs']==sha((d/'inputs.json').read_bytes()) and len(meta['rows'])==n
 seen=[]
 for nm,digest in meta['blocks']:
  with np.load(io.BytesIO(pin(d/nm,digest)))as q:
   seen.extend(q['ix']);Hs.extend(q['H']);Zs.extend(q['Z']);Ss.extend(q['S'])
 assert seen==[q['slot']for q in meta['rows']]
 keys.extend(seen);xx.extend(q['anchor_ms']for q in meta['rows']);ti.extend(q['z'][:7]for q in meta['rows'])
i=np.argsort(keys);ixs=np.array(keys)[i]
assert len(set(ixs))==935;states=torch.tensor(np.asarray(Hs)[i]);z0=np.asarray(ti)[i]
assert np.array_equal(rowfn(states,origin).numpy(),z0)

z=torch.tensor(np.asarray(Zs)[i]);s=torch.tensor(np.asarray(Ss)[i])
assert (F.gelu(s)-states[:,:,:4]).abs().max()<1.e-5
def forward(q):
 if torch.equal(q[p1+'A'],origin[p1+'A']) and torch.equal(q[p1+'B'],origin[p1+'B']):u=states
 else:u=torch.cat([F.gelu(s+(branch(q,z,p1)-branch(origin,z,p1))),states[...,4:]],dim=-1)
 return rowfn(u,q).numpy()
# The raw per-candidate trajectories stay on the device. Return only the norms,
# per-group summary and the candidate with the largest oscillation, for independent replay.
assert np.array_equal(forward(origin),z0)
sel=[slice(0,224),slice(224,453),slice(453,None)]
rec=[];witness=[];maxrange=-1.
for j,q in enumerate(pool):
 guard()
 sc=forward(q)
 row_only=dict(origin)
 for v in ('A','B'):row_only[p3+v]=q[p3+v]
 sc2=forward(row_only)
 alt=dict(origin)
 for v in ('A','B'):alt[p1+v]=q[p1+v]
 sc1=forward(alt)
 def describe(y):
  changes=np.ptp(y.astype(float)-z0,axis=1)
  return [[float(changes[b].max()),float(changes[b].mean()),int((y[b].argmax(1)!=z0[b].argmax(1)).sum())]for b in sel]
 rec.append([describe(x)for x in [sc,sc1,sc2]])
 if rec[-1][0][2][0]>maxrange:maxrange=rec[-1][0][2][0];witness=[j,sc,sc1,sc2]
assert max(max(v[0]for v in w0)for w0 in rec[-1])==0.
h=states[-482:].double().numpy()
diff=max(float(norm(h[:,a]-h[:,b],axis=1).max())for a in range(7)for b in range(a))
assert pin(cfg['latest']['path'],sha(source))==source
emit(dict(summary=rec,parent=z0.astype('<f4'),family=root,index=witness[0],witness=witness[1:],Fmax=diff))
