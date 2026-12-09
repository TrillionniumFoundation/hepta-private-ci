"""Reissue native terminal media under the registered crossed public and physical controls."""
from pathlib import Path
from fractions import Fraction
import io, json, hashlib, re, sys, tarfile, tempfile, time
import numpy as np
import torch

def digest(b):return hashlib.sha256(b).hexdigest()
def file_hash(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(p):return json.loads(p.read_bytes())
def save(p,x):
    with p.open("x") as f:json.dump(x,f,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(",",":"));f.write("\n")
def tag(b):return torch.load(io.BytesIO(b),weights_only=True,map_location="cpu")
def equal(a,b):return a.dtype==b.dtype and a.shape==b.shape and a.cpu().contiguous().numpy().tobytes()==b.cpu().contiguous().numpy().tobytes()
def seed(domain,i,j,name):
    return int.from_bytes(hashlib.sha256(f"{domain}|frozen-prospective-final|{i}|{j}|{name}".encode()).digest()[:8],"big")>>1

def main(study,source,dataset,plan,dest):
    assert file_hash(plan)=="bb6b8ee6f2b0b19f35426ace7a0e54d558a1281925a00f75bbe5323a70fde870"
    pa=read(plan);pins=pa["frozen_source_pins"]
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
    sys.path.insert(0,str(source))
    from history_only_controller_v1.emission import score_free_emission
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.observable_codec_v3 import read_observation, write_observation, FILES
    fresh=study/"fresh-deployed"; pred=study/"trained"/"FROZEN-560-PREDICTIONS.json";par=study/"trained"/"FOLDS-AND-PARAMETERS.json"
    assert [file_hash(v) for v in (fresh/"RESULT.json",pred,par,study/"PLAN.json")]==[pins[k] for k in ("original_fresh_result","choices","coefficients","original_plan")]
    dom=read(study/"PLAN.json")["seed_domain"];old=read(fresh/"RESULT.json");choices=read(pred);folds=read(par)["folds"]
    assert old["actual_paths"]==4480 and old["new_paired_streams"]==1120
    posterior=dataset/"POSTERIOR.json";assert file_hash(posterior)=="c0694c7a2a2644408be884d76d64ee137238bf81291f3bf9264b4e309f381c23"
    groups=read(posterior)["groups"];assert len(groups)==len(choices)==560
    dest.mkdir();(dest/"groups").mkdir();(dest/"media").mkdir();(dest/"original-index").mkdir()
    (dest/"POSTERIOR.json").write_bytes(posterior.read_bytes());(dest/"PLAN.json").write_bytes(plan.read_bytes())
    targets=[];target_pins=[]
    def deposit(b):
        hx=digest(b);p=dest/"media"/hx
        if not p.exists():
            with p.open("xb") as f:f.write(b)
        return hx
    for i in range(64):
        d=dataset/"templates"/f"config-{i:03d}"/"media";arr,h=read_observation(d)
        assert all(deposit((d/FILES[k]).read_bytes())==v for k,v in h.items())
        targets.append(arr);target_pins.append(h)
    np.savez_compressed(dest/"targets.npz",**{k:np.stack([a[k] for a in targets]) for k in FILES})
    save(dest/"TARGETS.json",target_pins);selected=0;allpaths=0;unique=set();time0=time.monotonic()
    for i,(g,c) in enumerate(zip(groups,choices,strict=True)):
        name=f"group-{i:03d}";q=fresh/(name+".json");a=fresh/(name+".tar.gz");raw=read(q);d=dest/"groups"/name;d.mkdir()
        assert raw["id"]==i and raw["group"]==g["group_id"]==c["group"] and g["public_sha256"]==c["public_sha256"] and raw["choices"]==c["choices"] and raw["choices"]["original"]==4 and g["mask"]==raw["mask"]
        assert i in folds[c["fold"]]["TEST"] and i not in folds[c["fold"]]["FIT"] and i not in folds[c["fold"]]["DEV"]
        assert raw["prior"]==g["input_mass"] and a.stat().st_size==raw["archive"]["bytes"] and file_hash(a)==raw["archive"]["sha256"]
        (dest/"original-index"/(name+".json")).write_bytes(q.read_bytes())
        # Sequential original compressed member scan keeps only actual terminal payloads.
        kept={};nmembers=nbytes=0
        with tarfile.open(a,"r|gz") as t:
            for m in t:
                if not m.isfile():continue
                nmembers+=1;nbytes+=m.size
                if m.name=="SCORE.json":assert json.load(t.extractfile(m))=={k:v for k,v in raw.items() if k!="archive"};continue
                z=re.fullmatch(r"rep-(\d+)/([^/]+)/(PATH\.json|RAW_DECODER\.pt|RAW_EMISSION\.pt|OBSERVATION\.npz|media/[^/]+)",m.name)
                if z:
                    k=(int(z[1]),z[2]);h=kept.setdefault(k,{});assert z[3] not in h;h[z[3]]=t.extractfile(m).read()
        assert nmembers==raw["archive"]["members"] and nbytes==raw["archive"]["raw_bytes"],(i,nmembers,nbytes,raw["archive"])
        assert set(kept)=={(j,s) for j in range(2) for s in ("original","fixed","mask","encoder")}
        arrays={};manifest=[];public={}
        for (j,arm),payload in sorted(kept.items()):
            r=json.loads(payload["PATH.json"]);h0=r["media_sha256"];owned=r["owned_streams"]
            expected={"emission_seed":seed(dom,i,j,"emission"),"policy_seed":seed(dom,i,j,"policy"),"core_seeds":[seed(dom,i,j,"core-"+str(n)) for n in range(3)]}
            assert owned==expected
            if arm=="original":assert (i,j) not in unique;unique.add((i,j))
            assert digest(payload["RAW_DECODER.pt"])==r["decoder"]["file_sha256"] and digest(payload["RAW_EMISSION.pt"])==r["emission"]["file_sha256"] and digest(payload["OBSERVATION.npz"])==r["observation_npz_sha256"]
            assert set(h0)==set(FILES) and all(digest(payload["media/"+v])==h0[k] for k,v in FILES.items())
            public[arm,j]=h0
            info={"arm":arm,"rep":j,"parent_archive":raw["archive"]["sha256"],"parent_path":digest(payload["PATH.json"]),"raw_decoder":r["decoder"]["file_sha256"],"raw_emission":r["emission"]["file_sha256"],"history":r["history_word"],"credits":r["service_account"]["spent_service_credits"],"rng":owned,"old_media":h0}
            allpaths+=1
            if arm in ("original","encoder"):
                with np.load(io.BytesIO(payload["OBSERVATION.npz"]),allow_pickle=False) as zz:ob={k:zz[k] for k in zz}
                dec=tag(payload["RAW_DECODER.pt"]);em=tag(payload["RAW_EMISSION.pt"])
                outputs={}
                for variant,gain in (("one",1.),("seven_eighths",.875)):
                    gen=torch.Generator(device="cpu").manual_seed(owned["emission_seed"])
                    assert equal(gen.get_state(),em["rng_before"])
                    copied={**dec,"audio":dec["audio"]*gain}
                    now=score_free_emission(copied,gen)
                    assert equal(gen.get_state(),em["rng_after"]) and all(equal(p,x) for p,x in zip(now["text_probabilities"],em["text_probabilities"],strict=True))
                    controls=("video","image") if gain!=1 else ("video","image","audio")
                    assert all(equal(now["raw_latents"][k],em["raw_latents"][k]) and equal(now["sampled"][k],em["sampled_pre_codec_values"][k]) for k in controls)
                    assert equal(now["sampled"]["text"],em["sampled_pre_codec_values"]["text"])
                    with tempfile.TemporaryDirectory() as td:
                        mp=Path(td)/"media";obs,h=write_observation(now["observation"],mp)
                        for k,v in FILES.items():
                            bb=(mp/v).read_bytes()
                            assert deposit(bb)==h[k]
                            if gain==1 or k!="audio":assert bb==payload["media/"+v] and np.array_equal(obs[k],ob[k])
                        outputs[variant]=h
                    prefix=f"{arm}_{j}"
                    arrays[prefix+"_"+variant+"_audio"]=obs["audio"]
                info["new_media"]=outputs["seven_eighths"];assert outputs["one"]==h0
                for k in ("image","video","text"):arrays[prefix+"_"+k]=ob[k]
                for n in (0,1):arrays[prefix+f"_p{n}"]=em["text_probabilities"][n].numpy()
                selected+=1
            manifest.append(info)
        for j in range(2):
            if raw["choices"]["encoder"]==4:assert public["original",j]==public["encoder",j]
        np.savez_compressed(d/"TERMINALS.npz",**arrays)
        save(d/"ORIGINS.json",{"group":i,"archive_sha256":file_hash(a),"old_result_sha256":file_hash(q),"arrays_sha256":file_hash(d/"TERMINALS.npz"),"paths":manifest})
        if i%40==39:print("complete",i+1,"selected",selected,"seconds",round(time.monotonic()-time0,2),flush=True)
    assert allpaths==4480 and selected==2240 and len(unique)==1120
    blobfiles=list((dest/"media").iterdir());assert all(file_hash(p)==p.name for p in blobfiles)
    save(dest/"RESULT.json",{"groups":560,"source_paths":allpaths,"selected_paths":selected,"reissued_4modal_bundles":selected*2,"owned_seed_pairs":len(unique),"source":file_hash(Path(__file__)),"plan":file_hash(plan),"actual_seconds":time.monotonic()-time0,"distinct_media_blobs":len(blobfiles),"torch":str(torch.__version__),"numpy":np.__version__,"new_neural_forwards":0,"new_backward_or_optimizer":0,"sampled_original_artifacts_verified":True})
if __name__=="__main__":
    with torch.no_grad():main(*(Path(a) for a in sys.argv[1:]))
