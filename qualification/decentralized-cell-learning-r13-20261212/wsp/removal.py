"""Post-hoc matched variants when a member of the original population leaves."""
from compare import *
def run():
 h=native();logs=[];pred=np.full((4,len(y)),255,dtype='u1')
 with tempfile.TemporaryDirectory()as td:
  for i,blocks,te in splits():
   tr=np.sort(np.concatenate(blocks));base=blocks[0]
   id0=np.random.default_rng(7573+i).choice(np.unique(owner[base]))
   extra=np.sort(np.concatenate(blocks[1:]))
   def replay(a,weights):
    r=np.random.default_rng(731).choice(a,min(len(extra),len(a)),replace=False)
    ids=np.sort(np.r_[extra,r])
    return bp(bpx(ids),Y[ids],1,weights)
   weights=bp(bpx(base),Y[base],8)
   ed=Editor(h);ed.change(tr,1)
   before=ed.fit();n=owner[base]==id0;left=base[~n];departed=base[n]
   rec={}
   # A reference arm that keeps data from the revoked account. Never used for deployment.
   bad=replay(left,weights)
   leaked=install(Path(td),bad,False,te)[0]
   for method in np.random.default_rng(221+i).permutation(['bp','direct']):
    start=clock()
    if method=='bp':m=replay(left,bp(bpx(left),Y[left],8))
    else:ed.change(departed,-1);m=ed.fit()
    p,digest,length=install(Path(td),m,method=='direct',te)
    elapsed=clock()-start;rec[method]=elapsed.tolist()
    if method=='bp':ref=p
    else:after=m;post=p
   valid=tr[owner[tr]!=id0]
   assert dump(after)==dump(rebuild(valid))
   assert not np.any(ed.active[departed])
   ed.change(departed,1);assert dump(ed.fit())==dump(before)
   baseline=scores(before,te).argmax(1)
   pred[:,te]=np.array([baseline,post,leaked,ref])
   logs.append(dict(fold=i,removed=len(departed),n=len(te),changed=len(np.setxor1d(before[0][0],after[0][0]))//2+len(np.setxor1d(before[1][0],after[1][0]))//2,elapsed=rec))
   print(i,flush=True)
 assert pred.max()<27
 estimates={}
 timings=np.array([[r['elapsed'][method]for method in ('direct','bp')]for r in logs])
 prior=json.loads((D/'events.json').read_text())
 t=np.array([[r['times'][m]['total']for m in ('direct','anchor')] for r in prior['events']if r['op']<0]).mean(0)
 for i,label in enumerate(['wall','cpu']):
  d,b=timings[:,:,i].mean(0)
  # q is the probability of an expensive withdrawal. A one-step mixture of the measured trial conditions.
  x,z=t[:,i]
  estimates[label]=dict(paired_median=float(np.median(timings[:,1,i]/timings[:,0,i])),base_ms=[d/1e6,b/1e6],tail_ms=[x/1e6,z/1e6],threshold=float((x-z)/(b-z-d+x)))
 out=dict(rows=len(y),ok=(pred==y).sum(1).tolist(),changed_direct=int(np.sum(pred[0]!=pred[1])),changed_bp=int(np.sum(pred[2]!=pred[3])),changed_dictionary=sum(v['changed']for v in logs),charges=estimates,logs=logs)
 (D/'removal.json').write_text(json.dumps(out,indent=1))
 np.savez_compressed(D/'removal.npz',p=pred);print({k:v for k,v in out.items()if k!='logs'})
if __name__=='__main__':run()
