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

# Dyadic enclosure using integer sums and a triangle inequality.
f=states[-482:].double().numpy()
assert np.isfinite(f).all()and abs(f).max()<512
scale=2**20
x=np.rint(scale*f).astype('<i8')
# Each coordinate differs by at most 1/(2*scale). Integer arithmetic
# only after quantization. Check the maximal individual difference before squaring.
mx=0
for i in range(7):
 for j in range(i):
  t=x[:,i]-x[:,j]
  assert int(abs(t).max())**2*768<2**63
  mx=max(mx,int((t*t).sum(1).max()))
import math
u=math.isqrt(mx)+1+28
assert u*100<3484*scale
# Radius for 114 archived readouts, convex or common perturbations.
print(json.dumps(dict(max_sq=mx,scale=scale,cols=x.shape[-1],pairs=482*21,bound_numerator=u,upper=u/scale)))
