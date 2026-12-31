"""Full mirrored native scoring. Compare only after both lineages have terminated."""
import ctypes as ct
import subprocess,hashlib,json,time
from pathlib import Path
import numpy as np
from r2_assign import need,save,sha
from r2_newpanel import SEED,N,CHUNK,draw,families
HERE=Path(__file__).resolve().parent

def run(root,module,fields,built,reference,smoke=False):
    raw=reference.read_bytes()
    need(sha(raw)=='f606ac7dc070e6f87d2e16c5ec0ddd315f0c05917a582218286cdcfc4bee313c','sealed panel')
    record=json.loads(raw)
    need(record['seed']==SEED and record['n']==N and record['chunk']==CHUNK,'draw contract')
    src=HERE/'r2_driver.c'
    dest=root/'native_transport.so'
    need(not dest.exists(),'fresh output')
    subprocess.run(['/usr/bin/cc','-O3','-std=c11','-shared','-fPIC',str(src),'-o',str(dest)],check=True)
    driver=ct.CDLL(str(dest.resolve()))
    trans=driver.run_lanes
    ptr=ct.c_void_p
    trans.argtypes=[ptr,ct.c_size_t,ct.c_size_t,ptr,ptr]+[ptr]*7
    trans.restype=ct.c_int
    keys=['hcsn_prior','hcsn_old','hcsn_shape']
    need(tuple(fields)==('prior24','linear24','cubic24'),'heads')
    calls=[getattr(module,k)for k in ['lane_b','lane_a','delta','positive',*fields]]
    rng=np.random.default_rng(SEED)
    obs=hashlib.sha256()
    stages={}
    total=0
    start=time.process_time()
    for law in families:
        begin=time.process_time()
        n=1 if smoke else N//CHUNK
        hashers=[hashlib.sha256()for _ in keys]
        counts=np.zeros(3,'i8')
        logs=hashlib.sha256()
        smallest=np.full(3,1.e99)
        sym=0
        for j in range(n):
            x,y=draw(rng,CHUNK,law)
            need(x.dtype==np.dtype('i1') and x.shape==(CHUNK,law.length) and x.flags.c_contiguous,'transport input')
            obs.update(x.tobytes());obs.update(y.tobytes())
            out=np.empty((CHUNK,2,3),'<u8')
            pred=np.empty((CHUNK,2,3),'u1')
            need(trans(x.ctypes.data,CHUNK,law.length,out.ctypes.data,pred.ctypes.data,*calls)==0,'HIA')
            z=out.view('<f8')
            need(np.isfinite(z).all() and np.array_equal(z>0,pred),'output validity')
            # Labels first enter here, in the host evaluator.
            hit=pred==(np.stack([y,-y],axis=1)[:,:,None]>0)
            for k,h in enumerate(hashers):h.update(np.packbits(hit[:,:,k]).tobytes())
            counts+=hit.sum(axis=(0,1))
            smallest=np.minimum(smallest,abs(z).min(axis=(0,1)))
            sym+=int((z[:,0]!=-z[:,1]).sum())
            logs.update(out.tobytes())
            if j%16==15:print('progress',law.name,j+1,flush=True)
        st=dict(n=CHUNK*n,logits=logs.hexdigest(),signed_mirror_differences=sym,minimum_abs=smallest.tolist(),
            hashes={k:h.hexdigest()for k,h in zip(keys,hashers)},correct=dict(zip(keys,counts.tolist())))
        total+=2*CHUNK*n*(law.length+1)
        stages[law.name]=st
        print(law.name,time.process_time()-begin,flush=True)
        if smoke:break
        old=record['results'][law.name]
        for key in ('hashes','correct'):
            need(all(v==old[key][k]for k,v in st[key].items()),key)
    if not smoke:need(obs.hexdigest()==record['sample'],'inputs')
    save(root,'native_panel.json',dict(compiler=built,smoke=smoke,reference=sha(raw),source=sha(src.read_bytes()),
        ticks=total,states=4*total,sample=obs.hexdigest(),stages=stages,matched_full=not smoke))
    print('cpu',time.process_time()-start,flush=True)
