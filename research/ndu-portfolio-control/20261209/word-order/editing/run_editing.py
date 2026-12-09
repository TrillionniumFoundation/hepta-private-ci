"""Produce and reread all predeclared editing-study outputs."""
import argparse
import hashlib
import io
import json
import math
import platform
import sys
import tarfile
import time
import traceback
from pathlib import Path
import numpy as np
import torch
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
from proper_joint_data_v1.frozen.observable_codec_v3 import read_observation,write_observation
from proper_joint_data_v1.frozen.joint_kernel_v4 import kernel
from editor import compose,encode_and_stop,encode_memory,fit,fit_fixed,public_grammar,slot_view,test_action
import study as original


def record(path,obj):
    path.write_text(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n")


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run():
    p=argparse.ArgumentParser()
    for k in ("owner","source","data","grid","previous"):
        p.add_argument("--"+k,type=Path,required=True)
    args=p.parse_args()
    o=args.owner/"actual"
    o.mkdir(exist_ok=False)
    plan=json.loads((args.owner/"PLAN.json").read_bytes())
    begin,cpu=time.monotonic(),time.process_time()
    def verify():
        assert sha(Path(original.__file__))=="247d6692d17d5c44c73edbd416ac779228463f497141b5b01569da2b88f358a3"
        manifest=args.source/"HISTORY_CONTROLLER_SOURCE_MANIFEST.json"
        assert sha(manifest)==plan["sources"]["history_manifest"]
        source=json.loads(manifest.read_bytes())["files"]
        source["experiments/multimodal_output_portfolio/joint_hepta_20261029/model.py"]=plan["sources"]["patched_model"]
        for key,pin in source.items(): assert sha(args.source/key)==pin,key
        assert sha(args.previous.parent/"word-order-grid-study-source-v1.tar.xz")==plan["sources"]["previous_study_source"]
    try:
        verify()
        torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
        assert not torch.is_grad_enabled()
        record(o/"START.json",{"plan":sha(args.owner/"PLAN.json"),"python":platform.python_version(),"torch":str(torch.__version__),
                               "numpy":np.__version__,"threads":1,"interop":1,"deterministic":True})
        model,import_receipt=original.load_model(args.data,plan["sources"]["slot00_final_checkpoint"])
        record(o/"IMPORT.json",import_receipt)
        before=tensor_digest(model.state_dict())
        clips=original.load_arrays(args.grid,plan["sources"]["grid_sequence_archive"])
        memories={}; targets={}; potential={}; private_rows=[]; memory_rows=[]
        for i,(name,arr) in enumerate(clips):
            banks=[]; errors=[]
            for k in (1,4):
                assert np.all(arr["audio_mask"][k]==1)
                mem,error=encode_memory(arr["video"][k],arr["audio"][k]); banks.append(mem);errors.append(error)
            memories[i]=banks
            (o/"memory").mkdir(exist_ok=True)
            np.savez_compressed(o/"memory"/(name+".npz"),source_video=arr["video"][[1,4]],source_audio=arr["audio"][[1,4]],source_mask=arr["audio_mask"][[1,4]],
                    stored_video=np.stack([s[0] for s in banks]),stored_pcm=np.stack([s[1] for s in banks]))
            memory_rows.append({"clip":name,"pcm_max_abs":errors,"sha":sha(o/"memory"/(name+".npz"))})
            for act in (0,1):
                ref=original.make_target(arr,act)
                targets[i,act],tsha=write_observation(ref,o/"targets"/name/str(act))
                potential[i,act],psha=write_observation(compose(banks,act),o/"available-operators"/name/str(act))
                private_rows.append({"clip":name,"operation":act,"target":tsha,"potential":psha})
        record(o/"MEMORIES.json",memory_rows); record(o/"EXTERNAL_TARGETS_AND_PUBLIC_OPERATORS.json",private_rows)
        cache={}; paths=[]
        for arm in ("mean","linear_position"):
            model.set_token_pooling(arm)
            for i,(name,arr) in enumerate(clips):
                for order in (0,1):
                    tokens=[27,93] if order==0 else [93,27]
                    left,right=[slot_view(arr["video"][k],arr["audio"][k],arr["audio_mask"][k],tokens) for k in (1,4)]
                    for role in ("FIT","TEST"):
                        for rep in range(3):
                            v,receipt=encode_and_stop(model,left,right,role,i,rep)
                            cache[arm,i,order,role,rep]=v
                            paths.append({"arm":arm,"clip":name,"clip_index":i,"order":order,"role":role,"rep":rep,**receipt})
        record(o/"PATHS.json",paths)
        np.savez_compressed(o/"TWO_SLOT_STATES.npz",states=np.stack(list(cache.values())))
        fits=[];rows=[]; arms=("learned_mean","learned_position","best_fixed_schedule","public_grammar")
        names=[c[0] for c in clips]
        for held,(name,arr) in enumerate(clips):
            candidates={}
            ik=[(i,j,r) for i in range(11) if i!=held for j in (0,1) for r in range(3)]
            # All condition labels and both payoffs below come only from ten fitting clips.
            yy=np.asarray([j for i,j,r in ik]); risk=np.asarray([[1/(1+kernel(potential[i,a],targets[i,j])-.008) for a in (0,1)] for i,j,r in ik])
            for rule,arm in ((arms[0],"mean"),(arms[1],"linear_position"),(arms[2],"mean")):
                if rule==arms[2]:
                    fitted=fit_fixed(risk)
                else:
                    xx=np.stack([cache[arm,i,j,"FIT",r][3] for i,j,r in ik])
                    fitted=fit(xx,yy,risk)
                candidates[rule]=fitted
                fits.append({"policy":rule,"heldout":name,"training_rows":[(names[i],j,r) for i,j,r in ik],
                             "fit_moments_for_actions":risk.tolist(),"model":fitted})
            for j in (0,1):
                tokens=slot_view(arr["video"][1],arr["audio"][1],arr["audio_mask"][1],[27,93] if j==0 else [93,27])["tokens"][0].tolist()
                for rep in range(3):
                    for rule in arms:
                        if rule=="public_grammar": a=public_grammar(tokens)
                        elif rule=="best_fixed_schedule": a=candidates[rule]["selected"]["value"]
                        else:
                            st=cache["mean" if rule=="learned_mean" else "linear_position",held,j,"TEST",rep][3]
                            a=test_action(st,candidates[rule])
                        memory_out=compose(memories[held],a)
                        path=o/"delivered"/rule/name/str(j)/str(rep)
                        dec,pins=write_observation(memory_out,path)
                        again,pins2=read_observation(path)
                        assert pins==pins2 and original.obs_digest(dec)==original.obs_digest(again)
                        target=targets[held,j]
                        matches={m:bool(np.array_equal(again[m],target[m])) for m in target}
                        sc=original.score(again,target,targets[held,1-j])
                        kk=kernel(again,target)
                        units=8 if rule.startswith("learned") else 6
                        rows.append({"policy":rule,"clip":name,"order":j,"rep":rep,"chosen":int(a),"cost_units":units,
                            "bit_correct":j==a,"exact_modalities":matches,"all_exact":all(matches.values()),
                            "physical_order":sc["physical_win"],"all_physical_wins":sc["all_physical_win"],
                            "quality":kk,"matched_W":1/(1+kk-.008),"actual_price_W":1/(1+kk-.001*units),"media_sha":pins})
        assert len(rows)==264 and len(fits)==33 and len(paths)==264
        record(o/"POLICIES.json",fits);record(o/"DELIVERIES.json",rows)
        summaries={}
        for rule in arms:
            group=[v for v in rows if v["policy"]==rule]
            def avg(key): return math.fsum(float(v[key]) for v in group)/len(group)
            units=group[0]["cost_units"]
            W,Wcost=avg("matched_W"),avg("actual_price_W")
            summaries[rule]={"N":len(group),"bit_correct":sum(v["bit_correct"] for v in group),"exact_joint_deliveries":sum(v["all_exact"] for v in group),"modal_exact":{m:sum(v["exact_modalities"][m] for v in group) for m in ("image","audio","video","text")},
                "physical_order_accuracy":avg("physical_order"),"all_three_physical_wins":sum(v["all_physical_wins"] for v in group),
                "mean_joint_kernel":avg("quality"),"matched_W":W,"matched_U":1/W,"matched_upper":1.992,
                "actual_price_W":Wcost,"actual_price_U":1/Wcost,"actual_price_upper":2-.001*units}
        assert sha(args.grid)==plan["sources"]["grid_sequence_archive"] and tensor_digest(model.state_dict())==before
        assert not any(t.grad is not None for t in model.parameters())
        verify()
        record(o/"RESULT.json",{"status":"complete","population":{"clips":11,"single_slot_encodes":528,"fused_paths":264,"content_core_transitions":528,"stops":264,
                        "trained_gates":22,"fixed_fits":11,"heldout_bundles":264,"heldout_media":1056,"auxiliary_media":176,
                        "gaussian_open_generation_calls":0,"autograd_calls":0,"optimizer_steps":0},
                "summaries":summaries,"max_pcm_error":max(max(v["pcm_max_abs"]) for v in memory_rows),"cpu_seconds":time.process_time()-cpu,
                "wall_seconds":time.monotonic()-begin,"original_weight_sha":before,"scope":"given two supplied GRID slots and declared edit grammar; fixed copy operators and fitted order choice; no unsupplied content generation"})
        files={p.relative_to(o).as_posix():{"bytes":p.stat().st_size,"sha256":sha(p)} for p in sorted(o.rglob("*")) if p.is_file()}
        record(o/"ALL_FILES.json",files)
    except Exception:
        (o/"FAILED.txt").write_text(traceback.format_exc())
        raise


if __name__=="__main__":
    with torch.no_grad():
        run()
