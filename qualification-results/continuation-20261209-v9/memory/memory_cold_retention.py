"""Run the existing count-memory implementation under two chronological admissions."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import traceback

sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify_software_credit import canonical,cost,difference,put,sha
from perc_literal_grounding import substitute,grounded

OLD={"affine_clip","interval_count","stable_unique","window_sum"}
MODES=("normalized","binding_guarded")

def inputs(path):
    return json.loads(path.read_bytes())

def main(mode,repo,prior,out):
    sys.path.insert(0,str(repo))
    from experiments.verification_cell_verify1 import model_protocol as mp,software_tasks as tasks,software_memory_policy as pol
    start=cost()
    if mode=="all":
        out.mkdir(mode=0o700)
        stages=[]
        for phase in ("initial","extend","test"):
            at=cost()
            cmd=[sys.executable,"-I","-B",str(Path(__file__).resolve()),phase,"--repo",str(repo),"--prior",str(prior),"--out",str(out)]
            resp=subprocess.run(cmd,capture_output=True,text=True,timeout=90)
            stages.append({"phase":phase,"returncode":resp.returncode,"stdout":resp.stdout,"stderr":resp.stderr,"elapsed":difference(at)})
            put(out/(phase+"-PROCESS.json"),stages[-1])
            if resp.returncode:
                raise RuntimeError("failed stage "+phase+" "+resp.stderr[-1000:])
        result=inputs(out/"OBSERVATIONS.json")
        result.update(stages=stages,total_cost=difference(start),inherited_actual_training_programs=96,source_identity=pol.source_identity(),adoption=False)
        print(json.dumps({"result_sha256":put(out/"RESULT.json",result),"summary":result["summary"]}),flush=True)
        return
    if mode in ("initial","extend"):
        pr=inputs(prior/"RESULT.json")
        seal_raw=(prior/"BEFORE-OUTCOMES.json").read_bytes(); obs_raw=(prior/"ORIGINALS.json").read_bytes()
        assert sha((prior/"RESULT.json").read_bytes())=="790a1a5880708887252b9b9ed4999c785a13f1bf517bc440dfc59aa14a478474"
        assert sha(seal_raw)==pr["predecision_sha256"] and sha(obs_raw)==pr["oracle_sha256"]
        cohort=json.loads(seal_raw)["original_inputs"];archive=json.loads(obs_raw)
        assert archive["prior"]==sha(seal_raw) and len(cohort)==len(archive["oracle"])==48
        m={s:pol.BoundMemory(s) if mode=="initial" else pol.BoundMemory.restore(inputs(out/("initial-"+s+".json"))) for s in MODES}
        count=0
        for k,(pair,obs) in enumerate(zip(cohort,archive["oracle"],strict=True)):
            if (pair[0]["family"] in OLD)!=(mode=="initial"):continue
            for case,outcome in zip(pair,obs,strict=True):
                # Derived training view, with the bytes of the earlier oracle observation unchanged.
                train=dict(case,split="train",source_group="admitted-prior-literal-panel/"+str(k))
                feedback=pol.exact_observation(train,outcome)
                for mem in m.values():mem.observe(feedback)
                count+=1
        assert count==(64 if mode=="initial" else 32)
        for name,mem in m.items():
            raw=mem.snapshot(); assert len(raw["training_records"])==(64 if mode=="initial" else 96)
            put(out/(mode+"-"+name+".json"),raw)
        print(json.dumps({"pid":os.getpid(),"admitted":count,"stored":[len(x.records) for x in m.values()],"cost":difference(start)}),flush=True)
        return
    assert mode=="test"
    restored={}
    for epoch in ("initial","extend"):
        for name in MODES:
            snap=inputs(out/(epoch+"-"+name+".json"));mem=pol.BoundMemory.restore(snap)
            assert mem.snapshot()==snap
            restored[epoch+"_"+name]=mem
    rng=random.Random(int.from_bytes(hashlib.sha256(b"hepta-mem-cold-20261209").digest()[:8],"little"))
    pairs=[]; decisions=[]
    for family,builder in tasks.BUILDERS.items():
        for group in range(8):
            task=builder(rng,320+group)
            first=task["sources"][0];second=substitute(family,first,task["parameters"])
            pair=[]
            for source in (first,second):
                public={"schema":"hepta.software-view.v1","context":tasks.CONTEXTS[family],"specification":task["spec"],"source":source}
                pair.append({"public":public,"task_id":mp.digest(public),"family":family,"inputs":task["inputs"],"parameters":task["parameters"]})
            random.Random(int(sha(canonical(["hepta-mem-cold-20261209-order",family,group])),16)).shuffle(pair)
            pub=[{"task_id":r["task_id"],"public":r["public"]} for r in pair]
            choices={k:pol.select(mem,pub) for k,mem in restored.items()}
            ids=[x["task_id"] for x in pub]
            ground=[grounded(x["public"]["source"],x["public"]["specification"])[0] for x in pub]
            decisions.append({"family":family,"group":group,"stratum":"old" if family in OLD else "new","choices":choices,
                "sha_choice":min(range(2),key=ids.__getitem__),"ground_choice":min(range(2),key=lambda j:(-ground[j],ids[j]))})
            pairs.append(pair)
    seal=put(out/"BEFORE-TEST-OUTCOME.json",{"protocol":"5763e31498a937f2057b34444fed358e74e3fe5c",
          "pid":os.getpid(),"pairs":pairs,"decisions":decisions,"new_outcomes":0,"snapshots":{k:mp.digest(m.snapshot()) for k,m in restored.items()}})
    receipts=[];labels=[]
    for pair in pairs:
        obs=[tasks.execute(c) for c in pair]
        assert all(o["returncode"]==0 and o["task_id"]==c["task_id"] for o,c in zip(obs,pair))
        receipts.append(obs);labels.append([int(not o["goal_error"]) for o in obs])
    sealed=put(out/"TEST-ORIGINALS.json",{"prior_seal":seal,"receipts":receipts})
    summary={}
    for stratum in ("old","new"):
        ix=[i for i,r in enumerate(decisions) if r["stratum"]==stratum]
        report={}
        for k in restored:
            score=sum(labels[i][decisions[i]["choices"][k]["selected_index"]] for i in ix)
            eligible=sum(decisions[i]["choices"][k]["eligible"] for i in ix)
            decisions_count=dict(Counter(decisions[i]["choices"][k]["decision"] for i in ix))
            report[k]={"first_correct":score,"eligible":eligible,"original_decisions":decisions_count}
        for name in MODES:
            common=0; known_equal=0; known_total=0
            for i in ix:
                ac=decisions[i]["choices"]["initial_"+name];bc=decisions[i]["choices"]["extend_"+name]
                common+=ac["selected_index"]==bc["selected_index"]
                for a,b in zip(ac["forecasts"],bc["forecasts"]):
                    if a["known"]:
                        known_total+=1;known_equal+=a["score"]==b["score"]
            report[name+"_paired"]={"identical_rankings":common,"known_score_equal":known_equal,"known_score_total":known_total}
        report.update(n=len(ix),sha_correct=sum(labels[i][decisions[i]["sha_choice"]] for i in ix),
                      grounded_correct=sum(labels[i][decisions[i]["ground_choice"]] for i in ix))
        summary[stratum]=report
    gates={}
    for s in MODES:
        old,new=summary["old"],summary["new"];doc=old[s+"_paired"]
        gates[s]={"retention":doc["identical_rankings"]==old["n"] and doc["known_score_equal"]==doc["known_score_total"] and doc["known_score_total"]>0,
                  "acquisition":new["extend_"+s]["first_correct"]>new["initial_"+s]["first_correct"] and old["extend_"+s]["first_correct"]>=old["initial_"+s]["first_correct"]}
    info={"summary":summary,"gates":gates,"sources":pol.source_identity(),"oracle_sha256":sealed,"frozen_sha256":seal,"cold_test_pid":os.getpid(),
          "new_program_executions":96,"checked_inputs":sum(o["checked_cases"] for pair in receipts for o in pair),"test_cost":difference(start)}
    put(out/"OBSERVATIONS.json",info)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=("all","initial","extend","test"))
    for opt in ("repo","prior","out"):p.add_argument("--"+opt,type=Path,required=True)
    a=p.parse_args()
    try:main(a.mode,a.repo.resolve(),a.prior.resolve(),a.out.resolve())
    except BaseException as e:
        if a.out.is_dir():put(a.out/("FAILURE-"+a.mode+".json"),{"error":repr(e),"traceback":traceback.format_exc()})
        raise
