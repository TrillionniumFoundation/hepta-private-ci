"""Offline validation of supplied records and independent algebraic checks."""
from compare import *
from itertools import product
def structure():
 h=native()
 for m in [0,1]:
  r=np.array([row for row in product((0,1),repeat=4)if sum(row)%2==m])
  a,b=r[:,0]*r[:,1],r[:,2]*r[:,3]
  z=np.stack([np.ones(8),a,b],axis=1)
  fit=ridge(z.T@z,z.T@np.ones(8))
  assert np.allclose(fit[1:],2/(16+3*(1-m)))
 ed=Editor(h)
 _,blocks,te=next(splits())
 for b in blocks:ed.change(b,1)
 assert dump(ed.fit())==dump(rebuild(np.flatnonzero(ed.active)))
 duplicate=blocks[-1]
 for b in [duplicate,te]:
  try:ed.change(b,1 if b is duplicate else -1)
  except ValueError:continue
  raise AssertionError
 for b in blocks:ed.change(b,-1)
 assert not ed.active.any() and not ed.z.any()
def check(name):
 info=json.loads((D/(name+'.json')).read_text())
 pred=dict(np.load(D/(name+'.npz'),allow_pickle=False))
 assert info['summary']==summarize(info['events'],pred)
 fixed=json.loads((D/('fixed_'+name+'.json')).read_text())
 output=np.load(D/('fixed_'+name+'.npz'),allow_pickle=False)
 assert all(np.array_equal(payload,pred['direct'])for payload in (output['adapt'],output['raw'],pred['rebuild']))
 assert int((output['definite']==0).sum())==fixed['fallback']
 for i,blocks,te in splits(name=='purged'):
  rr=info['events'][11*i:11*(i+1)]
  assert rr[0]['digest']==rr[-1]['digest']
  for j,v in enumerate(rr):
   assert v['step']==j and v['fold']==i and v['digest']['direct']==v['digest']['rebuild']
   for method,p in pred.items():
    assert (p[j,te]==y[te]).sum()==v['times'][method]['ok']
  if i==0 and name=='events':
   pkg=np.load(D/'sample.npz',allow_pickle=False)
   assert hashlib.sha256(pkg['wire'].tobytes()).hexdigest()==fixed['events'][5][-1]
   assert np.array_equal(pkg['test'],te)and np.array_equal(pkg['logits'].argmax(1),pred['direct'][5,te])
def main():
 structure()
 for name in ['events','purged']:check(name)
 d=json.loads((D/'removal.json').read_text())
 m=np.load(D/'removal.npz',allow_pickle=False)['p']
 assert np.sum(m[2]!=m[3])==d['changed_bp'] and np.sum(m[1]!=m[0])==d['changed_direct']
 print('PASS 440 edits, reversible updates, logs, sampled Q24 and reference predictions')
if __name__=='__main__':main()
