"""Joint read-only replay for two test commits. Never imports the recorded commands."""
import argparse
from collections import Counter,defaultdict
import itertools
import json
import re
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from capture import FILES,LEAVES,LOCK,NAMES,blob,decode,dump,info,need,project,sha

BRANCH="feature/chain-cell-transition-evidence-20261227-ce49"
G,L="grid182","late184"
HEADS=[
    ("db73cd192f57f1ed6e9f98d14e9fa1b15deb5087","bfe65a15dbffd956c818c689b3d6ba99cdd0276f"),
    ("076f6daa85c62c55914fb842665c06f83bd33cf0","f569b78e8e7a6bb58a7a64351997222ba762b707"),
    ("f129697bc287204002a7b107f98891dc6479ff17","c1c59858d443a289c1bc87f70d0e5f2bc6ddd6c4")]
PON="store::growth::tests::confirmation::"
GRID_CASES=["growth_receiver_grid_and_both_recovery_entries",
    "growth_receivers_converge_after_opposite_admission_orders_and_restart",
    "growth_confirmation_reaches_independent_native_receiver_and_cold_reopen",
    "growth_clock_batch_tracks_explicit_and_cold_recovery_across_branches",
    "growth_confirmation_distinguishes_two_inclusions_of_one_payment",
    "receiver_wall_clock_and_reopened_history_across_profiles"]
DA="cell::discovery::"
DIR=DA+"directory::"
LATE_CASES=[
    DIR+"late_commit_tests::late_commit_preserves_the_row_and_reconciles_before_clock_reuse",
    DIR+"first_publication_rebinds_reads_and_reopens_without_metadata_writes",
    *(DIR+f"deadline_tests::{mode}_{step}_contention_keeps_original_deadline"
      for mode in ("lookup","publish") for step in ("commit","owner","writer")),
    DIR+"same_clock_tests::server_lookup_reuses_only_a_confirmed_clock_and_rechecks_after_reopen",
    DIR+"same_clock_tests::server_lookup_still_waits_for_commit_and_preserves_the_original_deadline",
    DA+"tests::discovery_and_cell_requests_share_original_connection_and_actual_byte_budgets",
    DA+"tests::provider_identity_survives_budget_refusal_and_consumer_process_restart",
    DA+"tests::first_manifest_read_preserves_cold_warm_status_and_exact_rejection_counts"]
SHA=r"[0-9a-f]{64}"


def inputs(source=False):
    wire=(HERE/"evidence.zb64").read_bytes()
    need(sha(wire)=="0565be682ea5ceb6717fe15486cc2f15a11987eeddce666beabe296b4d2d8da7","evidence wire")
    data=decode(wire)
    need(sha(data)=="cdbc3e026a706a16748db1d2b0586e33c1804ee8f6549500cfc267e96d1f02f9","evidence bytes")
    if source:
        need(project()==data,"original reprojection")
    d=json.loads(data)
    need(set(d)==set(NAMES)|{"gridproof562/grid.log","outer.json"},"packet files")
    return d,json.loads(d["outer.json"])


def gate(mode):
    return dict(result="PASS",mode="--"+mode,project="trillionnium-chain",packages=26,
                branch=BRANCH,remote_policy_mutated=False)


def sources(d,j):
    need(set(j)=={"s182grid","s182pack","s184late","s184pack","s182status","s182check","s182review","s184review"},
         "job selection")
    for tag,row in j.items():
        need(row["host"]==("rog"if tag in ("s182grid","s182pack","s184late","s184pack")else"desktop"),
             "recorded host")
        if tag=="s182review":
            need(row["exit"] is None and row["state"]=="UNKNOWN" and
                 row["script"]==j["s182check"]["script"],"unobserved first review")
        else:
            need(row["state"]=="succeeded" and type(row["exit"]) is int and row["exit"]==0,"outer "+tag)
    status = j["s182status"]["output"].strip().splitlines()
    need(len(status)==3 and status[0].startswith("tip "+HEADS[0][0]+" refs/heads/"+BRANCH+" ")
         and status[1:]==["staged "+HEADS[0][1]+" 0","object 1"],"intermediate checkout")
    result={}
    for n,key in enumerate((G,L)):
        parent,ancestor=HEADS[n]
        revision,tree=HEADS[n+1]
        leaf=blob(d[key+"/"+FILES[key]].encode())
        path=LEAVES[key]
        cfg=json.loads(d[key+"-config.json"])
        want=dict(idx=0,branch=BRANCH,parent=parent,ancestor=ancestor)
        need(all(cfg[k]==v for k,v in want.items()) and cfg["root"]==tree and
             cfg["files"]==[[path,"stage96/"+key+"/"+FILES[key]]],"source config")
        want.update(tree=tree,dest=revision,files=[[path,leaf]])
        need(json.loads(d[key+".json"])==want and json.loads(d[key+"-published.json"])==
             dict(want,after=revision),"publication lineage")
        check=j[("s182check","s184review")[n]]["output"]
        a,b,c,e=[line.strip()for line in check.splitlines() if line.strip()]
        need(json.loads(a)==gate("dev") and json.loads(c)==gate("push") and b==path+" "+leaf
             and e==f"verified {revision} {tree}","local review and readback")
        ci=json.loads(d["cistatus163/"+key+".json"])
        need(ci["repo_full_name"]=="TrillionniumFoundation/Trillionnium-Chain" and
             ci["commit_sha"]==revision and ci["tree"]==tree,"CI target")
        need(all(ci[k]==[]for k in ("push","pull_request","statuses","checks")),"CI capture")
        result[key]=dict(parent=parent,tree=tree,revision=revision,leaf=leaf,
                         ci_observed_at=ci["at"],remote_checks_observed=0,remote_ci_passed=None)
    old=json.loads(d["gridstudy562-published.json"])
    need(old["dest"]==old["after"]=="dfe975f0f85f090154643d40a53f2cb4e253c03b","previous archive")
    anchors={Path(k).name:h for k,h in old["files"]}
    for name in ("formatted.rs","verified.json","SHA256SUMS"):
        need(blob(d["gridproof562/"+name].encode())==anchors[name],"prior object "+name)
    hashes={s.split()[1]:s.split()[0]for s in d["gridproof562/SHA256SUMS"].splitlines()}
    for name in ("verified.json","formatted.rs"):
        need(sha(d["gridproof562/"+name].encode())==hashes[name],"prior manifest")
    need(hashes["jobs.json"]=="f554941ec1072c1c291f169dc1bf13bb306e800b750ce552d11c8f5d9e335049",
         "prior EXPORT source digest")
    prior=json.loads(d["gridproof562/verified.json"])
    need(prior["identity"]["qualification_requested_exits"]==[3]*4 and
         prior["process"]["rustc_link_rc"]==0,"prior build modes")
    grid=d["grid182/combined.rs"].encode()
    append=d["gridproof562/formatted.rs"].encode()
    need(len(append)==8428 and grid.endswith(append) and
         blob(grid[:-len(append)])=="4cedd332746486be9c26a3b798cb4ce66d5ff461","one grid append")
    need(prior["identity"]["leaf"]==result[G]["leaf"] and prior["identity"]["tree"]!=HEADS[1][1] and
         prior["process"]["cargo_exits"]==[101]*3 and prior["process"]["cargo_build_verified"] is False and
         prior["process"]["scheduler_failures"]==2 and prior["open"]==13 and prior["unknowns"]==18
         and not prior["production_activation"],"prior limits preserved")
    late=d["late184/formatted.rs"]
    module="\n#[cfg(all(test, unix))]\nmod late_commit_tests {"
    hook="            #[cfg(all(test, unix))]\n            late_commit_tests::after_commit(deadline);\n"
    main,tail=late.split(module)
    need(main.count(hook)==2 and main.count('cell_discovery_timing!("directory_write_commit", deadline, tx.commit())?;\n'+hook)==2,
         "opt-in position after COMMIT")
    need(blob(main.replace(hook,"").encode())=="f26775106504ce1eab9d8170e2d72f895eac3dd1",
         "restore original directory.rs")
    need(all(x in tail for x in ("thread_local!","armed.take()","#[ignore =",
          "deadline.saturating_duration_since(Instant::now())","Duration::from_secs(2)",
          "OpenFlags::SQLITE_OPEN_READ_ONLY","assert_eq!(timeout, 100)",
          "discovery absolute deadline","assert!(Instant::now() >= deadline);",
          "assert_eq!(stored.wire, row.encode());","assert_eq!(stored.record().unwrap(), *row);",
          "assert_eq!(directory.state.lock().unwrap().db.total_changes(), before);",
          "check(&last, revision + 1, now + 1, revision + 1, &second);")),"late check scope")
    return dict(branch=BRANCH,commits=result,first_review="UNKNOWN",local_status_before_retry=dict(
         checkout=HEADS[0][0],tree=HEADS[0][1],dirty_count=0,proposed_object_lookup_rc=1),
         retries_verified=["s182check"],previous_private_archive=old["dest"],previous_tree=prior["identity"]["tree"],
         previous_cargo_exits=prior["process"]["cargo_exits"],previous_scheduler_failures=2,
         previous_direct_link_rc=0,previous_qualification_exits=[3]*4,
         prior_open_obligations=prior["open"],prior_undefined_parameters=prior["unknowns"],
         receiver_leaf_matches_prior=True,late_hooks_test_unix_only=2)


def commands(j,key):
    r=j[key]
    need(r["lock_sha256"]==LOCK, "lock identity")
    out=r["output"]
    grid=key=="s182grid"
    tree=HEADS[1 if grid else 2][1]
    before=HEADS[0 if grid else 1][1]
    t=re.findall(r"^tree ([a-f0-9]{40}) 5694 36222$",out,re.M)
    need(t==[before]+[tree]*(2 if grid else 4),"tree inventory")
    rows=re.findall(r"^([-a-z]+) ([0-9]+) ([0-9]+) ("+SHA+r") ",out,re.M)
    want=["dev","rustfmt","staged","format","one","all","lint"] if grid else [
          "first-dev","first-rustfmt","first-format","staged-first","build-first","first-lint"]
    need([x[0]for x in rows]==want and all(x[1]=="0" for x in rows),"inner command statuses")
    need(out.strip().endswith(("complete " if grid else "terminal 0 ")+tree),"inner terminal")
    for name,raw in re.findall(r"^([-a-z]+) 0 [0-9]+ [a-f0-9]{64} (\{.*\})$",out,re.M):
        need(json.loads(raw)==gate("staged"if "staged"in name else"dev"),"native preflight")
    need(len(re.findall(r'"remote_policy_mutated": false',out))==2,"native gates")
    return {name:dict(bytes=int(size),sha256=h) for name,rc,size,h in rows}


def frozen_output(raw,chunk,sizes=True):
    body=decode(raw.encode())
    exp=f"frozen {len(raw)} {sha(raw.encode())} {len(body)} {sha(body)}"
    need(chunk.splitlines()[0].startswith(exp+" ") if sizes else chunk.splitlines()[0]==exp,"capture seal")
    return body


def grid_observations(rows):
    modes=list(itertools.product((False,True),repeat=2))
    paths=["A"*k+"B"*8+"A"*(7-k) for k in range(8)]+["B"*k+"A"*7+"B"*(8-k)for k in range(1,8)]
    ordered=list(itertools.product(paths,modes))
    need(len(rows)==len(ordered)==60,"store count")
    checks=defaultdict(set)
    first=Counter()
    ids={}
    tips={}
    edge_rows={}
    gen_counts=Counter()
    same_payment=set()
    common=set()
    clock=[]
    confirmed=0
    activations=0
    for sample,(path,mode) in zip(rows,ordered):
        need(sample["route"]==path and all(type(f)is bool for f in sample["cold"])
             and tuple(sample["cold"])==mode and len(sample["trace"])==15,"route and mode")
        side="A" if path[-1]=="B" else "B"
        first[side]+=1
        i=k=0
        genesis=sample["views"][0]["batch"]["observations"][0]["genesis"]
        for letter,triple in zip(path,sample["trace"]):
            edge=(i,k,letter)
            checks[mode].add(edge)
            need(edge_rows.setdefault(edge,triple)==triple,"same admission edge")
            i+=int(letter=="A")
            k+=int(letter=="B")
            h=(i if letter=="A" else k)+1
            block,tip,g=triple
            need(re.fullmatch(SHA,block)and ids.setdefault((letter,h),block)==block,"admission identity")
            active=(i==7 or k==8)
            need(type(g)is int and g==int(active) and tip==(
                ids[(side,8 if side=="A"else 9)] if active else genesis),"first endpoint and generation")
        need((i,k)==(7,8)and len(sample["views"])==6,"path and read count")
        second=2 if side=="A" else 1
        per_view=[(side,8 if side=="A"else 9,1),("B",9,second),("B",10,second+1),("B",10,second+1),
                  ("A",11,second+2),("A",11,second+2)]
        for v,(winner,h,generation) in zip(sample["views"],per_view):
            need(v["balances"]==[9998701,1000]and v["nonces"]==[2],"business readback")
            obs=v["batch"]["observations"]
            need(len(obs)==2 and v["batch"]["ancestry_checked"]==h and
                 v["batch"]["distinct_bodies_checked"]==2,"two bodies")
            now=obs[0]["observed_now"]
            need(type(now)is int and now==obs[1]["observed_now"],"one batch clock")
            clock.append(now)
            gen_counts[str(generation)]+=1
            for x,leg,inc in zip(obs,"AB",(2,4)):
                same_payment.add(x["transaction"])
                common.add((x["network"],x["parameters"],x["genesis"],x["policy"]))
                need(x["active_generation"]==generation and x["observed_height"]==h and
                     x["included_height"]==inc and x["included_block"]==ids[(leg,inc)],"inclusion identity")
                need(tips.setdefault((winner,h),x["observed_tip"])==x["observed_tip"],"view tip")
                live=leg==winner
                dist=h-inc
                need(x["reorged"]is (not live) and x["depth"]==(dist if live else None) and
                    x["work_delta"]==(f"{2*dist:0128x}"if live else None),"active membership")
                need(x["required_work_delta"]==f"{12:0128x}" and
                     x["confirmed"] is (live and dist>=6 and dist*2>=12),"development threshold")
                need(x["execution_authority"] is False and x["finalized"] is False,"no authority")
                confirmed+=int(x["confirmed"])
                activations+=int(live)
    need(len(same_payment)==len(common)==1 and len(set(ids.values()))==15 and
         len(set(tips.values()))==4 and all(tips[k]==ids[k] for k in (("A",8),("B",9))),"histories")
    all_edges={(i,j,s)for i in range(8) for j in range(9) for s in "AB"
               if i<7 and s=="A" or j<8 and s=="B"}
    need(len(all_edges)==127 and all(checks[m]==all_edges for m in modes),"four-mode edge coverage")
    need(confirmed==272 and activations==360 and first=={"A":32,"B":28},"business counts")
    need(sorted(clock)==clock,"observed clock order")
    return dict(stores=60,routes=15,modes=4,edges_per_mode=127,trace_rows=900,views=360,
                active=activations,inactive=720-activations,confirmed=confirmed,rows=720,
                first=dict(first),generation_counts=dict(gen_counts),effective_authority_rows=0,
                seconds=[clock[0],clock[-1]],distinct_seconds=len(set(clock)))


SUMMARY=r"test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; (\d+) filtered out; finished in ([.0-9]+)s"


def compare(previous,current):
    facts=[]
    clocks=[]
    peeled=[]
    for body in (previous,current):
        rows=json.loads(body)
        need(json.dumps(rows,sort_keys=True).encode()==body,"canonical grid receipt")
        facts.append(grid_observations(rows))
        times=[]
        for sample in rows:
            for view in sample["views"]:
                lhs,rhs=view["batch"]["observations"]
                now=lhs.pop("observed_now")
                need(now==rhs.pop("observed_now"),"one time per batch")
                times.append(now)
        peeled.append(dump(rows))
        clocks.append(times)
    need(peeled[0]==peeled[1],"all non-clock fields")
    changes=sum(a!=b for a,b in zip(*clocks))
    need(changes==360 and clocks[0][-1]<clocks[1][0],"later grid capture")
    report=dict(previous=sha(previous),current=sha(current),stores=60,modes=4,edges=127,
                trace_rows=900,views=360,observations=720,changed_clock_batches=changes,
                other_diffs=0,seconds=[f["seconds"] for f in facts],full_production=False)
    return report,facts


def grid(d,j):
    steps=commands(j,"s182grid")
    program="\n".join(j["s182grid"]["command_lines"])
    src=d["grid182/combined.rs"]
    need(all(s in program for s in ("'--locked','--offline','--all-features'",
        "'trnm-pon-node','--lib'",PON,"'--ignored','--exact','--nocapture'",
        "'--include-ignored','--exact'","'clippy',*args,'--tests','--','-D','warnings'")),
        "grid selectors and lint")
    need(all(f"fn {s}()"in src and s in program for s in GRID_CASES),"grid selector names")
    lines=j["s182grid"]["output"]
    append=d["gridproof562/formatted.rs"].encode()
    need(f"stage {HEADS[1][1]} {blob(src.encode())} {sha(src.encode())} {len(append)} {sha(append)}"
         in lines.splitlines(),"grid source identity")
    summaries=re.findall(SUMMARY,lines)
    need([(p,f)for p,f,s in summaries]==[("1","1710"),("6","1705")],"one then six")
    oldlog=d["gridproof562/grid.log"]
    need(sha(oldlog.encode())=="779c044459cdcae90151d88a8e27a8bfd78deadfafe85df687167ecb3b431742"
         and re.findall(SUMMARY,oldlog)==[("1","1710","41.60")],"previous native output")
    prior=[json.loads(x.split("PON_RECEIVER_GRID ",1)[1]) for x in oldlog.splitlines()if "PON_RECEIVER_GRID "in x]
    old=decode(d["grid182/old.zb64"])
    need(old==json.dumps(prior,sort_keys=True).encode(),"previous canonical rows")
    pack=j["s182pack"]["output"]
    new=frozen_output(d["grid182/raw182.zb64"],pack)
    need(f"proof {sha(new)} {len(new)} 60" in lines.splitlines(),"new grid result")
    seal,one,partial=pack.splitlines()
    home=steps["one"]
    tag=f"{home['bytes']} {home['sha256']}"
    need(seal.endswith(" "+tag) and one.startswith("one "+tag+" "),"one complete")
    early=j["s184pack"]["output"].splitlines()[1]
    need(early.startswith("one.log 288131 0abeec966bb6ff14ab1b635808d40eb68600ab9d6b0ada888662a5bb55f1aa43 20 ")
         and partial.startswith("all 673 39f726422da9ab11584b708ed375560f6b360a52dcd3fe081894ece43598d219 ")
         and 288131<home["bytes"] and 673<steps["all"]["bytes"],"intermediate size snapshots")
    comparison,facts=compare(old,new)
    need(dump(comparison)==dump(json.loads(d["grid182/result.json"])),"prior comparison output")
    counts=json.loads(d["gridproof562/verified.json"])["native"]
    a=facts[0]
    need(all(counts[k]==a[k] for k in ("generation_counts","first","seconds","distinct_seconds"))
         and counts["forward_observed"]==dict(active=a["active"],inactive=a["inactive"],
         confirmed=a["confirmed"],raw_rows=a["rows"]) and counts["per_mode_edges"]==[127]*4,
         "earlier signed-off facts")
    return dict(comparison=comparison,observed=facts[1],cases=[PON+s for s in GRID_CASES],
        passed_by_command=[1,6],distinct=6,intermediate_log_sizes_only=dict(one=288131,all=673),
        final_log_metadata=steps,all_features=True,full_new_stdout_archived=False,
        old_stdout=info(oldlog.encode()),route_words_possible=6435)


def late_cases(rows):
    expected=[[p,r,"2","2"if r=="true" else"3","3"if r=="true" else"4"]
              for p in ("true","false")for r in ("false","true")]
    need(rows==expected,"post-commit reconciliation")
    return expected


def late(d,j):
    steps=commands(j,"s184late")
    src=d["late184/formatted.rs"].encode()
    lines=j["s184late"]["output"]
    need(f"tree-candidate {HEADS[2][1]} {blob(src)} {sha(src)}" in lines.splitlines(),"late source")
    raw=frozen_output(d["late184/raw184.zb64"],j["s184pack"]["output"],False)
    files=json.loads(raw)
    need(set(files)=={"calls.jsonl","attempts.jsonl"}|{f"first-test-{n}.log"for n in range(13)},
         "raw replay members")
    calls=[json.loads(x) for x in files["calls.jsonl"].splitlines()]
    a=["--manifest-path","trillionnium/Cargo.toml","-p","trnm-data-availability"]
    opts=["--locked","--offline",*a,"--lib"]
    need([c["cmd"] for c in calls]==[
        ["bash","scripts/project-preflight.sh","--dev"],
        ["rustfmt","--edition","2021","--config","skip_children=true",LEAVES[L]],
        ["cargo","fmt",*a,"--","--check"],
        ["bash","scripts/project-preflight.sh","--staged"],
        ["cargo","test",*opts,"--no-run"],
        ["cargo","clippy",*opts,"--tests","--","-D","warnings"]],"default-feature build commands")
    for c,n in zip(calls,steps):
        need(c["log"]==n+".log" and c["rc"]==0 and
             dict(bytes=c["size"],sha256=c["sha256"])==steps[n],"calls and outer metadata")
    (binary,h,roster),=re.findall(r"^ready first (\S+) ("+SHA+") ("+SHA+r") 1002$",lines,re.M)
    attempts=[json.loads(x)for x in files["attempts.jsonl"].splitlines()]
    need(len(attempts)==13 and "selected 13"in lines.splitlines() and
         "codes "+str([0]*13) in lines.splitlines(),"selected and completed")
    details=[]
    for i,(case,r) in enumerate(zip(LATE_CASES,attempts)):
        label=f"first-test-{i}"
        log=files[label+".log"]
        argv=[case,"--exact","--nocapture","--test-threads=1"]+(["--ignored"]if i in (0,11) else[])
        meta=info(log.encode())
        need(r==dict(label=label,binary=binary,sha256=h,argv=argv,file=label+".log",rc=0,
                     bytes=meta["bytes"],output_sha256=meta["sha256"],elapsed_ns=r["elapsed_ns"])
             and type(r["elapsed_ns"])is int and r["elapsed_ns"]>0,"attempt "+label)
        need(f"run {label} 0 {meta['sha256']} " in lines,"outer stdout "+label)
        count=3 if i==11 else 1
        summaries=re.findall(SUMMARY,log)
        need(log.count("running 1 test")==log.count("test "+case+" ... ")==count and
             log.count("test result:")==count and
             [(p,f)for p,f,s in summaries]==[("1","1001")]*count,"Rust summary "+label)
        details.append(dict(case=case,ignored_selected=i in (0,11),passed_summaries=count,**meta))
    need(attempts[0]["elapsed_ns"]>=8_000_000_000,"four post-commit waits")
    consumers=re.findall(r"consumer pid=(\d+) sequence=(\d+) case=(\w+) retained=(\d+)",files["first-test-11.log"])
    need([row[1:] for row in consumers]==[(n,k,"1") for n in ("1","2") for k in ("connection","byte")]
         and consumers[0][0]==consumers[1][0]!=consumers[2][0]==consumers[3][0],"consumer restarts")
    markers=r"DISCOVERY_LATE publish=(true|false) reopen=(true|false) durable=(\d+) reconciled=(\d+) final=(\d+)"
    rows=late_cases([list(x)for x in re.findall(markers,files["first-test-0.log"])])
    need(re.findall(markers,lines)==list(map(tuple,rows)),"outer late cases")
    expected=dict(artifact=blob(src),tree=HEADS[2][1],verified_tests=13,cases=rows,
                  clock="test-only wait after actual COMMIT",production=False,physical_disk_latency_solved=False)
    need(dump(expected)==dump(json.loads(d["late184/result.json"])),"original late checks")
    return dict(results=expected,distinct=len(details),passed_summaries=sum(x["passed_summaries"]for x in details),
                consumer_subprocesses=2,stdout=details,default_features=True,
                executable_sha256=h,roster_sha256=roster,command_metadata=steps)


def verify(source=False):
    d,j=inputs(source)
    rev=sources(d,j)
    g=grid(d,j)
    l=late(d,j)
    return dict(publication=rev,lock_sha256=LOCK,grid=g,late=l,
                command_wrapper_exits={key:v["exit"]for key,v in j.items()},
                distinct_selected_across_two_trees=g["distinct"]+l["distinct"],
                combined_native_rerun_on_second_tree=False,workspace_qualification=False,
                production_activation=False,remote_ci_approval=None)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--source",action="store_true",help="compare the local original source snapshot")
    p.add_argument("--check",action="store_true",help="require the signed-off summary")
    args=p.parse_args()
    output=dump(verify(args.source))
    if args.check:
        need(output==(HERE/"verified.json").read_bytes(),"summary bytes")
        print("OK",sha(output))
    else:
        sys.stdout.buffer.write(output)
