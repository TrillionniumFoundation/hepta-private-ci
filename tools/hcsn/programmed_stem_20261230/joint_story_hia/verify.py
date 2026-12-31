"""Use the admitted STY1 output matrix and four immutable COL1 models, with no source copying."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile
import struct

D=Path(__file__).resolve().parent
E=D.parent
S=E/'joint_story'
PINS={
    "radix.py": "e389ee0ae39ba9b8f7af862cb758f897e956333fe16f468034791d02947a125d",
    "sparse_read.py": "5946ed6fee04c959758ce3c94e37d8bd683e3247744bf3e38a443f910e749e7e",
    "story.py": "c1aa95c76b71c3968edbb56be850962b0bcf05e0906677c0f3988b0080b62feb",
    "BASE.json": "67223f8472a3470ec7c8319ed8978fcff2b34f4c15c9e77df01f0500790c90c1",
    "RESULTS.json": "0ad648cc9712ac88872c7a9f3313bef434d9505da5bc427579345095d6dea548",
    "corpus.py": "62eddb7af667ad14783b1a55980739dfb5e336128d7ecf241d21435043fa2285"
}
sha=lambda x:sha256(x).hexdigest()


def admitted(work):
    for key,value in PINS.items():
        p=(work/'story31' if key=='corpus.py' else S)/key
        assert sha(p.read_bytes())==value
    for key,value in {
    "joint_export/arithmetic.py": "b84c986a6506d1345b12d565123e142040c6fbdecac7594fb1a78cb3d7d1b3fe",
    "joint_portable/kernels.py": "439e035dc1b82a96d80a6e833854baa22aa55509627876487d5147c65783b540"
}.items():
        assert sha((E/key).read_bytes())==value
    if (work/'np').is_dir():
        sys.path.insert(0,str(work/'np'))
    sys.path[:0]=[str(D),str(S)]
    global np,story,sp,Clock,engine
    import numpy as np
    import story
    import sparse_read as sp
    from radix import Clock
    import engine_hia as engine
    return json.loads((S/'RESULTS.json').read_bytes())


def measure(work,ref):
    import arithmetic as ar
    import kernels as K
    hdr=ref['controller']
    raw=(work/'story31'/(hdr["matrix"]+".f32")).read_bytes()
    assert sha(raw)==hdr["matrix"]
    matrix=np.frombuffer(raw,'<f4').reshape(2560,2560)
    seed=K.load("10")
    m,b,q,inv,c=seed
    def supplied(_pages,shape):
        assert shape==matrix.shape
        return matrix
    saved=ar.tensor
    ar.tensor=supplied
    try:
        out,logits=ar.project((m,np.zeros_like(b),q,inv,c),None,34)
    finally:
        ar.tensor=saved
    assert out is matrix and abs(logits).min()>.9
    page=(logits>0).astype('u1').ravel()
    assert sha(page)==hdr['projected']
    program=np.packbits(page[71264:],bitorder='little').tobytes()
    assert len(program)==52 and program.hex()==hdr["packed"]
    return program,dict(matrix=sha(raw),recovered=sha(page),program=sha(program),minimum_gt_09=True)


def streams(work,c,ref):
    lib=story.corpus_loader(work/'story31/corpus.py')
    chapters,_=lib.load_book(work/'story31/source.txt',ref['source'])
    for name in ['test','validation']:
        batches=list(lib.evaluation_batches(chapters,lib.SPLITS[name],8,64))
        (x,y,n,keys),detail=story.pack(c,batches)
        assert detail==ref["scores"][name]["receipt"]
        # Only the longest available key is transported. The native kernel masks all lower orders.
        history=np.ascontiguousarray(keys["clock"][np.minimum(n,8)-1,np.arange(len(n))])
        yield name,(x,y,n,keys["clock"],history)


def evaluate(k,weights,batch,expected,clock):
    x,y,n,keys,history=batch
    model=sp.Sparse(sp.restore(weights.raw,weights.identity),clock.alpha)
    direct=sp.Summary()
    h=sha256()
    brier=nll=0.
    worst=worst_sum=0.
    correct=mismatch=possible=0
    length=np.zeros(9,dtype='<i8')
    for i in range(0,len(x),448):
        s=slice(i,i+448)
        target=y[s]
        assert n[i]==1
        p=k.predict(weights,n[s],history[s],0)
        shifted=k.predict(weights,n[s],x[s],1)
        trits=k.predict(weights,n[s],x[s],2)
        assert np.array_equal(p,shifted) and np.array_equal(p,trits)
        assert np.array_equal(p[:,258],history[s])
        h.update(p.tobytes())
        q=p[:,:256].astype("f8")/engine.Q
        winners=p[:,256].astype(int)
        assert np.array_equal(winners,q.argmax(1))
        old,last=next((v,z) for _,v,z in model.predict(keys[:,s],n[s]))
        direct.add(old,target)
        assert np.array_equal(last,p[:,257])
        length+=np.bincount(last,minlength=9)
        old=(1-1e-6)*old+1e-6/256
        truth=old.argmax(1)
        top=np.partition(old,-2,axis=1)[:,-2:]
        possible+=int(np.count_nonzero(top[:,1]-top[:,0]<=4/engine.Q))
        mismatch+=int(np.count_nonzero(winners!=truth))
        correct+=int(np.count_nonzero(winners==target))
        worst=max(worst,float(abs(q-old).max()))
        worst_sum=max(worst_sum,float(abs(q.sum(1)-1.).max()))
        py=q[np.arange(len(target)),target]
        brier+=float(((q*q).sum(1)+1-2*py).sum())
        nll-=float(np.log(py).sum())
    prev=direct.finish()
    assert prev==expected['scores']['d8']==expected['scores']['shift']
    assert length.tolist()==expected['longest']
    assert worst<2/engine.Q
    return dict(n=len(x),native= h.hexdigest(),prior=prev,accuracy=correct/len(x),nll=nll/len(x),brier=brier/len(x),
                max_abs=worst,max_sum_error=worst_sum,top1_disagreements=mismatch,
                possible_ties=possible,trit_disagreements=0,shift_disagreements=0,last_disagreements=0)


def run(work):
    ref=admitted(work)
    raw,identity=measure(work,ref)
    c=Clock(raw)
    with tempfile.TemporaryDirectory(dir=D) as d:
        k=engine.Native(work,Path(d))
        models={}
        for name,rec in ref['edits'].items():
            data=(work/'story31/fit01'/(name+'.col')).read_bytes()
            w=engine.Weights(raw,identity["program"],data,rec["file"])
            assert k.inspect(w.a,len(w.a),w.b,len(w.b))==0
            models[name]=w
        result={}
        for label,batch in streams(work,c,ref):
            metrics={}
            for name,w in models.items():
                item=evaluate(k,w,batch,ref["scores"][label]["runs"][name],c)
                metrics[name]=item
                print(label,name,item["top1_disagreements"],item["possible_ties"],item["max_abs"],file=sys.stderr,flush=True)
            result[label]=dict(stream=ref["scores"][label]["receipt"]["stream"],metrics=metrics,
                means={field:float(np.mean([item[field] for item in metrics.values()])) for field in ["nll","brier","accuracy"]})
        return dict(program=k.identity,projection=identity,Q=engine.Q,
             models={name:dict(bytes=len(w.raw),rows=(len(w.raw)-4)//14,hash=w.identity) for name,w in models.items()},
             scores=result)


if __name__=="__main__":
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit("python3 -IB verify.py WORK_ROOT")
    os.environ.update(TMPDIR=str(D),OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1")
    print(json.dumps(run(Path(sys.argv[1]).resolve()),indent=2,sort_keys=True))
