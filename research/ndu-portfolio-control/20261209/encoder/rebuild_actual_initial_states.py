"""Independent reconstruction from original public NPZ and pre-task weight packets.
Implements the published encoder equations with extended-precision array arithmetic.
No author encoder routine, model constructor, differentiation or optimizer is called.
"""
import io,sys,json,hashlib
from pathlib import Path
import numpy as np
import torch

def sha(b):return hashlib.sha256(b).hexdigest()

def main(root,out):
    if not __debug__:raise RuntimeError("assertion checking required")
    torch.set_num_threads(1)
    assert np.finfo(np.longdouble).nmant>=63
    assert sha((root/"VERIFIED.json").read_bytes())=="1c3c6fb00c5a92a1f3b101e42f3d0a9ef0aa75fed29e507b21d06bd358b8a05d"
    retained=root/"retained";inv=(retained/"ALL_RETAINED_FILES.json").read_bytes()
    assert sha(inv)=="0274077db9f171739fdfb6e7991f0da97295cfd1950c2392f2402b537026ff1f"
    table=json.loads(inv)["files"]
    def raw(p):
        assert p.is_relative_to(retained) and not p.is_symlink()
        name=p.relative_to(retained).as_posix();v=p.read_bytes()
        assert {"bytes":len(v),"sha256":sha(v)}==table[name]
        return v
    def packet(p):return torch.load(io.BytesIO(raw(p)),map_location="cpu",weights_only=True)
    def arrays(p):
        with np.load(io.BytesIO(raw(p)),allow_pickle=False) as z:return {k:z[k].copy() for k in z}
    ctr=retained/"science/source/experiments/multimodal_output_portfolio/joint_hepta_20261029"
    for n,pin in [("model.py","dcc20924b31d5bae40609c67b464f0662c0e6c492ba8500e14326b09ec29555e"),("hepta_core.py","54c2e9724f6cb924582451bea907d671fe510963879117dd5f00cf4e95f1e978"),("model_v3.py","edabac8d4050737483a87a13a47f0b76a5953c405866ac1c1d0236cf2e4fdc44"),("sampled_model_v3.py","6060de942efb9a459f95ad7ff99bf341942f5ec60fe4a627fb3ffe7be47b1980")]:assert sha(raw(ctr/n))==pin
    q=retained/"qualification";tasks=sorted(q.rglob("TASK.json"));assert len(tasks)==8 and not out.exists();out.mkdir()
    records=[];errs={k:0.0 for k in ("context","shared","slots","core_content")};nvals=0;zero=0;nonzero=0;maxval=0.
    for taskfile in tasks:
        td=taskfile.parent;rel=td.relative_to(q);slot=q/rel.parts[0]
        prov=json.loads(raw(td/"INPUT_PROVENANCE.json"));t=json.loads(raw(taskfile))
        assert not prov["private_config_or_posterior_passed_to_model"] and prov["public_sha256"]==t["public_sha256"]
        src=retained/"original-data/qualification"/prov["public_path"];pub,official=arrays(td/"PUBLIC.npz"),arrays(src)
        keys={"image","audio","video","tokens","image_mask","audio_mask","video_mask"}
        assert set(pub)==set(official)==keys
        for k in keys:assert pub[k].dtype==official[k].dtype and np.array_equal(pub[k],official[k])
        if rel.parts[1]=="evaluation":wp=slot/"FINAL_RESTORED_LIVE.pt";wk="model";assert not t["training"]
        else:
            ix=int(rel.parts[1].split("-")[1]);assert ix==t["case"]["index"] and t["training"]
            ordered=json.loads(raw(slot/"PLAN.json"))["cases"]
            ids=[case["index"] for case in ordered];pos=ids.index(ix)
            assert len(set(ids))==len(ids)==3 and ordered[pos]["case_id"]==t["case"]["case_id"]
            wp=slot/"INITIAL.pt" if pos==0 else slot/("update-%03d"%ids[pos-1])/"POST_UPDATE.pt";wk="model" if pos==0 else "parameters"
        B=packet(wp)[wk];DT=np.longdouble
        names=("image_encoder.0","audio_encoder.0","video_encoder.0","encoder_fusion.0","initial_slots")
        expected={n+"."+k for n in names for k in ("weight","bias")}|{"token_encoder.weight"}
        W={k:B[k].numpy().astype(DT) for k in expected};assert all(np.isfinite(v).all() for v in W.values())
        def lin(k,x):return x@W[k+".weight"].T+W[k+".bias"]
        def cat(a,b):return np.concatenate((a,b),axis=0).astype(DT)
        image=np.tanh(lin("image_encoder.0",cat(pub["image"],pub["image_mask"]).reshape(1,-1)))
        frames=np.concatenate((pub["video"],pub["video_mask"]),axis=1).astype(DT).reshape(4,-1)
        vf=np.tanh(lin("image_encoder.0",frames)).reshape(1,-1)
        video=np.tanh(lin("video_encoder.0",vf))
        audio=np.tanh(lin("audio_encoder.0",cat(pub["audio"],pub["audio_mask"]).reshape(1,-1)))
        text=W["token_encoder.weight"][pub["tokens"]].mean(axis=0).reshape(1,-1)
        context=np.tanh(lin("encoder_fusion.0",np.concatenate((image,audio,video,text),axis=-1)))
        slots=np.tanh(lin("initial_slots",context)).reshape(1,4,32);content=np.tanh(context)
        expect={"context":context,"shared":context,"slots":slots,"core_content":content};paths=sorted(td.rglob("PATH.json"));assert len(paths)==4
        rec=[]
        for f,tr in zip(paths,t["paths"]):
            pin=raw(f);assert sha(pin)==tr["path_sha256"];pr=json.loads(pin);pt=f.parent/pr["initial_state"]["path"]
            assert sha(raw(pt))==pr["initial_state"]["file_sha256"]
            ini=packet(pt); core=ini["core"];assert len(core)==1 and set(core[0])=={"content","voltage","adaptation","event"}
            assert ini["steps"]==ini["content_revision"]==ini["core_transition_count"]==0 and not ini["stopped"]
            assert set(ini["public_input"])==keys
            for k in keys:assert np.array_equal(pub[k][None],ini["public_input"][k].numpy())
            actual={k:ini[k].numpy() for k in ("context","shared","slots")};actual["core_content"]=core[0]["content"].numpy()
            err={}
            for k,v in expect.items():
                a=actual[k]
                assert a.shape==v.shape and a.dtype==np.float64 and np.isfinite(a).all()
                err[k]=float(np.max(np.abs(a.astype(DT)-v)))
                errs[k]=max(errs[k],err[k]);nvals+=a.size
            for v in [core[0][k] for k in ("voltage","adaptation","event")]+[ini["feedback"]]:
                a=v.numpy();assert np.isfinite(a).all() and np.all(a==0);zero+=a.size
            assert np.array_equal(actual["context"],actual["shared"])
            nonzero+=int(np.count_nonzero(actual["core_content"]));maxval=max(maxval,float(np.abs(actual["core_content"]).max()))
            rec.append(dict(path=f.relative_to(q).as_posix(),initial_file_sha256=sha(raw(pt)),maximum_errors=err))
        records.append(dict(task=taskfile.relative_to(q).as_posix(),public_sha256=t["public_sha256"],weight_packet=wp.relative_to(q).as_posix(),weight_file_sha256=sha(raw(wp)),paths=rec))
    assert len(records)==8 and sum(len(v["paths"]) for v in records)==32 and nvals==7168 and zero==3168
    # A prospective numerical-parity threshold; not a universal FP error theorem.
    ok=max(errs.values())<=1e-12 and nonzero>0
    r=dict(schema="hepta.encoder-initial-state.extended-precision-reconstruction.v1",passed=ok,reference_threshold=1e-12,maximum_absolute_error=errs,
           contexts=8,paths=32,nonzero_first_content_scalars=nonzero,total_first_content_scalars=1024,first_content_max_abs=maxval,compared_nonzero_eligible_scalars=nvals,
           exact_zero_electrical_and_feedback_scalars=zero,extended_precision_mantissa=np.finfo(np.longdouble).nmant,
           reference_encoder_evaluations=8,author_model_calls=0,model_instantiations=0,optimizer_updates=0,new_media=0,source_sha256=sha(Path(__file__).read_bytes()),records=records)
    (out/"RESULT.json").write_text(json.dumps(r,indent=2,sort_keys=True,default=int)+"\n")
    print(json.dumps({k:v for k,v in r.items() if k!="records"},sort_keys=True,default=int));assert ok

if __name__=="__main__":main(*map(Path,sys.argv[1:]))
