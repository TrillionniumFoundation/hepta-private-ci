"""Decode both actually supplied Git cues at each event lag from frozen HCSN states."""
import hashlib,json,math,os,platform,sys,time
from fractions import Fraction
from pathlib import Path
import numpy as np
r=Path(__file__).resolve().parent
ref={'full':'ff6d22996b84e0a22a860f72db5a43cc8ae69d0ffb2c6d3f984791435d598821','reset':'d7be888e9efa9095ef0aec80fd391b2df8850cd8cc34c3ecf75cd95562871092','reversed':'6339f7331746a04e63e1a716970d0c9b035d7f705ae3a719c9ac1380448acd27'}
def sha(x):return hashlib.sha256(x).hexdigest()
def main():
 started=time.monotonic_ns();cpu=time.process_time_ns();source=r/'HCSN-DRIVES.npz'
 assert sha(source.read_bytes())=='b8609f41992a45f50038e3cf1cb26a88ec91930877621734da05f51f3f86658c'
 with np.load(source,allow_pickle=False) as f:drives=f['full']
 assert drives.shape==(369,8,4,5) and np.all(drives[:,:,1:,:]==drives[:,:,:1,:])
 y=drives[:,:,0,:][:,:,[0,2]].copy().reshape(369,16)
 mu=y[:221].mean(0);scale=y[:221].std(0);assert np.all(scale>0)
 target=(y-mu)/scale;arms={};errs={};ids={}
 for name in ('full','reset','reversed','current_only'):
  if name=='current_only':x=y[:,-2:]
  else:
   path=r/(name+'-STATES.npy');matrix=np.load(path,allow_pickle=False);assert matrix.shape==(369,4,226)
   body=sha(matrix.astype('<f8',copy=False).tobytes(order='C'));file_sha=sha(path.read_bytes())
   ids[name]=dict(tensor=body,file=file_sha)
   assert ref[name] in (body,file_sha),(name,body,file_sha,ref[name])
   x=matrix.reshape(369,-1)
  mean=x[:221].mean(0);std=x[:221].std(0);keep=std>=1e-8
  xx=(x[:,keep]-mean[keep])/std[keep]
  u,s,vt=np.linalg.svd(xx[:221],full_matrices=False);valid=s>max(1e-12,float(s[0])*1e-11);u=u[:,valid];s=s[valid];vt=vt[valid]
  proj=xx@vt.T;response=u.T@target[:221];results=[]
  for lam in [.0001,.01,1.,100.,10000.]:
   pred=(proj*((s/(s*s+lam))[None,:]))@response
   error=float(np.mean((pred[221:294,:14]-target[221:294,:14])**2));results.append((error,lam,pred))
  chosen,lam,pred=min(results,key=lambda z:(z[0],z[1]))
  residual=pred[294:]-target[294:];err=np.square(residual);errs[name]=err[:,:14].mean(axis=1)
  arms[name]=dict(lambda_selected=lam,rank=len(s),features=int(x.shape[1]),calibration_14=chosen,held_14=float(err[:,:14].mean()),held_current=float(err[:,-2:].mean()),standard_mse_by_lag={str(7-j):[float(z) for z in err[:,2*j:2*j+2].mean(0)] for j in range(8)},raw_mse_by_lag={str(7-j):[float(z) for z in (err[:,2*j:2*j+2]*(scale[2*j:2*j+2]**2)).mean(0)] for j in range(8)},grid=[[e,l] for e,l,_ in results],prediction_sha=sha(pred[294:].astype('<f8',copy=False).tobytes()))
 dif=errs['reset']-errs['full'];blocks=[float(np.mean(dif[k:k+8])) for k in range(0,75,8)];w=sum(a>0 for a in blocks);l=sum(a<0 for a in blocks);p=Fraction(sum(math.comb(w+l,k) for k in range(w,w+l+1)),2**(w+l))
 out=dict(original_commit_count=369,held_commits=75,new_scientific_commits=0,cochange_targets_read=0,original_kinetic_updates_in_this_replay=0,arms=arms,pair=dict(wins=w,losses=l,ties=len(blocks)-w-l,p=str(p),blocks=blocks),passed=float(dif.mean())>0 and p<=Fraction(1,20),ordinary_ring_direct_copy=dict(words=75*16,raw_mse=float(np.square(y[294:].copy()-y[294:]).mean())),state_ids=ids,python=platform.python_version(),numpy=np.__version__,cpu_ns=time.process_time_ns()-cpu,wall_ns=time.monotonic_ns()-started)
 with (r/'GIT-EVENT-LAG-DECODING.json').open('x') as f:json.dump(out,f,sort_keys=True);f.write('\n')
 print(json.dumps(out,sort_keys=True))
if __name__=='__main__':main()
