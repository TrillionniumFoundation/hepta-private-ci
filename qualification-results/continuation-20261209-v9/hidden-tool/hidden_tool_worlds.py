"""Own new local SQLite worlds and release only verified public receipts to separate policies."""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import traceback

sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify_software_credit import canonical,cost,difference,put,sha

def run(repo,root):
    sys.path.insert(0,str(repo))
    from experiments.stateful_tool_cas_v2 import store
    from experiments.stateful_tool_loop_v2 import common,owner_admission,planner,belief
    policy=Path(__file__).resolve().with_name("hidden_tool_public.py")
    start=cost()
    root.mkdir(mode=0o700)
    private=root/"private-fixture";private.mkdir(mode=0o700)
    command=[sys.executable,"-I","-B",str(policy),str(repo)]
    catalog=tuple(common.FUNCTIONS);tokens=["k"+str(i) for i in range(8)]
    goals=list(common.function_values(13).values()); assert len(set(goals))==8 and 13 not in goals
    source={m.__name__:sha(Path(m.__file__).read_bytes()) for m in (store,common,owner_admission,planner,belief)}
    seal=put(root/"PLAN.json",{"protocol":"b05980fa85555da911f31abba41734d693b077d2","goals":goals,"sources":source,
         "worker_source_sha256":sha(policy.read_bytes()),"owner_source_sha256":sha(Path(__file__).read_bytes()),
         "process_boundary":"Cold worker argv contains only its own absolute source and the common source repo. On stdin it gets public context/returns, state derived from public returns and a goal. The owner alone reads SQLite. No OS-enforced adversarial isolation is claimed."})
    rows=[]; measurements=[]
    for world in range(8):
        secret_map=dict(zip(tokens,secrets.SystemRandom().sample(catalog,8),strict=True))
        salt=secrets.token_bytes(32);public_seed=secrets.token_bytes(32)
        def nonce(label):return hashlib.sha256(public_seed+b"|"+label.encode()).hexdigest()
        initial={"object"+str(i):13 for i in range(8)}
        arm_rows=[];probe_reference=None
        for arm in ("frozen","adaptive","ordinary"):
            began=cost()
            folder=root/f"world{world}-{arm}";folder.mkdir()
            db=private/f"world{world}-{arm}.sqlite"
            info=store.create_database(db,"World"+str(world),"VersionOne",secret_map,salt,initial)
            ctx={"context_id":nonce("context"),"deployment_id":info["deployment_id"],"revision":info["revision"],
                 "tokens":info["tokens"],"profile":common.PROFILE}
            world_id=nonce("world")
            receipts=[]; counters=collections.Counter()
            def execute(tag,episode,action):
                request={"schema":store.SCHEMA,"profile":store.PROFILE,"request_id":tag,"deployment_id":ctx["deployment_id"],
                         "revision":ctx["revision"],"environment_commitment":info["environment_commitment"],**action}
                raw=(common.canonical(request)+"\n").encode()
                read_intent=None
                if action["operation"]=="read":
                    read_intent={"schema":planner.INTENT,"context_id":ctx["context_id"],"world_id":world_id,"episode_id":episode,
                                 "request_id":tag,"object_key":action["arguments"]["object_key"]}
                ids={"world_id":world_id,"episode_id":episode,"context":ctx,"source_id":nonce("src:"+tag)}
                put(folder/(tag+"-before.json"),{"request":request,"intent":read_intent,"expires_after_this_sandbox_only":True})
                result=store.apply_request(db,raw)
                body,audit=owner_admission.admit(db,info["environment_commitment"],raw,result,ids)
                assert audit["journal_join"]=="exact_complete_record" and result["resolution"]=="new"
                receipts.append({"tag":tag,"response":result,"public":body.decode(),"admission":audit})
                counters[action["operation"]]+=1
                return body.decode(),read_intent
            probes=[execute("probe"+str(i),nonce("training"),{"operation":"probe","arguments":{"token":t,"input":11}})[0] for i,t in enumerate(tokens[:7])]
            if probe_reference is None:probe_reference=probes
            assert probe_reference==probes
            learn={"phase":"learn","arm":arm,"probe_bodies":probes}
            cold_start=cost()
            cp=subprocess.run(command,input=canonical(learn),capture_output=True,timeout=30,cwd=folder)
            if cp.returncode:raise RuntimeError(cp.stderr.decode()[-900:])
            trained=json.loads(cp.stdout); learn_cost=difference(cold_start)
            checkpoint_path=folder/"CHECKPOINT.json";ch=put(checkpoint_path,trained)
            measurements.append({"world":world,"arm":arm,"kernel":trained["kernel_checks"]})
            taskrows=[]
            for i,goal in enumerate(goals):
                task_start=cost();dead=None;object_key="object"+str(i);episode=nonce("task"+str(i))
                state=json.loads(checkpoint_path.read_bytes())["state"]
                # Spawn a cold process for each distinct subsequent goal. It cannot inherit the owner's Python objects.
                p=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,cwd=folder)
                public_start={"phase":"goal","arm":arm,"probe_bodies":probes,"state":state,"goal":goal}
                history=[];intents=[];decisions=[]
                try:
                    p.stdin.write(json.dumps(public_start)+"\n");p.stdin.flush()
                    ready=p.stdout.readline()
                    if not ready:raise RuntimeError("public worker failed to restore")
                    assert json.loads(ready)["status"]=="READY"
                    action={"operation":"read","arguments":{"object_key":object_key}}
                    for step in range(5):
                        body,intent=execute(f"task{i}step{step}",episode,action)
                        history.append(body)
                        if intent is not None:intents.append(intent)
                        p.stdin.write(json.dumps({"steps":history,"intents":intents})+"\n");p.stdin.flush()
                        ret=p.stdout.readline()
                        if not ret:raise RuntimeError("public worker did not return decision")
                        decision=json.loads(ret);decisions.append(decision)
                        if decision["next_action"] is None:break
                        action=decision["next_action"]
                    assert decisions[-1]["status"] in ("HOLD_UNKNOWN","OBSERVED_GOAL_STOP")
                    if decisions[-1]["status"]=="OBSERVED_GOAL_STOP":
                        last=json.loads(history[-1])
                        assert last["request"]["operation"]=="read" and last["observation"]["outcome"]["value"]==goal
                        assert last["observation"]["outcome"]["staged_value"] is None
                except BaseException as e:
                    dead=e
                finally:
                    p.stdin.close();status=p.wait(timeout=30);err=p.stderr.read();p.stderr.close();p.stdout.close()
                if dead is not None or status:
                    raise RuntimeError(f"{dead!r}, rc={status}, worker={err[-900:]}")
                taskrows.append({"goal":goal,"object":object_key,"decisions":decisions,"steps":len(history),"status":decisions[-1]["status"],
                                 "cold_worker_pid":p.pid,"cold_wall_and_cpu":difference(task_start)})
            successes=sum(r["status"]=="OBSERVED_GOAL_STOP" for r in taskrows)
            snap=store.owner_snapshot(db)
            assert snap["exposures"]==sum(counters.values()) and snap["quarantined"]==0
            artifact=put(folder/"PUBLIC-RESULT.json",{"checkpoint_sha256":ch,"receipts":receipts,"tasks":taskrows,
                "public_checksum":sha(canonical(probes)),"commitment":info["environment_commitment"]})
            row={"world":world,"arm":arm,"success":successes,"calls":dict(counters),"unknown_goal_count":len(goals)-successes,
                 "outcome_vec":[r["status"]=="OBSERVED_GOAL_STOP" for r in taskrows],"cold_learning":learn_cost,"timing":difference(began),
                 "public_result":artifact,"checkpoint":ch}
            rows.append(row);arm_rows.append(row)
        assert arm_rows[1]["outcome_vec"]==arm_rows[2]["outcome_vec"]
    summary={}
    for arm in ("frozen","adaptive","ordinary"):
        rr=[x for x in rows if x["arm"]==arm];counts=collections.Counter()
        for x in rr:counts.update(x["calls"])
        summary[arm]={"goals":64,"successful":sum(r["success"] for r in rr),"success_per_world":[r["success"] for r in rr],
                      "actual_calls":dict(counts),"whole_arm_wall_ns":sum(r["timing"]["wall_ns"] for r in rr),
                      "cold_policy_processes":72}
    put(root/"KERNEL-CHECKS.json",measurements)
    result={"summary":summary,"rows":rows,"worlds":8,"actual_environments":24,"experiment_unit":"private world permutation","plan_sha256":seal,
            "outcome_scope":"Existing exact public conditional-memory backend and matched strong ordinary matching, current action checked by shared original planner/owner. No neural cell or native seven-role evaluation.",
            "frozen_and_adaptive_saw_same_public_probe_words":True,"kernel_check_note":"Timed mathematical kernels run also for validation in the public worker; arm wall includes those deliberate checks.",
            "all_cost":difference(start),"adoption":False}
    print(json.dumps({"result_sha256":put(root/"RESULT.json",result),"summary":summary}),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--repo",required=True,type=Path);p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    try:run(a.repo.resolve(),a.out.resolve())
    except BaseException as e:
        if a.out.is_dir():put(a.out/"FAILURE.json",{"error":repr(e),"traceback":traceback.format_exc()})
        raise
