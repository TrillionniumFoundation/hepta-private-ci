"""Generate all three policies on new innovations after disjoint-configuration fitting."""
import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import numpy as np
import torch

from collect import GAIN, PROGRAM, as_law, build_policy, packet, target_gram
from collect_tree import keep_archive
from cross_public import score
from history_only_controller_v1.forward import complete_history_path, file_sha, write_json
from proper_joint_training_v1.data import TargetTable, fraction
from proper_joint_data_v1.frozen.observable_codec_v3 import read_observation
from run_intervention import configure_model, seeds
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
from learn import ARMS, choose, feature, load


def summary(rows):
    mass=np.array([float(fraction(r["prior"])) for r in rows])
    w=mass/mass.sum();result={}
    for tag in ARMS:
        values=lambda key:np.array([float(r["scores"][tag][key]) for r in rows])
        result[tag]={key:float(w@values(key)) for key in ("R_U","R_RB","credits","text_NLL")}
        for name,key in [("U","U_plugin"),("U_RB","U_RB_plugin")]:
            result[tag][name]=float(1/(w@(1/values(key))))
    return {"groups":len(rows),"prior":float(mass.sum()),"arms":result}


def main(t,retained,study):
    plan=load(study/"PLAN.json")
    p=t/"joint-head-control-v1"
    fitting=study/"fitted"
    params=load(fitting/"PARAMETERS.json")
    frozen=load(fitting/"FROZEN.json")
    posterior=TargetTable(retained/"original-data/qualification")
    model,_=configure_model(retained,load(t/"PLAN.json"))
    heads={}
    for gain in GAIN:
        m=copy.deepcopy(model)
        with torch.no_grad():
            m.emissions["text"].weight.mul_(gain);m.emissions["text"].bias.mul_(gain)
        heads[gain]=m
    fingerprints={k:tensor_digest(v.state_dict()) for k,v in heads.items()}
    templates=[read_observation(posterior.root/f"templates/config-{i:03d}/media")[0] for i in range(64)]
    gram=target_gram(templates)
    hp=p/"solved-v2/FIT-POLICY.json";raw=load(hp);pin=file_sha(hp)
    result=[];out=study/"fresh";out.mkdir(exist_ok=False)
    for number,item in enumerate(frozen):
        assert shutil.disk_usage(out).free>8*2**30
        i=item["index"];g=posterior.post["groups"][i]
        f=params["folds"][item["fold"]]
        assert i in f["test"] and set(g["config_ids"]) <= set(f["test_config"])
        assert set(f["test_config"]).isdisjoint(set(f["fit_config"])|set(f["dev_config"]))
        assert (g["public_sha256"], g["mask"]) == (item["public_sha256"],item["mask"])
        ent=posterior.projections[(g["mask"],g["config_ids"][0])]
        pub={k:torch.from_numpy(v.copy())[None] for k,v in posterior.npz(ent["path"]).items()}
        with torch.no_grad():
            x=feature(model.encode(pub).context.numpy()[0],g["mask"])[None,:]
        choices={k:int(choose(f["rules"][k],x)[0]) for k in ARMS}
        assert choices==item["choices"]
        samples={tag:[] for tag in ARMS}
        with tempfile.TemporaryDirectory(dir=study) as tmp:
            d=Path(tmp);pols={}
            for tag in ARMS:
                a=choices[tag];program=PROGRAM[a//3];gain=GAIN[a%3]
                if program not in pols:
                    pol=build_policy(program,raw,pub,pin);pf=d/(program+".json");write_json(pf,pol.payload())
                    pols[program]=(pol,pf)
                pol,pf=pols[program]
                for j in range(2):
                    stream=seeds(plan,"strict-held-configuration",i,j)
                    leaf=d/f"rep-{j:02d}"/tag
                    with torch.no_grad():
                        _,r=complete_history_path(heads[gain],pub,pol,pf,stream,leaf,
                            {"study":plan["study"],"arm":tag,"public_index":i,"gain":gain,"frozen_choice":a})
                    assert r["owned_streams"]==stream
                    samples[tag].append(packet(leaf))
            ids=[v["representative_config_id"] for v in g["observable_law"]]
            w=np.array([float(fraction(v["weight"])) for v in g["observable_law"]])
            tt=float(w@gram[np.ix_(ids,ids)]@w)
            scores={}
            for tag,data in samples.items():
                scores[tag]=score(as_law(data,1.),[templates[z] for z in ids],w,tt)
                scores[tag]["credits"]=float(np.mean([r["service_account"]["spent_service_credits"] for r,_,_ in data]))
                if tag!="original" and choices[tag]==choices["original"]:
                    assert scores[tag]==scores["original"]
            row={"index":i,"group":item["group"],"mask":g["mask"],"fold":item["fold"],
                 "prior":g["input_mass"],"choices":choices,"scores":scores}
            write_json(d/"SCORE.json",row)
            row["archive"]=keep_archive(d,out/f"group-{i:03d}.tar.gz")
        write_json(out/f"group-{i:03d}.json",row);result.append(row)
        if (number+1)%40==0:print("complete strict groups",number+1,flush=True)
    assert fingerprints=={k:tensor_digest(v.state_dict()) for k,v in heads.items()}
    summary_all=summary(result)
    saved={"all":summary_all,"folds":{str(k):summary([r for r in result if r["fold"]==k]) for k in range(4)},
           "actual_paths":len(result)*6,"actual_media":len(result)*24,"new_independent_seed_pairs":len(result)*2,
           "raw_members":sum(r["archive"]["members"] for r in result),"expanded_bytes":sum(r["archive"]["raw_bytes"] for r in result),
           "compressed_bytes":sum(r["archive"]["bytes"] for r in result),
           "frozen_parameters":file_sha(fitting/"PARAMETERS.json"),"frozen_predictions":file_sha(fitting/"FROZEN.json")}
    write_json(out/"RESULT.json",saved);print(summary_all,flush=True)


if __name__=="__main__":
    main(*(Path(v) for v in sys.argv[1:]))
