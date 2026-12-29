"""Read the captured results as data. No build, Rust execution, calls or writes."""
from pathlib import Path
import argparse,json,re,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from capture import MAIN,TASK,PROBE,PHASES,decode,dump,leaf,need,project,sha,tree

PARENT="8838165a075d923103098eff8438a61e64bfbfdd"
BASE="15075b208bc4e39fe034aced83775f62954987c5"
REV="cdd4717203fa61fa8e0400eb6accf547bbf700a3"
TREE="a1dc45bacc23bceb407d20f25e43be53a8fed2c4"
BRANCH="feature/hepta-joint-main-9a3a-ce49"
RECEIVER="aeddb9efb55bab13f78dd1a82cab0b815dc6fd68"
FIXTURE="878b8f9bbdd03b642ff9745283126232fa83210e"
REFERENCE="1fc7af8ec38b8b701660e010ca139e39920859d2f0562071f3f0221b2cb0c45f"
SELECTOR="ordinary_turn_denies_saved_fifth_after_normal_stock_delivery"
HEX="[a-f0-9]{64}"
TRACE="89b5e56b66b3021ce4e992e0373259a715a7b56f49e22cc2a0d1cd9bdec9ed20"


def inputs(source=False):
    wire=(HERE/"evidence.zb64").read_bytes()
    need(sha(wire)=="c4e6fb728689cc9c1a6cc0ead877d9d72924d1d315b25e1e0fdfcc362caa76f1","packet")
    raw=decode(wire)
    need(sha(raw)=="b49400001db64ed2793b8fedcb7c720dd3caac4fee8b5b8cc168222acecac564","payload")
    if source:
        need(project()==raw,"original projection")
    d=json.loads(raw)
    return d,json.loads(d["jobs.json"]),json.loads(d["normalbuild185/pins185.json"])


def apply(source,patch):
    rows=patch.splitlines(keepends=True)
    old=source.splitlines(keepends=True)
    need(rows[2:4]==["--- a/"+MAIN+"\n","+++ b/"+MAIN+"\n"],"single test path")
    i=4
    start=0
    out=[]
    while i<len(rows):
        m=re.fullmatch(r"@@ -(\d+),(\d+) \+(\d+),(\d+) @@\n",rows[i])
        need(m,"hunk")
        a,b,c,e=map(int,m.groups())
        need(a-1>=start,"ascending offsets")
        out.extend(old[start:a-1])
        need(len(out)==c-1,"patched offset")
        start=a-1
        i+=1
        while i<len(rows) and rows[i][0]in " +-":
            line=rows[i]
            if line[0]!="-":
                out.append(line[1:])
            if line[0]!="+":
                need(old[start]==line[1:],"patch context")
                start+=1
            i+=1
        need(len(out)==c-1+e and start==a-1+b,"hunk lengths")
    return "".join(out+old[start:])


def identity(d,j):
    files=json.loads(d["proof.json"])
    plan=json.loads(d["ordinary185/plan.json"])
    need(sha(d["ordinary185/plan.json"])=="14d30e35fba6e3a43318ac21f00d13dcdf541748818133ee913856a7e591cd52",
         "registered plan")
    need(tree(files)==BASE==plan["base_tree"] and PARENT==plan["base_commit"],"initial tree")
    for path in (MAIN,PROBE,TASK):
        folder,_,name=path.rpartition("/")
        ref=leaf(d[path])
        need(files[folder][name]==["100644",ref["blob"]] and ref==plan["read_only_files"][path],
             "predecessor source")
    patch=d["ordinary185/normal185.patch"]
    new=d["normalbuild185/formatted.rs"]
    fixed=j["fixed"]
    failed=j["normal"]
    need(fixed["patch"]==patch and leaf(patch)==plan["patch"] and
         failed["wanted_patch"]==fixed["wanted_patch"]==sha(patch),"true patch")
    bad=failed["patch"]
    need(sha(bad)=="02bb02ef09dc63511d104d3ec3136678519ca47e76c81906819c440e1d3048f9"
         and patch.replace(plan["retained_selector"],SELECTOR)==bad and
         failed["digest_check_line"]==50 and "line 50, in <module>"in failed["output"] and
         failed["output"].strip().endswith("AssertionError") and
         f"verified {BASE} 22708 "in failed["output"] and "start bins"not in failed["output"],
         "prior launcher error")
    raw=apply(d[MAIN],patch)
    need(leaf(raw)==plan["before_rustfmt"],"patch object")
    need(re.sub(r"\s+","",raw)==re.sub(r"\s+","",new),"format changes")
    obj=leaf(new)
    need(tree(files,{MAIN:obj["blob"]})==TREE and obj["blob"]=="295801bd612e07f103463389a0348b4572652389",
         "tested tree")
    expected=dict(idx=1,branch=BRANCH,parent=PARENT,ancestor=BASE,tree=TREE,dest=REV,files=[[MAIN,obj["blob"]]])
    conf=json.loads(d["normal185-config.json"])
    need(json.loads(d["normal185.json"])==expected and
         json.loads(d["normal185-published.json"])==dict(expected,after=REV) and
         [conf[k]for k in ("idx","branch","parent","ancestor","root","files")]==
         [1,BRANCH,PARENT,BASE,TREE,[[MAIN,"stage96/normalbuild185/formatted.rs"]]], "published commit")
    snippets=("async fn "+SELECTOR,"run_stock_case(/*normal_fourth*/ true)",
              "let recovery = grouped.filter(|s| s.recover && !normal_fourth);",
              "let result = pins.consume(&probe, recovery, template.clone()).await?;",
              "result.generation, plain_generation","normal_receipt = if normal_fourth",
              "source.revoke_shared_experience(&access, &renewed)","restored.policy_revision(), 5",
              "B04_FIFTH stock=true","pins.read_stock_fourth(&probe, &template, active, 5)",
              "earlier.value, result.value","earlier.generation, plain_generation","earlier.generation < active",
              "B04_NORMAL fourth_after_fifth","revoke_shared_experience(&access, &restored)",
              "pins.denied_fifth_replay","owner_view.native_record(reopen::FIFTH)",
              "owner_view.native_record(reopen::RENEWED)","std::fs::read(path)? == bytes",
              "post > active && !inspect_window(&agent, 3)?.1","B04_NORMAL post_revoke")
    pos=0
    for mark in snippets:
        pos=new.find(mark,pos)
        need(pos>=0,"source check "+mark)
    return dict(parent=PARENT,ancestor=BASE,commit=REV,tree=TREE,leaf=obj["blob"],
                patch_sha256=sha(patch),rejected_before_apply=sha(bad),
                initial_exit=failed["exit"],only_test_changed=True)


def program_map(out,label):
    entries=re.findall(r"^"+label+r" (\S+) (\d+) ("+HEX+r")$",out,re.M)
    need(len(entries)==len(set(n for n,size,h in entries)),"program count")
    return {name:dict(size=int(size),hash=h)for name,size,h in entries}


def builds(d,j,pins):
    need(set(j)==set(PHASES),"capture scope")
    for tag,r in j.items():
        need((r["state"],r["exit"])==(("failed",1)if tag=="normal"else("succeeded",0)),"wrapper exit "+tag)
    job=j["fixed"]
    out=job["output"]
    need(job["selector"]==SELECTOR==j["normalrun"]["selector"] and
         job["locks"]==["73bf08bad9cbc84754a5b67d11fc85128ddb7161a859f33d3148cc4f85df82d0",
                        "8e79248692971fec2e3f1bf04b70110286eaf17cc3a64537361bdae4ac47fd71"],
         "lock and selector")
    need(re.findall(r"^verified (\w+) 22708 ",out,re.M)==[BASE,TREE,TREE],"source before after")
    obj=leaf(d["normalbuild185/formatted.rs"])
    need(f"ready-tree {TREE} {obj['blob']} {obj['sha256']} {obj['bytes']}"in out.splitlines()
         and "\nmetadata 3\n"in out,"build source")
    need("results {'bins': 0, 'fixture': 0}"in out and job["programs"][1]==
         ["test","--locked","--offline","--no-run","-p","codex-hepta-agentd","--test","b04_ordinary"]
         and job["programs"][0][:3]==["build","--locked","--offline"],"build commands")
    results=re.findall(r"^finish (\w+) 0 ("+HEX+r") ",out,re.M)
    need([x for x,_ in results]==["bins","fixture"] and len(set(results))==2,"completion")
    roster,n=re.search(r"^roster (\w+) (\d+)$",out,re.M).groups()
    ready=program_map(out,"ready")
    binary=pins["binary"]
    need(set(ready)=={"codex","hepta-cell-population","hepta-infer-worker","codex-hepta-agentd",binary}
         and binary.startswith("deps/b04_ordinary-") and ready==pins["ready"]
         and (pins["tree"],pins["source"],pins["fixture"],roster,n)==(TREE,RECEIVER,FIXTURE,pins["roster"],"28"),
         "five final executables")
    interim=program_map(j["retain"]["output"],"both")
    need(set(interim)==set(ready)-{binary}and
         [k for k in interim if interim[k]!=ready[k]]==["codex-hepta-agentd"] and
         interim["codex-hepta-agentd"]["hash"].startswith("7e28d014"),"intermediate build")
    final=program_map(j["retain2"]["output"],"both")
    need(final==ready and f"fixture 57074 {results[-1][1]}" in j["retain2"]["output"]
         and f"fixture 48688 {results[-1][1]}"not in j["retain"]["output"] and
         "fixture 48688 "in j["retain"]["output"],"final pinned copies")
    launch=j["normalrun"]
    need(launch["expected_programs"]=={k:v["hash"]for k,v in ready.items()},"actual launch pins")
    need("codex-tui\x60 (lib) generated 3 warnings" in out and
         'test "b04_ordinary") generated 1 warning' in out,"warnings retained")
    return dict(programs=ready,partial_agentd=interim["codex-hepta-agentd"],roster_sha256=roster,
        locks=job["locks"],cargo="1.96.0",cargo_trnm_packages=3,cargo_revision=FIXTURE,
        observed_warnings=dict(codex_tui=3,ordinary_test=1),compile_outputs=dict(results),
        commands=job["programs"],stock_worker=True,production=False)


# Reuse the pre-run marker checks verbatim as local source. No dynamic execution.
def caller(raw,plan,baseline=False,worker=None,population=None):
    text=raw.decode()
    name=plan["retained_selector" if baseline else "selector"]
    test="test "+name+" ... "
    need(text.count(test)==1 and text.count("running 1 test\n")==1,"wrong selector")
    need("panicked at" not in text and "Verifications failed:" not in text,"failure")
    count=26 if baseline else plan["expected_filtered_out"]
    result=re.findall(r"^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; "
                      +str(count)+r" filtered out; finished in ([0-9.]+)s$",text,re.M)
    need(len(result)==1 and text.count("test result: ")==1,"Rust result")
    lines=[s.removeprefix(test) for s in text.splitlines() if "B04_" in s]
    expected=list(plan["expected_marker_order"])
    if baseline:
        expected=[s for s in expected if not s.startswith("B04_NORMAL ")]
        expected[39:39]=plan["omitted_old_diagnostic_markers"]
    if worker is not None:
        need(re.fullmatch("[a-f0-9]{64}:[1-9][0-9]*",worker),"worker pin")
        digest,length=worker.split(":")
        expected[0]=f"B04_HOST verified_sha256={digest} bytes={length}"
    if population is not None:
        need(re.fullmatch("[a-f0-9]{64}",population),"population pin")
        expected[1]=f"B04_POPULATION verified_sha256={population}"
    need(len(lines)==len(expected)==(66 if baseline else 63),"marker count")
    for i,(line,reviewed) in enumerate(zip(lines,expected)):
        if "verified_sha256" not in reviewed:
            line=re.sub(r"(?<==)[a-f0-9]{64}(?= |$)","*",line)
            line=re.sub(r"logits=\[[-0-9,\[\]]+\]$","logits=*",line)
            line=re.sub(r"remaining_ms=[0-9]+$","remaining_ms=*",line)
        need(line==reviewed,"stage "+str(i+1))
    waits=re.findall(r" remaining_ms=(\d+)$", text, re.M)
    need(len(waits)==1 and 0<int(waits[0])<=300000 and float(result[0])*1000>=int(waits[0]),"cooldown")
    ops=[r for r in lines if r.startswith(("B04_GROUP ","B04_POPULATION request="))]
    need(len(ops)==18 and sha("\n".join(ops).encode())==TRACE,"grouped evidence")
    calls=[dict(f.split("=",1) for f in s.split()[1:])for s in ops if s.startswith("B04_POPULATION ")]
    need(len(calls)==8 and len({c["journal"]for c in calls})==3,"module journal")
    need(all(s.endswith("journal="+calls[-1]["journal"])for s in lines
             if "calls=8 frames=3 journal=" in s),"unmodified journal")
    return dict(selector=name,caller_sha256=sha(raw),marker_count=len(lines),filtered=count,
                rust_result_passed=1,remaining_ms=int(waits[0]),seconds=float(result[0]),
                uninterrupted_fourth_receipt_marker=not baseline,
                acknowledged_old_record_after_fifth_marker=not baseline,
                independent_chain_verified_here=False,production=False)




def normal(d,j,pins):
    plan=json.loads(d["ordinary185/plan.json"])
    previous=json.loads(d["control162.json"])
    prior=json.loads(d["linked169.json"])
    need(sha(previous["caller"])==prior["original"],"162 to 169")
    controls=[]
    for old in [previous,prior]:
        controls.append(caller(old["caller"].encode(),plan,baseline=True))
        try:
            caller(old["caller"].encode(),plan)
        except ValueError as error:
            need(str(error)=="wrong selector","prior selector")
        else:
            raise ValueError("control treated as current")
    need(controls==json.loads(d["ordinary185/prior.json"])["controls_162_169"],"two controls")
    current=d["normalbuild185/caller.log"]
    worker=pins["ready"]["hepta-infer-worker"]
    population=pins["ready"]["hepta-cell-population"]["hash"]
    result=caller(current.encode(),plan,worker=worker["hash"]+":"+str(worker["size"]),population=population)
    need(result==json.loads(d["normalbuild185/checked.json"]),"new caller and pre-run plan")
    raw=d["normalbuild185/linked185.json"]
    linked=json.loads(raw)
    need(linked["caller"]==current and json.dumps(linked,sort_keys=True)==raw,"paired caller bytes")
    need(j["capture"]["output"].strip()==f"sealed {len(raw.encode())} {sha(raw)} {sha(current)} {sha(linked['report'])}",
         "outer capture metadata")
    outer=j["normalrun"]["output"]
    cli=j["normalrun"]["other_pins"]["cli"]
    test=pins["ready"][pins["binary"]]["hash"]
    need(outer.startswith(f"verified native185normal {SELECTOR} {test} {cli} ") and
         "prefix ready "in outer and "complete native185normal " in outer and
         f"checked native185normal {sha(linked['verified'])} {len(linked['verified'].encode())}" in outer.splitlines(),
         "linked execution")
    (exit_seconds,size,h),=re.findall(r"^exit 0 ([0-9.]+) (\d+) ("+HEX+")$",outer,re.M)
    need(float(exit_seconds)>=result["seconds"]and int(size)==len(current.encode())and h==sha(current),
         "inner Rust exit")
    markers=("B04_NORMAL","B04_FIFTH","B04_WINDOW","B04_STOCK","test result:")
    selected=lambda s:[line for line in s.splitlines()if line.startswith(markers)]
    need(selected(outer)==selected(current)and len(selected(current))==15,"outer caller markers")
    trace=[line for line in current.splitlines()if "B04_"in line]
    need(trace[39].startswith("B04_NORMAL fourth_receipt=true")and
         trace[54].startswith("B04_STOCK revision=5 ") and
         trace[56].startswith("B04_FIFTH stock=true") and
         trace[57].startswith("B04_NORMAL fourth_after_fifth=true") and
         trace[60].startswith("B04_NORMAL post_revoke=true")and
         trace[61].startswith("B04_FIFTH_REVOKED prior_revision=5")and
         "history_denied=true" in trace[61],"ordered revocation checkpoints")
    need(any("first_capture=absent next_capture=absent"in line for line in trace),"capture boundary")
    return dict(**result,predecessor_matching_markers=[v["marker_count"] for v in controls],
        child_exit=0,fourth_grant=3,old_record_revalidated_under_grant=5,
        worker_generation_relation="fourth < fifth < after_final_restart",
        original_generations_numeric_exported=False,rev5_fifth_read_denied=True,
        rev5_fourth_direct_denial_observed=False,records_survived=True,provider_calls=5,
        reference_deliveries=1,population_operations=8,durable_frames=3,normal_capture_count=0)


def chain(d,j):
    start=j["normalrun"]
    binary=json.loads(d["replica-built.json"])
    public=json.loads(d["batch157-published.json"])
    cal=json.loads(d["replica-cli_only_166-raw.json"])
    compared=json.loads(d["replica-cli_only_166-verified.json"])
    current=json.loads(d["normalbuild185/linked185.json"])
    previous=json.loads(d["linked169.json"])
    first=json.loads(d["control162.json"])
    need(binary["source"]==public["after"]==public["dest"]==RECEIVER and
         binary["fixture_source"]==FIXTURE!=RECEIVER and not binary["production"] and
         binary["tree"]==public["tree"]=="1b238743f323e942efd8ca43aaff8b363bc6d69d","separate chain pins")
    want={k:sha(d["replica-"+k])for k in ("built.json","cli_only_166-raw.json")}
    want.update(cli=binary["cli"]["sha256"],scr=sha(d["replica-exchange106.py"]),open106=binary["helper"]["sha256"])
    need(want==start["other_pins"] and start["verify106"]==sha(d["replica-verify106.py"]),"receiver binaries")
    originals=j["before"]["output"]
    receipts={k:int(n)for k,n in re.findall(r"^input (\S+) (\d+) True$",originals,re.M)}
    need(receipts=={"trnm-pon-node":binary["cli"]["size"],"exchange106.py":len(d["replica-exchange106.py"].encode()),
                   "open106":binary["helper"]["size"],"built.json":len(d["replica-built.json"].encode()),
                   "cli_only_166-raw.json":len(d["replica-cli_only_166-raw.json"].encode()),
                   "0":386,"3":386,"4":386,"current.i16le":1542,"manifest.json":547},"checked fixture files")
    need(set(start["weight_pins"])=={"0","3","4","current.i16le","manifest.json"}and
         start["weight_pins"]["current.i16le"]=="72c6294cd28a71254f3581e96c72a06c1085f54d4b5a2aa6f124d8d1ad921dfe",
         "existing weight identity")
    linked={key:[sha(a),sha(b)]for key,(a,b) in cal.items()}
    need(current["calibrated_outputs"]==previous["calibrated_outputs"]==linked,"canonical process and bytes")
    keys=["bootstrap"]+["init-"+str(i)for i in range(4)]+["task-"+str(i)for i in range(7)]+["after-prefix","after-task"]
    need(set(cal)=={k+".json"for k in keys},"14 separate actions")
    boot=json.loads(cal["bootstrap.json"][1])
    need(boot["receiver_height"]==boot["admissions_by_helper"]==0 and
         boot["decoded_prefix_height"]==1 and boot["prefix_bytes"]==53571 and
         boot["manifest_sha256"]==binary["manifest"]["sha256"] and
         (boot["fixture_source"],boot["source"],boot["production"])==(FIXTURE,RECEIVER,False),"H0 helper")
    phases=[]
    contexts=set()
    for k in keys:
        row,answer=cal[k+".json"]
        data=json.loads(answer)
        b=json.loads(row)
        helper=k=="bootstrap"
        prefix=k in ("init-0","init-1","init-2","after-prefix")
        action="bootstrap"if helper else "submit"if k in ("init-1","task-1")else"packet-status"
        role="prefix"if prefix else"task"
        input_bytes=0 if helper else boot["prefix_bytes"] if prefix else 57412
        input_sha=sha("")if helper else boot[role+"_sha256"]
        expected=dict(command=action,development=not helper,exit=0,fixture_source=FIXTURE,
             receiver_source=RECEIVER,input_bytes=input_bytes,input_sha256=input_sha,production=False,
             output_bytes=len(answer.encode()),output_sha256=sha(answer),program_sha256=binary["helper"if helper else"cli"]["sha256"])
        need(dump(b)==dump(expected),"process identity "+k)
        if helper:
            continue
        ctx=data["pq_application_context"]
        contexts.add(tuple(sorted((field,value)for field,value in ctx.items()if field not in ("packet_sha256","block"))))
        h=1 if prefix else 2
        tip=boot[role+"_block"]
        need(ctx["packet_sha256"]==input_sha and ctx["block"]==tip and
             ctx["genesis"]==boot["fresh_tip"] and ctx["profile"]=="pon-native-pq-application-v6"and
             data["local_owner_only"]is True and data["production_activation"]is False and
             data["whole_node_rollback_protection"]is False,"development context "+k)
        row=data["result"]
        need(row["block"]==tip,"same block")
        if action=="submit":
            state=row["state"]
            need(state["tip"]==tip and state["generation"]==state["height"]==state["events"]==h and
                 state["stored_blocks"]==h+1 and state["production_activation"]is False and
                 all(state[f]==ctx[f]for f in ("genesis","parameters","network")),"accepted local state "+k)
            current_height=h
            depth=None
        else:
            before=k in ("init-0","init-3","task-0")
            current_height=2 if k.startswith("after-")else h-int(before)
            depth=None if before else current_height-h
            need(all(row[x]is False for x in ("confirmation_authority","execution_authority",
                 "finality_authority","global_absence_authority","production_activation"))and
                 row["local_target_only"]is True and row["accepted_task"] is None,"read authority "+k)
            need(row["active_tip"]==boot[["fresh_tip","prefix_block","task_block"][current_height]] and
                 row["active_chain_member"]is (not before) and row["stored_exact"]is (not before) and
                 row["block_height"]==(None if before else h) and row["active_depth"]==depth and
                 row["active_tip_height"]==row["generation"]==current_height,"read status "+k)
        phases.append(dict(name=k,command=action,height=current_height,depth=depth,
                           input_bytes=input_bytes,output_sha256=sha(answer),exit=0))
    need(len(contexts)==1 and len(phases)==13,"one pinned context")
    task=lambda i:cal["task-"+str(i)+".json"][1]
    need(task(0)==cal["init-3.json"][1]and all(task(i)==task(2)for i in range(3,7))and task(6)==cal["after-task.json"][1],"exact H2 repeats")
    outputs=[dict(action="submit"if i==1 else"packet-status",index=i,sha256=sha(task(i)),bytes=len(task(i).encode()))
             for i in range(7)]
    need(f"progress {[s['action'] for s in outputs]} 7 True" in start["output"].splitlines()and
         "\nafter [1, 0]\n"in start["output"],"seven tasks and both readbacks")
    note=json.loads(current["report"])
    session=note["session_tag"]
    need(len({session,json.loads(previous["report"])["session_tag"],json.loads(first["report"])["session_tag"]})==3
         and re.fullmatch(HEX,session),"distinct experiment tags")
    mark=lambda label,value:sha(label+"\0"+session+value)
    early=mark("B04_NEXT",task(3))
    renewal=mark("B04_RESUME",early+"3"+task(5))
    finish=mark("B04_FINISH",renewal+task(6))
    need(note==dict(session_tag=session,outputs=outputs,next_binding=early,resume_binding=renewal,
         response_binding=finish,reference_sha256=REFERENCE,production=False,submit_calls=1),"session rebinding")
    need(json.loads(current["cold"])==[dict(name=k,bytes=1904,active_depth=height,
         sha256=sha(cal["after-"+k+".json"][1]))for k,height in (("prefix",1),("task",0))],"two cold reads")
    expected=dict(prime_calls=4,task_calls=7,after_calls=2,bootstrap_exit_zero=True,cli_exit_zeros=13,
                  cli_sha256=binary["cli"]["sha256"],fixture_source=FIXTURE,source=RECEIVER,tree=public["tree"],
                  prefix_depth=1,task_depth=0,prefix_submits=1,task_submits=1,production=False,
                  relay_bindings_checked=False,hepta_exit_verified=False,cold_output_repeats=5,external_adoption=False)
    need(compared==expected and json.loads(current["verified"])==dict(expected,relay_bindings_checked=True),
         "receiver and caller scopes")
    return dict(fixture=FIXTURE,receiver=RECEIVER,tree=public["tree"],cli=binary["cli"],helper=binary["helper"],
                helper_exit=0,helper_admissions=0,cli_calls=phases,reference_deliveries=1,
                prefix_submits=1,task_submits=1,local_status_reads=11,link_hashes_recomputed=3,
                final_depths=[1,0],task_accepted_authority=False,independent_operator_verified=False)


def verify(source=False):
    d,j,pins=inputs(source)
    return dict(published=identity(d,j),build=builds(d,j,pins),rust=normal(d,j,pins),
                receiver=chain(d,j),production=False,external_adoption=False,learning_credit_confirmed=False,
                ci_status=None,all_features_checked=False)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--source",action="store_true")
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    raw=dump(verify(args.source))
    if args.check:
        need(raw==(HERE/"verified.json").read_bytes(),"recorded result")
        print("OK",sha(raw))
    else:
        sys.stdout.buffer.write(raw)
