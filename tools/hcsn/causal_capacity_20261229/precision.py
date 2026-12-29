"""Secondary diagnostic after the FP32 vector failures. No changes to the gate."""
from capacity import fixed,errors,formula,sparse
from probes import verified_model,verify,digest,sha,make,check,SIZES,HERE,Q,TOL,ANCHORS,N
from shadow import Readout,quantize
import argparse
import json
import numpy as np
from pathlib import Path
import resource
from tempfile import TemporaryDirectory
from time import perf_counter


def execute(h,w,op):
    # Call the original signed Q24 HIA kernel just for the four LEARN rows.
    # The reference also checks the range and preflights the i64 bound.
    expected,why=fixed(h,w)
    if why:
        return None,dict(rejected=why)
    check(h.shape[1]==w.shape[1] and w.shape[0]==4 and (h[:,-1]==1).all(),'shape')
    rows=quantize(w)
    mat=np.ascontiguousarray(np.roll(rows,1,axis=1))
    check(mat.nbytes<=1<<20,'frame')
    x=quantize(h[:,:-1])
    y=np.empty((len(x),4),'<i8')
    start=perf_counter()
    for k,dst in zip(x,y,strict=True):
        status=op.fn(mat.ctypes.data,mat.nbytes,k.ctypes.data,k.nbytes,dst.ctypes.data,dst.nbytes)
        check(status==0,'HIA status')
    elapsed=perf_counter()-start
    check(np.array_equal(y,expected),'fixed mismatch')
    return y,dict(calls=len(y),scores=y.size,score_sha256=digest(y),elapsed_s=elapsed)


def inspect(size,path,folder,op):
    src=folder/(size+'-capacity.json')
    rec=json.loads(src.read_bytes())
    head=folder/(size+'-diagnostics.npz')
    check(sha(head)==rec['diagnostics_sha256'],'diagnostics')
    check(rec['script']==sha(HERE/'capacity.py'),'compiler')
    x,y,groups=make()
    start=perf_counter()
    with np.load(path/(size+'.npz'),allow_pickle=False) as db:
        h=db['h']
    check(digest(h)==json.loads((folder/(size+'-forward.json')).read_bytes())['keys'],'input')
    w=verified_model(size).head[24:28]
    check(digest(w)==rec['parent'],'parent')
    parent,meta=execute(h,w,op)
    check(parent is not None,'invalid parent')
    direct={}
    for key,fn in [('exact_sparse',sparse),('bilinear',formula)]:
        increment=quantize(fn(x))
        check(abs(parent+increment).max()<=8*Q,'control range')
        direct[key]=errors(((parent+increment)-parent)/Q,y,groups,ANCHORS+N)
    h64=h.astype('d')
    old=(h64@w.astype('d').T).astype('f')
    rows=[]
    with np.load(head,allow_pickle=False) as package:
        for r in rec['rows']:
            m=r['pair_constraints']
            end=ANCHORS+m
            a=package['diagnostic_'+str(m)]
            check(digest(a)==r['candidate'],'candidate')
            read,stats=execute(h,a,op)
            check(stats.get('rejected')==r['q24_reject'],'eligibility')
            mixed=(h64@a.astype('d').T).astype('f')-old
            fp=errors(mixed,y,groups,end)
            q24=None if read is None else errors((read-parent)/Q,y,groups,end)
            check(q24==r['q24'],'saved metrics')
            accepted=(r['norm_f32']<=160 and r['q24_pass'] and fp['constrained']['max']<=TOL)
            rows.append(dict(m=m,head=r['candidate'],native=stats,
                             f64_to_f32=fp,native_and_f64_norm160=accepted))
    info=dict(size=size,primary_sha256=sha(src),parent=meta,control=direct,rows=rows,
              elapsed_s=perf_counter()-start)
    print(size,[r['m'] for r in rows if r['native_and_f64_norm160']],flush=True)
    return info


def run(path,folder):
    verify()
    with TemporaryDirectory() as tmp:
        op=Readout(tmp)
        info=dict(script=sha(__file__),artifact=op.report['artifact_sha256'],
                  source=op.report['source_sha256'],
                  models=[inspect(size,path,folder,op) for size in SIZES])
    hia=[obj['parent'] for obj in info['models']]+[
        r['native'] for obj in info['models'] for r in obj['rows']]
    info.update(native_scores=sum(v.get('scores',0) for v in hia),
                native_calls=sum(v.get('calls',0) for v in hia),
                peak_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    with (folder/'precision.json').open('x') as f:
        json.dump(info,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('keys',type=Path)
    p.add_argument('results',type=Path)
    args=p.parse_args()
    run(args.keys,args.results)
