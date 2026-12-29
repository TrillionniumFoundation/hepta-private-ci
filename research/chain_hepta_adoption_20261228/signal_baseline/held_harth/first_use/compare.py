"""Bounded local comparison for the previously approved DSADS folds."""
from pathlib import Path
import hashlib,time,json,subprocess as sp,sys,os,tempfile
import numpy as np
h=lambda x:hashlib.sha256(x).hexdigest()
clock=time.monotonic_ns
sizes=[1]+[min(128,2280-i) for i in range(1,2280,128)]
def need(v,s):
    if not v:raise ValueError(s)
def syncfile(p,b):
    with open(p,'xb') as f:
        f.write(b);f.flush();os.fsync(f.fileno())
def project(path,fold):
    with np.load(path,allow_pickle=False)as z:
        return z['x'][(z['g']-1)//2==fold].astype('<f4').tobytes()
def prepare(root,plan,path):
    t=clock()
    raw=project(path,plan['fold'])
    need(h(raw)==plan['raw'],'source')
    d=clock()
    indices=[]
    off=0
    for n in sizes:
        size=4500*n;indices.append([off,size,h(raw[off:off+size])]);off+=size
    need(off==len(raw),'length')
    index=json.dumps([plan['model'],plan['raw'],indices],separators=(',',':')).encode()
    dig=h(index)
    syncfile(root/'windows',raw)
    syncfile(root/'index',index)
    fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return dict(prepare_ns=clock()-t,projection_ns=d-t,index=h(index),index_bytes=len(index),raw_bytes=len(raw),groups=indices)
def measure(kind,root,app,model,path,plan,pin):
    start=clock()
    need(h(model.read_bytes())==plan['model'],'model')
    index=(root/'index').read_bytes()
    need(h(index)==pin,'manifest')
    identity,source,groups=json.loads(index)
    need(identity==plan['model']and source==plan['raw'],'pair')
    archive=project(path,plan['fold']) if kind=='archive'else None
    init=clock()-start
    timeline=[];kernels=[];cr=[];total=0;hits=np.zeros(19,dtype='i8')
    raw_hash,norm_hash,score_hash,pred_hash=[hashlib.sha256()for _ in range(4)]
    pre=['bwrap','--unshare-all','--die-with-parent','--new-session','--clearenv',
         '--setenv','PATH','/usr/bin','--setenv','HOME','/tmp','--ro-bind','/usr','/usr',
         '--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64','--symlink','usr/bin','/bin',
         '--proc','/proc','--dev','/dev','--tmpfs','/tmp','--ro-bind',str(app),'/reader',
         '--ro-bind',str(model),'/model']
    with tempfile.TemporaryDirectory(dir='/dev/shm')as td:
        data=Path(td)/'frame'
        for n,(off,sz,digest)in zip(sizes,groups,strict=True):
            if kind=='archive':chunk=archive[off:off+sz]
            else:
                with open(root/'windows','rb')as f:
                    f.seek(off);chunk=f.read(sz)
            need(len(chunk)==n*4500 and h(chunk)==digest,'position')
            raw_hash.update(chunk);data.write_bytes(chunk)
            proc=sp.run(pre+['--ro-bind',str(data),'/window','/reader','radix','/model','/window'],
                        check=True,capture_output=True,timeout=45)
            kernels.append(int(proc.stderr))
            s=proc.stdout[:152*n];norm=proc.stdout[152*n:]
            need(len(norm)==sz,'norm')
            ids=np.frombuffer(s,dtype='<f8').reshape(n,19).argmax(1).astype('<i8')
            timeline.append(clock()-start)
            score_hash.update(s);norm_hash.update(norm);pred_hash.update(ids.tobytes())
            # Labels are checked only after this independent call returns.
            truth=np.arange(total,total+n)//120
            ok=truth==ids
            cr.append(int(np.flatnonzero(ok)[0])+total if ok.any()else None)
            hits+=np.bincount(truth[ok],minlength=19)
            total+=n
    out=dict(raw=raw_hash.hexdigest(),norm=norm_hash.hexdigest(),scores=score_hash.hexdigest(),
             pred=pred_hash.hexdigest(),counts=hits.tolist(),first=next(i for i in cr if i is not None))
    need(all(out[k]==plan[k]for k in out),'matched')
    return dict(mode=kind,init=init,times=timeline,kernels=kernels,first_by_call=cr,actual=out)
def main():
    base=Path.cwd()
    path=Path(os.environ['DEPLOY'])/'sports159/windows.npz'
    planfile=Path(sys.argv[1])
    entries=json.loads(planfile.read_bytes())
    app=(base.parent/'build/reader').resolve()
    need(h(app.read_bytes())==entries['binary'],'reader')
    results=[]
    for plan in entries['folds']:
        fold=plan['fold']
        model=Path(sys.argv[2+fold]).resolve()
        with tempfile.TemporaryDirectory(dir=base)as td:
            work=Path(td)
            startup=prepare(work,plan,path)
            results.append(dict(fold=fold,setup=startup,measurements=[]))
            for pair in ['ap','pa','pa','ap']:
                for key in pair[::-1] if fold else pair:
                    kind='archive'if key=='a'else'pack'
                    v=measure(kind,work,app,model,path,plan,startup['index'])
                    results[-1]['measurements'].append(v)
                    print(fold,kind,v['times'][0],v['times'][-1],flush=True)
        p=Path('fold%d.json'%fold)
        syncfile(p,json.dumps(results[-1],sort_keys=True,separators=(',',':')).encode())
        print(p.name,h(p.read_bytes()),flush=True)
if __name__=='__main__':main()
