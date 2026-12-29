"""Independent local F64 arithmetic check, decoding original F32 packed matrices one at a time."""
from pathlib import Path
from hashlib import sha256
import argparse
import json
import os
import sys
import time

from live_job import input_plan
from build_peer import build,SIZES,need,sha,checked
from normalize import validate,FRAMES,Q


def local(repo,assets,size):
    for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']:
        os.environ[k]='1'
    worker,ids=build(repo,assets,size)
    plan=input_plan(repo,size,worker,ids)
    x=json.loads(plan)
    # The reference file is used to check module hashes. No reference step enters forward().
    original=json.loads(checked(repo/f'research/hcsn_physical_frames_20261229/{size}.json',FRAMES[size]))
    validate(repo,original)
    sys.path.insert(0,str(repo.resolve()))
    from tools.hcsn.physical_frames_20261229.run import Track,readouts,state_id,rss
    from tools.hcsn.forward_panel_20261229.commit import quant
    import numpy as np

    class Reference(Track):
        def affine(self,data,name):
            matrix=self.tensor(name+'.weight')
            bias=self.tensor(name+'.bias')
            need(data.shape[:2]==(1,1),'vector')
            # Evaluate the same reduction using contiguous binary64 products.
            prod=np.multiply(matrix,data[0,0],dtype=np.float64)
            return (np.sum(prod,axis=-1)+bias)[None,None,:]

    ret={'size':size,'version':list(sys.version_info[:3]),'numpy':np.__version__,'owner':False,
         'plan':sha(plan),'worker':sha(worker),'wide':[],'independent_decoding':True}
    forecast=[0]*8
    previous=None
    for g in [0,1]:
        m=Reference(assets,size,successes=3 if g else None)
        for j in [0,1]:
            m.physical={}
            vector=np.array(x['inputs'][2*g+j],dtype='<f4')/np.float32(Q)
            before=state_id(previous,forecast)
            start=time.perf_counter_ns()
            h,_,new=m.forward(vector[None,None,:],previous)
            h=h.astype('<f4')
            scores,actual=readouts(m,quant(h[0,0]))
            elapsed=(time.perf_counter_ns()-start+999)//1000
            need([m.last_digest,actual]==ids[g],'decoded weights')
            future=[2*n-Q for n in scores[8:12]]+scores[4:8]
            ret['wide'].append(dict(generation=g+1,index=j+1,heads=actual,weights=m.last_digest,
                                    scores_q24=scores,prediction_q24=forecast,before=before,
                                    after=state_id(new,future),forward_micros=elapsed,
                                    hidden=sha(h.tobytes()),state=sha(new.tobytes())))
            previous,forecast=new,future
        del m
    ret['peak_bytes']=rss('VmHWM')
    return ret


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('assets',type=Path)
    p.add_argument('size',choices=SIZES)
    a=p.parse_args()
    print(json.dumps(local(a.repo,a.assets,a.size),separators=(',',':'),sort_keys=True))
