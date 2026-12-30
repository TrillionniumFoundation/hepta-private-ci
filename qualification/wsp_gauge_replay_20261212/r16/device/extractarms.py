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
a=pick();emit(dict(meta=json.dumps([q for q,v,t in a]),scores=np.stack([v for q,v,t in a]),base=expect.numpy()))
