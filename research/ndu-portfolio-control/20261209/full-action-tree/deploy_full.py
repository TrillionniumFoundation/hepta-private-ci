"""Compile both frozen schedules to the native ABI, replay matched seeds and sample fresh paths."""
import hashlib
import json
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path
import sys

import numpy as np
import torch
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
from history_only_controller_v1.forward import complete_history_path,file_sha,write_json
from history_only_controller_v1.policy import FrozenHistoryPolicy,POLICY_DENOMINATOR,all_histories
from proper_joint_data_v1.frozen.observable_codec_v3 import read_observation
from run_intervention import configure_model,seeds
from tree_model import canonical,quantized_kernel


def compile_table(frozen,kind,public,identity):
    table={}
    for h in all_histories():
        word=frozen["best_static_word"]
        if kind=="feedback":
            a=frozen["complete_empirical_policy_on_observed_nodes"].get(canonical(h.word),"stop")
        else:
            a=word[len(h.word)] if len(h.word)<len(word) else "stop"
        legal=h.legal_actions()
        assert a in legal
        table[h.key]={"actions":list(legal),"numerators":[POLICY_DENOMINATOR*int(x==a) for x in legal]}
    abi={"schema":"hepta.general-history-law.integer-policy.v1","bits":48,"denominator":str(POLICY_DENOMINATOR),"rows":table}
    policy=FrozenHistoryPolicy.from_solver_table(tensor_digest(public),abi,{"lambda":"1/4","source_policy":identity,"arm":kind})
    assert policy.solver_table()==abi
    return policy


def evaluate(paths,target):
    groups=defaultdict(list)
    for j,(path,obs) in enumerate(paths):
        for i in range(len(path["history_word"])+1):
            h=tuple(tuple(r) for r in path["history_word"][:i])
            groups[h].append(j)
    values={}
    kt=[quantized_kernel(obs,target) for _,obs in paths]
    for h in sorted(groups,key=len,reverse=True):
        ids=groups[h]
        next_choices={("stop" if len(paths[j][0]["history_word"])==len(h) else paths[j][0]["history_word"][len(h)][0]) for j in ids}
        assert len(next_choices)==1
        a=next_choices.pop()
        if a=="stop":
            values[h]=sum(1/(1+kt[j]+F(190-paths[j][0]["service_account"]["spent_service_credits"],760)) for j in ids)/len(ids)
        else:
            mean=sum(F(len(groups[ch]),len(ids))*v for ch,v in values.items() if ch[:-1]==h and ch[-1][0]==a)
            values[h]=mean/(1+mean/16)
    n=len(paths)
    pairs=sum(quantized_kernel(paths[i][1],paths[j][1]) for j in range(n) for i in range(j))
    R=(n+2*pairs)/(n*n)-2*sum(kt)/n+1
    costs=[p["service_account"]["spent_service_credits"] for p,_ in paths]
    return dict(W=float(values[()]),U=float(1/values[()]),R=float(R),mean_credits=sum(costs)/n,maximum_credits=max(costs),
                stopped_lengths=dict(Counter(len(p["history_word"]) for p,_ in paths)),observed_nodes=len(groups))


def run(study,retained,root):
    frozen_file=root/"fit-v1/POLICY-1-4.json"
    frozen=json.loads(frozen_file.read_bytes())
    tree_plan=json.loads((root/"PLAN.json").read_bytes())
    protocol=json.loads((study/"DEPLOY_PLAN.json").read_bytes())
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    model,_=configure_model(retained,tree_plan)
    initial=tensor_digest(model.state_dict())
    data=retained/"original-data/qualification"
    with np.load(data/tree_plan["input"],allow_pickle=False) as f:
        public={k:torch.from_numpy(f[k].copy())[None] for k in f.files}
    target,_=read_observation(data/"templates/config-000/media")
    words=json.loads((root/"run/words.json").read_bytes())
    out=study/"real"
    out.mkdir(exist_ok=False)
    programs={}
    for kind in ("feedback","static"):
        pol=compile_table(frozen,kind,public,file_sha(frozen_file))
        file=out/f"POLICY-{kind}.json"
        write_json(file,pol.payload())
        programs[kind]=(pol,file)
    result={}
    for fold,count in [("matched",16),("fresh",64)]:
        all_paths={k:[] for k in programs}
        fallback=Counter()
        for j in range(count):
            matched=fold=="matched"
            stream=seeds(tree_plan,"test",j,0) if matched else seeds(protocol,"fresh",j,0)
            if matched:
                original=root/"run/test"/f"seed-{j:02d}-observations.npz"
                rec=json.loads((root/"run/test"/f"seed-{j:02d}.json").read_bytes())
                assert rec["stream"]==stream and file_sha(original)==rec["observations_sha256"]
                with np.load(original,allow_pickle=False) as f:
                    ref={k:f[k].copy() for k in f.files}
            for kind,(policy,file) in programs.items():
                path=out/fold/f"seed-{j:02d}"/kind
                with torch.no_grad():
                    _,receipt=complete_history_path(model,public,policy,file,stream,path,
                          {"experiment":protocol["study"],"arm":kind,"parent_sha":file_sha(frozen_file)})
                obs,pins=read_observation(path/"media")
                assert pins==receipt["media_sha256"]
                actual=receipt["history_word"]
                if kind=="feedback":
                    fallback[kind]+=sum(canonical(actual[:i]) not in frozen["complete_empirical_policy_on_observed_nodes"] for i in range(len(actual)+1))
                if matched:
                    ix=words.index([a for a,b in actual])
                    record=rec["records"][ix]
                    assert [b for a,b in actual]==record["events"] and record["cost"]==receipt["service_account"]["spent_service_credits"]
                    assert all(np.array_equal(val,ref[k][ix]) for k,val in obs.items())
                all_paths[kind].append((receipt,obs))
        result[fold]={k:evaluate(rows,target) for k,rows in all_paths.items()}
        result[fold]["fallback_history_visits"]=dict(fallback)
        print(fold,result[fold],flush=True)
    assert initial==tensor_digest(model.state_dict())
    files={p.relative_to(out).as_posix():{"sha256":file_sha(p),"bytes":p.stat().st_size} for p in sorted(out.rglob("*")) if p.is_file()}
    assert sum(k.endswith("/PATH.json") for k in files)==160 and sum("/media/" in k for k in files)==640
    write_json(out/"ORIGINALS.json",files)
    write_json(out/"RESULT.json",{"status":"complete","paths":160,"media":640,"fresh_independent_seeds":64,
               "original_files":len(files),"original_bytes":sum(v["bytes"] for v in files.values()),
               "index_sha256":file_sha(out/"ORIGINALS.json"),"parent_policy_sha256":file_sha(frozen_file),"results":result})


if __name__=="__main__":
    run(*(Path(v) for v in sys.argv[1:]))
