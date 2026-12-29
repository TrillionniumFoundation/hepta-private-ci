"""Read the captured results as data. No build, Rust execution, calls or writes."""
from pathlib import Path
import ast,argparse,json,re,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from capture import MAIN,PROBE,decode,dump,leaf,need,project,sha,tree

PARENT="cdd4717203fa61fa8e0400eb6accf547bbf700a3"
BASE="a1dc45bacc23bceb407d20f25e43be53a8fed2c4"
REV="29adbe859ff80bbc96b52dc3bcc7f68fd6f120d0"
TREE="ead2cd2766b4ac3c2f93129960a5613bfe1ef323"
BRANCH="feature/hepta-joint-main-9a3a-ce49"
RECEIVER="b8268b81d86139bd6705a12b55c90f46d3f359a9"
FIXTURE="878b8f9bbdd03b642ff9745283126232fa83210e"
REFERENCE="1fc7af8ec38b8b701660e010ca139e39920859d2f0562071f3f0221b2cb0c45f"
SELECTOR="ordinary_turn_denies_both_saved_requests_after_final_revoke"
HEX="[a-f0-9]{64}"
TRACE="89b5e56b66b3021ce4e992e0373259a715a7b56f49e22cc2a0d1cd9bdec9ed20"


def apply(source,patch,path):
    rows=patch.splitlines(keepends=True)
    old=source.splitlines(keepends=True)
    need(rows[2:4]==["--- a/"+path+"\n","+++ b/"+path+"\n"],"single test path")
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


def program_map(out,label):
    entries=re.findall(r"^"+label+r" (\S+) (\d+) ("+HEX+r")$",out,re.M)
    need(len(entries)==len(set(n for n,size,h in entries)),"program count")
    return {name:dict(size=int(size),hash=h)for name,size,h in entries}


def caller(raw,plan,worker,population):
    text=raw.decode()
    name=plan["selector"]
    test="test "+name+" ... "
    need(text.count(test)==1 and text.count("running 1 test\n")==1,"wrong selector")
    need("panicked at" not in text and "Verifications failed:" not in text,"failure")
    count=plan["expected_filtered_out"]
    result=re.findall(r"^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; "
                      +str(count)+r" filtered out; finished in ([0-9.]+)s$",text,re.M)
    need(len(result)==1 and text.count("test result: ")==1,"Rust result")
    lines=[s.removeprefix(test) for s in text.splitlines() if "B04_" in s]
    expected=list(plan["expected_marker_order"])
    need(worker and population,"pre-run identities")
    if worker is not None:
        need(re.fullmatch("[a-f0-9]{64}:[1-9][0-9]*",worker),"worker pin")
        digest,length=worker.split(":")
        expected[0]=f"B04_HOST verified_sha256={digest} bytes={length}"
    if population is not None:
        need(re.fullmatch("[a-f0-9]{64}",population),"population pin")
        expected[1]=f"B04_POPULATION verified_sha256={population}"
    need(len(lines)==len(expected)==64,"marker count")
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
    need(lines[59]=="B04_WINDOW attempt=3 pending=false ready=true new_window=false","last restart")
    need(lines[60].startswith("B04_FOURTH_REVOKED ") and lines[61].startswith("B04_NORMAL post_revoke=true")
         and lines[62].startswith("B04_FIFTH_REVOKED "),"two direct denials")
    need(lines[63]=="B04_STOCK fixture_closed=true home_removed=true retained_worker=false","stock")
    return dict(selector=name,caller_sha256=sha(raw),marker_count=len(lines),filtered=count,
                rust_result_passed=1,remaining_ms=int(waits[0]),seconds=float(result[0]),
                uninterrupted_fourth_receipt_marker=True,
                acknowledged_old_record_after_fifth_marker=True,
                after_final_revoke_fourth_and_fifth_denied=True,source_denial_before_worker=True,
                official_worker_processed_denied_read=False,other_owner_verified=False,
                outer_process_exit_checked=False,
                independent_chain_verified_here=False,production=False)



def inputs(source=False):
    wire=(HERE/"evidence.zb64").read_bytes()
    need(sha(wire)=="a0fec5007cc38a08103c716fd0bb9f25761598e292de263a847ee7965535dba9","evidence identity")
    raw=decode(wire)
    need(sha(raw)=="939d3ecb5800bdc1f5d5e8acaa315bd23394ba090e7cab628df26962981678e9","decoded identity")
    if source:
        need(project()==raw,"original captures")
    return json.loads(raw)


def ordered(source, parts):
    pos=0
    for part in parts:
        i=source.find(part,pos)
        need(i>=0,"source or event order "+part[:54])
        pos=i+len(part)


def identity(d, plan, job):
    need(sha(d["ordinary193/plan.json"])=="345ba5704d90a76c060f01c39dc1d9990f315e95e88048c4836b6d437058c7f0",
         "independent marker plan")
    need((plan["base_commit"],plan["base_tree"],plan["selector"],plan["roster_entries"],
          plan["expected_filtered_out"])==(PARENT,BASE,SELECTOR,29,28),"planned identity")
    previous=json.loads(d["ordinary185/plan.json"])
    markers=plan["expected_marker_order"]
    need(previous["selector"]==plan["retained_selector"] and
         markers[:60]+markers[61:]==previous["expected_marker_order"] and
         markers[60].startswith("B04_FOURTH_REVOKED "),"new selector has one extra stage")
    oldpub=json.loads(d["normal185-published.json"])
    need(oldpub["after"]==oldpub["dest"]==PARENT and oldpub["tree"]==BASE,"predecessor")
    original={MAIN:d["normalbuild185/formatted.rs"],PROBE:d[PROBE]}
    before=plan["original"]
    proof=json.loads(d["proof.json"])
    need(tree(proof)==oldpub["ancestor"] and tree(proof,before)==BASE and
         {k:leaf(b)["blob"] for k,b in original.items()}==before,"original test tree")
    patch=d["ordinary193/revoke193.patch"]
    need(leaf(patch)==plan["patch"] and
         sha(patch)=="a88c10efad038d611460bf585e541f95da91ddab3cab201cf4e22219b27e55a9",
         "exact patch")
    parts=re.split(r"(?m)(?=^diff --git )",patch)[1:]
    need(len(parts)==2 and "".join(parts)==patch,"two source paths")
    after={MAIN:d["rev193/b04_ordinary.rs"],PROBE:d["rev193/support/b04_probe.rs"]}
    unformatted={}
    final={}
    for path,delta in zip((MAIN,PROBE),parts):
        text=apply(original[path],delta,path)
        expected=plan["before_rustfmt"][path]
        need(leaf(text)==expected and delta.startswith(
            f"diff --git a/{path} b/{path}\nindex {before[path]}..{expected['blob']} 100644\n"),
            "patch exact application "+path)
        unformatted[path]=expected["blob"]
        need(re.sub(r"\s+","",text)==re.sub(r"\s+","",after[path]),"format only")
        need(original[path].count("#[tokio::test")+int(path==MAIN)==text.count("#[tokio::test"),"one new case")
        rows=iter(text.splitlines())
        need(all(r in rows for r in original[path].splitlines() if "assert" in r),"existing assertion order")
        final[path]=leaf(after[path])
        need(f"ready-tree {TREE} {final[path]['blob']} {final[path]['sha256']} {final[path]['bytes']}"
             in job["output"].splitlines(),"built objects")
    need(tree(proof,unformatted)==plan["before_rustfmt_tree"] and
         tree(proof,{k:v["blob"] for k,v in final.items()})==TREE,"format and final roots")
    fields=dict(idx=1,branch=BRANCH,parent=PARENT,ancestor=BASE,tree=TREE,dest=REV,
                files=[[p,h["blob"]] for p,h in final.items()])
    cfg=json.loads(d["revoke193-config.json"])
    need(json.loads(d["revoke193.json"])==fields and
         json.loads(d["revoke193-published.json"])==dict(fields,after=REV) and
         [cfg[k] for k in ("idx","parent","ancestor","root","branch","files")]==
         [1,PARENT,BASE,TREE,BRANCH,[[MAIN,"stage96/rev193/b04_ordinary.rs"],
                                       [PROBE,"stage96/rev193/support/b04_probe.rs"]]],"read-back")
    host=after[MAIN]
    need('#[ignore = "requires the disposable B04 owner, local receiver and pinned stock worker"]\n'
         'async fn '+SELECTOR in host,"opt-in only")
    ordered(host, ["run_stock_case(FourthDelivery::Discard)", "async fn "+plan["retained_selector"],
                   "run_stock_case(FourthDelivery::Normal)", "async fn "+SELECTOR,
                   "run_stock_case(FourthDelivery::RecheckDenied)","Duration::from_secs(300)",
                   "let normal_fourth = fourth_delivery != FourthDelivery::Discard",
                   "let recovery = grouped.filter(|s| s.recover && !normal_fourth)",
                   "let normal_receipt = if normal_fourth","B04_NORMAL fourth_receipt=true",
                   ".read_stock_fourth(&probe, &template, current, 3)",".read_stock_fourth(&probe, &template, active, 5)",
                   "B04_FIFTH stock=true", "pins.read_stock_fourth(&probe, &template, active, 5)",
                   "earlier.value, result.value","earlier.generation, plain_generation","earlier.generation < active",
                   "B04_NORMAL fourth_after_fifth", "B04_FIFTH terminal_reopen",
                   "assert_eq!(restored.policy_revision(), 5)", "source.revoke_shared_experience(&access, &restored)",
                   "restart_checked(&mut fleet, &agent, active, /*attempt*/ 3)", "retained::check_history(",
                   "pins.denied_fifth_replay(&probe, &template, active)", "assert_ne!(rejected, result5.pid)",
                   "assert_ne!(rejected, read.pid)", "if fourth_delivery == FourthDelivery::RecheckDenied",
                   "post > active && active > template.generation", "fourth.request.worker_generation, template.generation",
                   "std::fs::read(&journal)? == done","pins.denied_stock_fourth(&probe, &template, post)",
                   "assert_ne!(fourth_denied, rejected)", "assert_ne!(fourth_denied, result.pid)",
                   "std::fs::read(&journal)? == done", "B04_FOURTH_REVOKED ", "restored.revalidate_time_window(",
                   "source.revalidate_shared_experience(&restored)", "Err(memory::CognitiveStoreError::AccessDenied(_))",
                   "owner_view.native_record(reopen::FIFTH), Some(&saved5)","owner_view.native_record(reopen::RENEWED)",
                   "Some(&fourth)", "std::fs::read(path)? == bytes","post > active && !inspect_window(&agent, 3)?.1",
                   "B04_NORMAL post_revoke=", "owner_view.native_record(STOP).is_none()",
                   "std::fs::read(&journal)? == done", "mock.requests().len(), 1", "B04_FIFTH_REVOKED "])
    caller_source=after[PROBE]
    ordered(caller_source, ["enum ColdUse","let candidate = match host", "SharedTerminalCellError::Source(",
              "memory::CognitiveStoreError::AccessDenied(_)", "return Ok(ColdUse::SourceDenied)",
              "fn stock_fourth_request(", "current_generation > template.generation", "template.clone()",
              "5 => ResponsePhase::ReadRestoredFourth", "async fn read_stock_fourth(", "async fn denied_stock_fourth(",
              "Self::stock_fourth_request(template, current_generation, 5)", "request.key(), RENEWED",
              "request.generation, template.generation", "self.caller_exit(probe, &request)",
              "c != 0 && c != NO_CONSUMER_RECEIPT", "fourth-denied-{pid}","template.generation.to_be_bytes()",
              "!receipt.try_exists()", "async fn denied_fifth_replay(", "/*repeat*/ true",
              "self.caller_exit(probe, &request)", "c != 0 && c != NO_CONSUMER_RECEIPT",
              "replay-denied-{pid}", "pid.to_be_bytes()", "renewed-{pid}.json", "async fn caller_exit(",
              "Command::new(std::env::current_exe()?)", "let ColdUse::Observed { revision, value } = pins.rebuild(&probe)",
              "if request.phase == ResponsePhase::FifthReplay", "replay-denied-{pid}",
              "if request.phase == ResponsePhase::ReadRestoredFourth", "WorkerPin::stock_reopen", "request.key(), RENEWED",
              "fourth-denied-{pid}", "request.generation.to_be_bytes()", "file.sync_all()", "renewed source unavailable",
              "DurableInferenceControl::open(&request.journal_path(&probe)","let mut worker = Command::new(&path)"])
    return {"parent":PARENT, "commit":REV, "tree":TREE, "files":final, "test_only":True,
            "pre_format_tree":plan["before_rustfmt_tree"], "patch_sha256":sha(patch),
            "denial_order_in_source":["fifth","fourth"],"summary_order":["fourth","fifth"]}

def programs(d, events, pins):
    need(set(events)=={"build","dual","capture"},"event coverage")
    for phase,row in events.items():
        need(row["state"]=="succeeded" and row["rc"]==0 and row["step"]=="s193"+phase,
             "outer controller "+phase)
        need(row["dropped_count"]=={"build":2,"dual":1,"capture":0}[phase],"redaction count")
    build,run=events["build"],events["dual"]
    script=build["body"]
    command=run["body"]
    out=build["output"]
    live=run["output"]
    patch,=re.findall(r"^patch=(.*)\.encode\(\)$",script,re.M)
    need(ast.literal_eval(patch)==d["ordinary193/revoke193.patch"],"actual build patch")
    need("cargo=['cargo','+1.96.0']" in script and
         "endswith('#"+FIXTURE+"')" in script and "assert len(pkgs)==3" in script and
         "if n in ('bins','fixture'): assert z.returncode==0" in script,"build gates")
    lockpins=re.findall(r"assert pin\(\(root/[^)]+\).read_bytes\(\)\)=='(\w+)'",script)
    need(lockpins==["73bf08bad9cbc84754a5b67d11fc85128ddb7161a859f33d3148cc4f85df82d0",
                    "8e79248692971fec2e3f1bf04b70110286eaf17cc3a64537361bdae4ac47fd71"],"fixed locks")
    commands=[ast.literal_eval(q) for q in re.findall(r"^execute\('(?:bins|fixture)',(\[.*\])\)$",script,re.M)]
    expect=["build --locked --offline -j 2 -p codex-cli --bin codex -p codex-hepta-neuron --bin hepta-cell-population "
            "-p codex-hepta-infer-worker-host --bin hepta-infer-worker -p codex-hepta-agentd --bin codex-hepta-agentd",
            "test --locked --offline --no-run -p codex-hepta-agentd --test b04_ordinary"]
    need(commands==[a.split() for a in expect],"native build commands")
    need(re.findall(r"^verified (\w+) 22708 ",out,re.M)==[BASE,TREE,TREE] and
         "metadata 3" in out.splitlines() and "results {'bins': 0, 'fixture': 0}" in out.splitlines(),
         "parent and candidate checks before and after")
    logs=re.findall(r"^finish (\w+) 0 ("+HEX+r") ",out,re.M)
    need([k for k,h in logs]==["bins","fixture"],"both build exits")
    need("fixture 57074 "+logs[1][1]+" " in live,"same test binary compile log")
    need("codex-tui\x60 (lib) generated 3 warnings" in out and
         'test "b04_ordinary") generated 1 warning' in out,"reported warnings")
    prev=json.loads(d["normalbuild185/pins185.json"])
    ready=pins["ready"]
    exe=pins["binary"]
    need(pins["tree"]==TREE and pins["fixture"]==FIXTURE and pins["source"]==RECEIVER and
         pins["build"]=="s193build" and pins["tag"]=="s193dual" and
         set(ready)=={exe,"hepta-infer-worker","codex-hepta-agentd","hepta-cell-population","codex"} and
         exe.startswith("deps/b04_ordinary-"),"five program scope")
    need(ready==program_map(out,"ready")==program_map(live,"both"),"built and retained binaries")
    roster=pins["roster"]
    need("roster "+roster+" 29" in out.splitlines() and "extra='"+SELECTOR+": test\\n'" in script and
         "assert roster.count(extra)==1" in script and
         "assert pin(roster.replace(extra,'').encode())=='"+prev["roster"]+"'" in script and
         "assert pin(roster.encode())=='"+roster+"'" in command and
         "assert sel+': test'in roster.splitlines()" in command,"new roster compared to 185")
    require_two=re.search(r"^for name,hint in (.*)\.items\(\):",command,re.M)
    need(require_two and json.loads(require_two[1])==ready and
         "f.stat().st_ino!=g.stat().st_ino and pin(g.read_bytes())==h==pin(f.read_bytes())" in command,
         "separate storage copy")
    controls=dict(re.findall(r'exe/"([^"]+)":"([0-9a-f]{64})"',command))
    need(controls=={k:x["hash"] for k,x in ready.items()},"five at launch")
    need("sel='"+SELECTOR+"'" in command and "rid='native193dual'" in command and
         command.count("\nseal()")==1 and command.count("\n seal()")==1 and
         "assert not (exe/'hepta-infer-worker-b04-retained').exists()" in command and
         "env.pop('HEPTA_B04_RETAINED_SHA256',None)" in command and
         "cmd=[str(binary),'--ignored','--exact',sel,'--test-threads=1','--nocapture']" in command and
         "assert rc==0 and post and [u['active_depth']for u in post]==[1,0]" in command and
         "not f.is_symlink()and pin(f.read_bytes())==h" in command and
         "strip()=='"+TREE+"'and not run('git','diff'" in command,"opt-in invocation and pre/post seal")
    weights=dict(json.loads(re.search(r"^for n,h in (\[.*\]):pins",command,re.M)[1]))
    need(weights==json.loads(d["weight_pins.json"]) and set(weights)=={"manifest.json","0","3","4","current.i16le"}
         and weights["current.i16le"]=="72c6294cd28a71254f3581e96c72a06c1085f54d4b5a2aa6f124d8d1ad921dfe",
         "fixed inputs")
    same={k:ready[k]["hash"]==prev["ready"][k]["hash"] for k in ready if k!=exe}
    need(ready[exe]["hash"]!=prev["ready"][prev["binary"]]["hash"],"different test bytes")
    return {"commands":commands, "compilation_log_pins":dict(logs), "cargo":"1.96.0",
            "binary_identities":ready,"same_as_185":same,"roster":roster,"roster_count":29,
            "weights_sha256":weights["current.i16le"],"rust_warnings_reported":{"codex_tui":3,"ordinary":1},
            "cargo_trnm_rev":FIXTURE,"cargo_trnm_count":3,"locks":lockpins}


def rust(d,events,plan,pins):
    text=d["rev193/caller.log"]
    binary=pins["ready"]
    worker=binary["hepta-infer-worker"]
    facts=caller(text.encode(),plan,worker["hash"]+":"+str(worker["size"]),
                 binary["hepta-cell-population"]["hash"])
    need(facts==json.loads(d["rev193/checked.json"]),"recorded caller verifier")
    live=events["dual"]["output"]
    linked=json.loads(d["rev193/linked193.json"])
    need(linked["caller"]==text,"same native log")
    code,elapsed,size,digest,=re.findall(r"^exit (\d+) ([0-9.]+) (\d+) ("+HEX+r")$",live,re.M)[0]
    need(code=="0" and int(size)==len(text.encode()) and digest==sha(text)==facts["caller_sha256"]
         and float(elapsed)>=facts["seconds"],"Rust command exit")
    cal=json.loads(d["bridge194/second/built.json"])
    ordered(live, ["verified native193dual "+SELECTOR+" "+binary[pins["binary"]]["hash"]+" "+cal["cli"]["sha256"],
                   "prefix ready ","exit 0 ", "B04_NORMAL fourth_receipt=","B04_FIFTH terminal_reopen=",
                   "B04_FOURTH_REVOKED ","B04_NORMAL post_revoke=","B04_FIFTH_REVOKED ",
                   "B04_STOCK fixture_closed=true","test result: ok.","progress [","after [1, 0]",
                   "complete native193dual ","checked native193dual "+sha(linked["verified"])+" "+
                   str(len(linked["verified"].encode()))])
    highlights=[s for s in text.splitlines() if s.startswith(("B04_FOURTH_REVOKED","B04_NORMAL",
        "B04_FIFTH","B04_WINDOW","B04_STOCK","test result:"))]
    need(highlights==[s for s in live.splitlines() if s.startswith(("B04_","test result:"))],
         "same markers and result in supervisor log")
    need(text.count("B04_")==64 and text.count("B04_NORMAL ")==3,"marker and normal count")
    rows=[s.split(" ... ")[-1] for s in text.splitlines() if "B04_" in s]
    prev=json.loads(d["bridge194/first/linked194.json"])["caller"]
    old=[s.split(" ... ")[-1] for s in prev.splitlines() if "B04_" in s]
    removed=rows[:60]+rows[61:]
    need(len(old)==len(removed)==63 and
         [i for i,(x,y) in enumerate(zip(old,removed)) if x!=y]==[49] and
         re.sub(r"remaining_ms=\d+","",old[49])==re.sub(r"remaining_ms=\d+","",removed[49]),
         "prior 194/first marker coverage")
    stage=events["capture"]
    script=stage["body"]
    need("assert hit==cal[n],n" in script and "assert len(entries)==14 and set(cal)==set(entries)" in script
         and "verify106.py','--linked'" in script and "pin(caller)=='"+sha(text)+"'" in script and
         "pin(verified.encode())=='"+sha(linked["verified"])+"'" in script,"capture script scope")
    packed=d["rev193/linked193.json"]
    need(stage["output"].strip()=="sealed "+str(len(packed.encode()))+" "+sha(packed)+" "+sha(text)+" "+
         sha(linked["report"]),"capture linkage")
    return {"standalone":facts,"controller_rc":events["dual"]["rc"],"rust_rc":int(code),
            "caller_outer_seconds":float(elapsed), "calibration_controller_rc":stage["rc"],
            "unchanged_194_first_markers":62,"timer_only_index_zero_based":49,"new_marker_index_zero_based":60,
            "provider_fixture_requests":5,"reference_deliveries":1,"module_operations":8,"journal_frames":3,
            "restarts_in_new_window":3,"cooldown_policy_ms":300000,
            "denied_children_nonzero_asserted_by_rust":2,"denied_exit_codes_in_outer_log":False,
            "saved_receipts_unchanged":True,"actual_worker_received_denied_requests":False}

def chain(d,events):
    raw="bridge194/second/"
    binary=json.loads(d[raw+"built.json"])
    public=json.loads(d["replica188-published.json"])
    cal=json.loads(d[raw+"cli_only_194-raw.json"])
    compared=json.loads(d[raw+"cli_only_194-verified.json"])
    current=json.loads(d["rev193/linked193.json"])
    previous=json.loads(d["bridge194/first/linked194.json"])
    first=json.loads(d["normalbuild185/linked185.json"])
    prior_bin=json.loads(d["bridge194/first/built.json"])
    prior=json.loads(d["bridge194/first/cli_only_194-raw.json"])
    start=events["dual"]
    source=start["body"]
    need(binary["source"]==public["after"]==public["dest"]==RECEIVER and
         binary["fixture_source"]==FIXTURE!=RECEIVER and not binary["production"] and
         binary["tree"]==public["tree"]=="8115338ac6964e52f3717fe210632c8bfa2522e1","separate chain pins")
    need(prior_bin["cli"]==binary["cli"] and prior_bin["helper"]!=binary["helper"] and
         prior_bin["source"]==binary["source"],"two receiver builds")
    need(set(prior)==set(cal) and [k for k in cal if prior[k]!=cal[k]]==["bootstrap.json"]
         and prior["bootstrap.json"][1]==cal["bootstrap.json"][1],"receiver outputs retained")
    actual_pins=dict(re.findall(r"(?:X/)?'?(cli|scr|open106|built.json|cli_only_194-raw.json)'?:'([0-9a-f]{64})'",source))
    expected={k:sha(d[raw+k]) for k in ("built.json","cli_only_194-raw.json")}
    expected.update(cli=binary["cli"]["sha256"],scr=sha(d[raw+"exchange106.py"]),
                    open106=binary["helper"]["sha256"])
    need(actual_pins==expected and "X=r/'step194-second'" in source and
         "verify106.py').read_bytes())=='"+sha(d[raw+"verify106.py"])+"'" in source and
         "strip()=='"+binary["tree"]+"'" in source,"second receiver identity")
    linked={key:[sha(a),sha(b)] for key,(a,b) in cal.items()}
    need(current["calibrated_outputs"]==linked,"all second receiver rows")
    need(previous["calibrated_outputs"]=={key:[sha(a),sha(b)] for key,(a,b) in prior.items()},
         "prior first receiver rows")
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



def verify(d):
    jobs=json.loads(d["events.json"])
    plan=json.loads(d["ordinary193/plan.json"])
    pins=json.loads(d["rev193/pins193.json"])
    code=identity(d,plan,jobs["build"])
    build=programs(d,jobs,pins)
    workflow=rust(d,jobs,plan,pins)
    receiver=chain(d,jobs)
    return {"published":code,"build":build,"rust":workflow,"receiver":receiver,
            "first_calibration_receiver_helper_same_as_second":False,
            "second_calibration_used":True, "only_one_test":True,
            "external_adoption":False,"automatic_regrant":False,"learning_credit_claimed":False,
            "production":False,"hepta_main_merge_checked":False}


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source",action="store_true",help="reproject existing original local files")
    ap.add_argument("--check",action="store_true",help="check the archived summary")
    args=ap.parse_args()
    doc=dump(verify(inputs(args.source)))
    if args.check:
        need(doc==(HERE/"verified.json").read_bytes(),"summary")
        print("OK",sha(doc))
    else:
        sys.stdout.buffer.write(doc)
