"""Measure repository rank-and-check on ordinary, learned, and two-check policies."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify_software_credit import canonical,cost,difference,features,put,sha

def run(mode,repo,training,out):
    start=cost()
    sys.path.insert(0,str(repo))
    from experiments.verification_cell_verify1 import model_protocol as mp,software_tasks as tasks,software_checker_worker as worker,software_mixed_cases as generator
    if mode=="all":
        out.mkdir(mode=0o700)
        data=training.read_bytes()
        assert sha(data)=="21ef39f8821834c9f1cb3c619642b5cb25355ebd471872e5077dc12b78775f65"
        old=json.loads(data)
        gen_cost=cost()
        seed=int.from_bytes(hashlib.sha256(b"hepta-act-order-stop-20261209").digest()[:8],"little")
        panel=generator.mixed_cases(seed,4,352,"hepta-order-stop",renamed=False)
        assert len(panel)==72 and len({r["source_group"] for r in panel})==24
        sources={m.__name__:mp.file_sha(m.__file__) for m in (mp,tasks,worker,generator)}
        seal=put(out/"PANEL.json",{"protocol":"e17b23c932ba4f250c4bb19e4e017ed2c7a8605b","seed":seed,"original":panel,"sources":sources,"generation":difference(gen_cost)})
        runs=[]
        for phase in ("A1","B1","B2","A2","TWO"):
            s=cost()
            cmd=[sys.executable,"-I","-B",str(Path(__file__).resolve()),phase,"--repo",str(repo),"--training",str(training),"--out",str(out),"--panel-sha",seal]
            proc=subprocess.run(cmd,capture_output=True,text=True,timeout=180)
            outer=difference(s)
            put(out/(phase+"-PROCESS.json"),{"code":proc.returncode,"stdout":proc.stdout,"stderr":proc.stderr,"outer":outer})
            if proc.returncode!=0:
                raise RuntimeError(phase+" "+proc.stderr[-1000:])
            result=json.loads((out/(phase+"-RESULT.json")).read_bytes())
            runs.append({"phase":phase,"summary":result["summary"],"sha256":sha((out/(phase+"-RESULT.json")).read_bytes()),"outer":outer})
        raw={r["phase"]:json.loads((out/(r["phase"]+"-RESULT.json")).read_bytes()) for r in runs}
        oracle=raw["TWO"]["rows"]
        expected=[any(not a["goal_error"] for a in x["observations"]) for x in oracle]
        false_accepts={}
        for name in ("A1","B1","B2","A2"):
            rr=raw[name]["rows"];assert len(rr)==len(expected)
            false_accepts[name]=sum(r["success"] and oracle[i]["observations"][r["selected_index"]]["goal_error"] for i,r in enumerate(rr))
            assert [r["success"] for r in rr]==expected and not false_accepts[name]
        training_seconds=old["cost"]["wall_ns"]/1e9
        by={r["phase"]:r for r in runs}
        faster=[by[b]["outer"]["wall_ns"]<by[a]["outer"]["wall_ns"] for a,b in (("A1","B1"),("A2","B2"))]
        saved_ns=sum(by[a]["outer"]["wall_ns"]-by[b]["outer"]["wall_ns"] for a,b in (("A1","B1"),("A2","B2")))
        fewer=all(by[b]["summary"]["calls"]<by[a]["summary"]["calls"] for a,b in (("A1","B1"),("A2","B2")))
        info={"runs":runs,"new_actual_program_executions":sum(r["summary"]["calls"] for r in runs),"successful_unique_pairs":sum(expected),
              "unique_pairs":72,"unique_groups":24,"no_solution_pairs":72-sum(expected),"false_accepts":false_accepts,
              "stop_after_one_replayed_lexical_first_success":sum(not r["observations"][0]["goal_error"] for r in oracle),
              "model_cold_faster_in_each_match":faster,"model_fewer_in_each_match":fewer,"pooled_inference_wall_saved_s":saved_ns/1e9,
              "inherited_training_wall_s":training_seconds,"inherited_training_executions":64,
              "training_inclusive_wall_saved_s":saved_ns/1e9-training_seconds,
              "preregistered_wall_advantage":fewer and all(faster) and saved_ns>old["cost"]["wall_ns"],
              "all_acceptances_preserved":True,"actual_checked_inputs":sum(r["summary"]["input_checks"] for r in runs),
              "whole_cost":difference(start),"panel_sha256":seal,"adoption":False}
        print(json.dumps({"result_sha256":put(out/"RESULT.json",info),"new_calls":info["new_actual_program_executions"],"gate":info["preregistered_wall_advantage"]}),flush=True)
        return
    panelbytes=(out/"PANEL.json").read_bytes()
    assert sha(panelbytes)==args.panel_sha
    record=json.loads(panelbytes);panel=record["original"]
    assert all(record["sources"][m.__name__]==mp.file_sha(m.__file__) for m in (mp,tasks,worker,generator))
    beta=None
    if mode.startswith("B"):
        body=training.read_bytes()
        assert sha(body)=="21ef39f8821834c9f1cb3c619642b5cb25355ebd471872e5077dc12b78775f65"
        beta=np.frombuffer(bytes.fromhex(json.loads(body)["weights_fp64_le_hex"]),dtype="<f8")
    rows=[];checks=0;calls=0;ones=twos=0
    for i,group in enumerate(panel):
        pair=sorted(group["cases"],key=lambda c:c["task_id"])
        views=[c["public"] for c in pair]
        if mode=="TWO":
            obs=[tasks.execute(case) for case in pair]
            assert all(o["returncode"]==0 for o in obs)
            rows.append({"pair":group["pair_id"],"observations":obs});calls+=2;checks+=sum(o["checked_cases"] for o in obs)
            continue
        commits=[]
        def register(decision):
            commits.append(put(out/(mode+"-intents")/(str(i)+".json"),decision))
        def feature(view):
            f=features(view["source"])
            return {"values":f,"operation_id":sha(canonical([mp.digest(view),sha(f.astype("<f8").tobytes())]))}
        def oracle(j,decision_sha):
            assert len(commits)==1 and decision_sha==mp.digest(json.loads((out/(mode+"-intents")/(str(i)+".json")).read_bytes()))
            o=tasks.execute(pair[j]);assert o["returncode"]==0
            return o
        if not i:(out/(mode+"-intents")).mkdir()
        res=worker.rank_and_check(views,"model_raw_then_exact" if beta is not None else "exact_input_order",feature,lambda f:float(1-f@beta),oracle,register)
        rows.append(res);checks+=res["checked_inputs"];calls+=res["oracle_calls"];ones+=res["oracle_calls"]==1;twos+=res["oracle_calls"]==2
    summary={"calls":calls,"input_checks":checks,"one_check":ones,"two_checks":twos if mode!="TWO" else 72,
             "inner":difference(start),"pid":os.getpid()}
    put(out/(mode+"-RESULT.json"),{"rows":rows,"summary":summary})

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("mode",choices=("all","A1","B1","B2","A2","TWO"));parser.add_argument("--panel-sha")
    for key in ("repo","training","out"):parser.add_argument("--"+key,type=Path,required=True)
    args=parser.parse_args()
    try:run(args.mode,args.repo.resolve(),args.training.resolve(),args.out.resolve())
    except BaseException as err:
        if args.out.is_dir():put(args.out/("FAILURE-"+args.mode+".json"),{"error":repr(err),"traceback":traceback.format_exc()})
        raise
