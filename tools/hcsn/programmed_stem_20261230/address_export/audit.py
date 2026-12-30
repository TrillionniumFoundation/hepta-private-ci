"""Cross-process read-only projection audit. Test labels are used only at the final scoring step."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from projection import (ReadOnlyOptical,validate,parse,export,field,opt,rs,ENGINE,
                        require,digest,descriptor,MAGIC,SPEC,SIZE,PIN)

WORK=HERE/".temporary-projection"
PACKAGE=WORK/"keys.hpak"
MANIFEST=WORK/"host.json"
KEY="inherited"
BAL="balanced"
VARIANTS=(KEY,BAL)
N=1797
DISABLE="AVX512F,AVX512CD,AVX512_SKX,AVX512_CLX,AVX512_CNL,AVX512_ICL,AVX512_SPR"
SHAPES={"q":(N,384),"xsim":(N,3823),"csim":(N,1620),KEY:(N,10),BAL:(N,10)}


def context(masked):
    actual=np._core._multiarray_umath.__cpu_features__
    flags={k:bool(v) for k,v in actual.items() if k.startswith("AVX")}
    mode=os.environ.get("NPY_DISABLE_CPU_FEATURES","")
    require(mode==(DISABLE if masked else ""),"unexpected dispatch request")
    require(flags["AVX512F"]==flags["AVX512CD"]==flags["AVX512_SKX"]==bool(not masked),
            "effective NumPy dispatch mismatch")
    return dict(numpy=np.__version__,scipy=opt.scipy.__version__,flags=flags,
                numpy_disable_cpu_features=mode,openblas_threads=os.getenv("OPENBLAS_NUM_THREADS"),
                omp_threads=os.getenv("OMP_NUM_THREADS"))


def inputs():
    info=validate()
    raw=(ENGINE.parent/"data/optdigits.tes").read_bytes()
    require(digest(raw)==info["data_sha256"][1],"unexpected test split")
    images=np.stack([rs.p.sensor("optical",a) for a in opt.sensor(raw,N)])
    return raw,images


def readout(xsim,csim,y,heads):
    ids=top(xsim,12)
    weight=opt.probability(np.take_along_axis(xsim,ids,axis=1))
    seed=np.stack([csim[:,y==j].max(1) for j in range(10)],axis=1)
    outputs={}
    for k,(v,bias,_) in heads.items():
        p=opt.probability(seed if bias is None else seed+bias)
        outputs[k]=.25*p+.75*(weight[:,:,None]*v[ids]).sum(1)
    return outputs


def top(sim,k):
    # 'stable' only compares entries within each row. Blocks bound sorting workspace.
    result=np.empty((len(sim),k),np.int32)
    for start in range(0,len(sim),128):
        sl=slice(start,start+128)
        result[sl]=np.argsort(-sim[sl],axis=1,kind="stable")[:,:k]
    return result


def data_hash(x):
    return digest(memoryview(np.ascontiguousarray(x)).cast("B"))


def copied_bytes(a):
    return np.ascontiguousarray(a,dtype="<f8").tobytes()


def records(scores,images,identifier):
    # Verify the existing rank evidence and the original single-sensor refusal.
    digestor=sha256()
    for s,image in zip(scores,images,strict=True):
        row=rs.p.evidence("optical",image,s,identifier)
        report=rs.p.combine({"optical":row})
        require(report["authority"]=="DENY_ALL" and not report["executed"] and report["hcu1"] is None
                and report["views"]["optical"]["accepted_digit"] is None,"authority")
        digestor.update(bytes.fromhex(report["record_id"]))
    return digestor.hexdigest()


def profile(scores):
    require(scores.shape==(N,10) and np.isfinite(scores).all() and
            np.max(abs(scores.sum(1)-1))<1e-6,"score range")
    return dict(bytes=data_hash(scores),predictions=data_hash(scores.argmax(1).astype("u1")))


def save(name,arr):
    raw=copied_bytes(arr)
    require(arr.shape==SHAPES[name],"unexpected sidecar shape")
    with (WORK/(name+".f64")).open("xb") as stream:
        stream.write(raw)
    return digest(raw)


def read(name,meta):
    shape=SHAPES[name]
    path=WORK/(name+".f64")
    require(path.stat().st_size==8*int(np.prod(shape)),"invalid temporary array length")
    arr=np.memmap(path,mode="r",dtype="<f8",shape=shape)
    require(data_hash(arr)==meta["arrays"][name],"temporary array discrepancy")
    return arr


def negative_checks():
    data=PACKAGE.read_bytes()
    hits=[]
    def reject(name,test):
        try:
            test()
        except (ValueError,TypeError,FileExistsError):
            hits.append(name)
            return
        raise ArithmeticError("unexpected acceptance "+name)
    reject("short",lambda:parse(data[:-1]))
    reject("trailing",lambda:parse(data+b"\0"))
    reject("mutable",lambda:parse(bytearray(data)))
    reject("variant",lambda:ReadOnlyOptical(PACKAGE,"unrecognized"))
    for i in (0,4,6,8,SIZE-1):
        reject("byte_"+str(i),lambda:parse(data[:i]+bytes([data[i]^1])+data[i+1:]))
    offset=len(MAGIC)
    for name,(shape,dtype,_) in zip(("keys","prototypes","ids"),SPEC,strict=True):
        i=offset+len(descriptor(shape,dtype))
        reject(name+"_first_bit",lambda:parse(data[:i]+bytes([data[i]^1])+data[i+1:]))
        offset=i+int(np.prod(shape))*np.dtype(dtype).itemsize
    for variant in VARIANTS:
        head=ReadOnlyOptical(PACKAGE,variant)
        for j,a in enumerate((*head.optical,head.bias)):
            if a is not None:
                reject(variant+"_readonly_"+str(j),lambda:a.setflags(write=True))
        reject(variant+"_constant",lambda:head.scores([np.zeros((8,8),np.uint8)]))
    return hits


def host():
    info=validate()
    env=context(False)
    raw,images=inputs()
    reference={KEY:info["arms"]["inherited_clock_graph"]["predictions"],
               BAL:json.loads((ENGINE/"optical_balance/RESTORED.json").read_bytes())["prediction_digest"]}
    loaded={}
    values={}
    for k in VARIANTS:
        loaded[k]=rs.Offline(k)
        c,y,x,_=loaded[k].optical
        require(opt.fingerprint(x,c,y)==PIN,"host key fingerprint")
        values[k]=loaded[k].scores(images)
        require(profile(values[k])["predictions"]==reference[k],"host prediction reference")
    # Only after every original check and both prediction digests match.
    package=export(loaded[KEY],PACKAGE)
    q=opt.embed(images,"clock")
    xsim,csim=q@x.T,q@c.T
    diagnostic=readout(xsim,csim,y,{k:field(k) for k in VARIANTS})
    report=dict(environment=env,test_sha256=digest(raw),projection_sha256=package,
        projection_size=PACKAGE.stat().st_size,legacy=PIN,arrays={},heads={},
        rejected=negative_checks())
    for name,tensor in {"q":q,"xsim":xsim,"csim":csim,**values}.items():
        report["arrays"][name]=save(name,tensor)
    for k in VARIANTS:
        restored=ReadOnlyOptical(PACKAGE,k)
        output=restored.scores(images)
        require(data_hash(output)==data_hash(values[k])==data_hash(diagnostic[k]),"host readout drift")
        require(restored.model_id==loaded[k].models["optical"],"model identity")
        report["heads"][k]=dict(**profile(output),record_ids=records(output,images,restored.model_id),
                model_id=restored.model_id,identical_to_original=True)
    payload=rs.p.encode(report)
    with MANIFEST.open("xb") as stream:
        stream.write(payload)
    print("host manifest",digest(payload))
    print("package",package,"bytes",PACKAGE.stat().st_size,"rejected",len(report["rejected"]))


def raw_diagnostic():
    # Diagnostic only. A mismatching key is never installed in an inference object.
    head=opt.PenHead.load(ENGINE/"weights/paired.npz")
    require(head.digest()==validate()["reads"]["inherited"]["source"],"unexpected pen parent")
    xy,_=opt.recover(head)
    images,y=opt.rasterize(xy,head.labels)
    c=opt.embed(images,"clock")
    x=opt.embed(rs.unpack((ENGINE/"standalone/keys.i8.z").read_bytes()),"clock")
    return x,c,y


def differences(a,b):
    require(a.shape==b.shape and a.dtype==b.dtype,"array layout")
    maximum=0.
    bits=rows=0
    for start in range(0,len(a),128):
        sl=slice(start,start+128)
        v,w=a[sl],b[sl]
        unsigned=np.dtype("u"+str(a.itemsize))
        neq=v.view(unsigned)!=w.view(unsigned)
        bits+=int(neq.sum())
        rows+=int(neq.reshape(len(v),-1).any(1).sum())
        maximum=max(maximum,float(np.max(abs(v-w))))
    return dict(bitwise_different_elements=bits,changed_rows=rows,max_abs=maximum)


def compare_rank(a,b,k):
    x,y=top(a,k+1),top(b,k+1)
    base=np.take_along_axis(a,x,axis=1)
    threshold=base[:,k-1]-base[:,k]
    delta=np.concatenate([np.max(abs(a[j:j+128]-b[j:j+128]),axis=1) for j in range(0,len(a),128)])
    changed=(x[:,:k]!=y[:,:k]).any(1)
    differing=(np.sort(x[:,:k],1)!=np.sort(y[:,:k],1)).any(1)
    certified=threshold>2*delta
    require(not np.any(certified&differing),"violated k-set certificate")
    gaps=base[:,:k]-base[:,1:]
    ordered=np.all(gaps>2*delta[:,None],1)
    require(not np.any(ordered&changed),"violated ordered certificate")
    return dict(k=k,old=data_hash(x[:,:k].astype("<i4")),new=data_hash(y[:,:k].astype("<i4")),
        ordered_changes=int(changed.sum()),set_changes=int(differing.sum()),
        boundary_ties=int((threshold==0).sum()),min_boundary=float(threshold.min()),
        set_certified=int(certified.sum()),order_certified=int(ordered.sum()))


def comparisons(name,q,x,c,y,ref,heads,official=False):
    xsim=q@x.T
    csim=q@c.T
    output=readout(xsim,csim,y,heads)
    report=dict(verified_package=official,key=opt.fingerprint(x,c,y),
        support_delta=differences(ref["xsim"],xsim),prototype_delta=differences(ref["csim"],csim),
        support_1=compare_rank(ref["xsim"],xsim,1),support_12=compare_rank(ref["xsim"],xsim,12),
        prototype_1=compare_rank(ref["csim"],csim,1),heads={})
    for k,scores in output.items():
        a=ref[k]
        votes_a=np.stack([rs.p.ranked(v) for v in a])
        votes_b=np.stack([rs.p.ranked(v) for v in scores])
        report["heads"][k]=dict(**profile(scores),score_delta=differences(a,scores),
            rank_vector_changes=int(np.any(votes_a!=votes_b,axis=1).sum()),
            prediction=compare_rank(a,scores,1))
    print(name,report["support_1"]["ordered_changes"],report["support_12"]["ordered_changes"],
          [r["prediction"]["ordered_changes"] for r in report["heads"].values()],flush=True)
    return report,{k:v.argmax(1) for k,v in output.items()}


def masked(manifest_digest):
    raw=MANIFEST.read_bytes()
    require(digest(raw)==manifest_digest,"expected independent host manifest digest")
    meta=json.loads(raw)
    active=context(True)
    require(meta["legacy"]==PIN and digest(PACKAGE.read_bytes())==meta["projection_sha256"],"host artifact")
    reference={name:read(name,meta) for name in SHAPES}
    test,images=inputs()
    refused=[]
    for name in VARIANTS:
        try:
            rs.Offline(name)
        except ValueError as err:
            require(str(err)=="optical address mismatch","unexpected failure")
            refused.append(name)
    require(tuple(refused)==VARIANTS,"this audit requires the original cross-dispatch refusal")
    x1,c1,y1=raw_diagnostic()
    require(opt.fingerprint(x1,c1,y1)!=PIN,"this run requires baseline drift")
    loaded={key:ReadOnlyOptical(PACKAGE,key) for key in VARIANTS}
    c,y,x,_=loaded[KEY].optical
    require(np.array_equal(y,y1),"prototype labels differ")
    q=opt.embed(images,"clock")
    result=dict(source={name:digest((HERE/name).read_bytes()) for name in ("projection.py","audit.py")},
        n=N,host=meta,masked=active,original_refusal=refused,raw_key=opt.fingerprint(x1,c1,y1),
        raw_key_delta=differences(x,x1),prototype_delta=differences(c,c1),id_delta=differences(y,y1),
        query_delta=differences(reference["q"],q),cases={},authority="DENY_ALL",executed=False)
    heads={key:field(key) for key in VARIANTS}
    predictions={}
    for case,query,keys,protos in [
        ("loaded",q,x,c),
        ("host_query_replayed",reference["q"],x,c),
        ("unverified_rebuild",q,x1,c1),
        ("unverified_f32",q,x.astype("<f4").astype("<f8"),c.astype("<f4").astype("<f8")),
        ("unverified_q7",q,np.rint(127*x)/127,np.rint(127*c)/127),
    ]:
        checked=case=="loaded"
        obj,pred=comparisons(case,query,keys,protos,y,reference,heads,checked)
        if case.startswith("unverified"):
            require(obj["key"]!=PIN,"lossy or rebuilt input unexpectedly matched")
        result["cases"][case]=obj
        predictions[case]=pred
    for k,module in loaded.items():
        values=module.scores(images)
        h=result["cases"]["loaded"]["heads"][k]
        require(data_hash(values)==h["bytes"],"official and diagnostic scores differ")
        require(module.model_id==meta["heads"][k]["model_id"],"model identity")
        h["record_ids"]=records(values,images,module.model_id)
        h["identical_records"]=h["record_ids"]==meta["heads"][k]["record_ids"]
    # Target labels appear only after all predictions and checks are fixed.
    target=opt.labels(test,N)
    for k in VARIANTS:
        old=reference[k].argmax(1)
        right=old==target
        meta["heads"][k].update(correct=int(right.sum()))
        for case,pred in predictions.items():
            new=pred[k]
            good=new==target
            result["cases"][case]["heads"][k].update(correct=int(good.sum()),
                improved=int((good&~right).sum()),regressed=int((right&~good).sum()))
    return result


def clean():
    # Only this run's explicit list of transient files. Never recurse.
    for name in SHAPES:
        (WORK/(name+".f64")).unlink()
    PACKAGE.unlink()
    MANIFEST.unlink()
    WORK.rmdir()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("phase",choices=("host","masked"))
    parser.add_argument("--manifest")
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    tempfile.tempdir=str(HERE)
    if args.phase=="host":
        WORK.mkdir(mode=0o700,exist_ok=False)
        try:
            host()
        except Exception:
            for name in SHAPES:
                (WORK/(name+".f64")).unlink(missing_ok=True)
            PACKAGE.unlink(missing_ok=True)
            MANIFEST.unlink(missing_ok=True)
            WORK.rmdir()
            raise
    else:
        record=(json.dumps(masked(args.manifest),sort_keys=True,indent=1,allow_nan=False)+"\n").encode()
        clean()
        path=HERE/"RESULTS.json"
        if args.save:
            with path.open("xb") as f:
                f.write(record)
        else:
            require(record==path.read_bytes(),"result mismatch")
        print(path.name,digest(record))
