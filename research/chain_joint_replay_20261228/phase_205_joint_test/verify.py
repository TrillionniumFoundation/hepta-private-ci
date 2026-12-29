"""Read the sealed local C1 run. Only Python stdlib, no command execution or network."""
from pathlib import Path
import argparse
import ast
from collections import Counter
import json
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import scope
from scope import sha,need,REF,CRATES,MAIN,TARGETS,CHAIN,TESTS,lookup
from project import TASKS, GATE, project

HEAD="99b1e9ea3e9a7730b310d6b9faa12e34166064a9"
TREE=REF["197"][1]
PRE="53b62aded32314c64c149b6b25c996ef1fbbaf98414e4cec322ca4ae2e3504a9"
RAW="8f639027435817f396a9d212054be2b9397cb65bf8ccbd53c864d9a868c7ea3a"
SAFE="3e435dd9907ed1b41d82b4b1cedb08d20ee6b89f67093b8e02acbcc5f6d667b3"
BINARY={"bytes":563915296,"sha256":"9a91a0bf0a1963bc5ae9405faa93769c33ac854acaeafaa433ea4f5dda700da3"}
CODE="9ce224867abe9e758ecfffbcf1d83c934009acb9e33fd2115e0b793de7353b67"
EXACT="0dbe655ce96c022f56372cdbb406b005c79a1134e5375bbde9605533b0b785d6"
EVENTS="9924c4aabb09b60a79a1ec2216d75a3ce0bfb596120c6ee2354db327a2d1245b"
INVENTORY="fb85fbec4666d4d70e1098f0f7247ac13b2a87fc19d1e8b1230b765e227db1f0"
HEX=r"[a-f0-9]{64}"
STAMP=r"2026-12-29T[0-9:]{8}Z"
START="    Starting 571 tests across 32 binaries (37 tests skipped)"
END="     Summary [ 182.071s] 571 tests run: 571 passed, 37 skipped"
PASS=re.compile(r" +PASS \[ *(\d+\.\d{3})s\] \( *(\d+)/571\) (\S+) (\S+)")
BASELINE="ordinary_turn_denies_both_saved_requests_after_final_revoke"
PUBLISHED_ROWS=97


def pinned(name,h):
    b=(HERE/name).read_bytes()
    need(sha(b)==h,"wrong sealed input "+name)
    return b


def logs(data):
    cases=data["jobs"]
    need(set(cases)==set(list(TASKS)[:3+int(INVENTORY is not None)]),"job list")
    need(len({v["job_digest"]for v in cases.values()})==len(cases),"job linkage")
    for k,v in cases.items():
        need(v["state"]=="succeeded" and type(v["exit"]) is int and v["exit"]==0 and
             re.fullmatch(HEX,v["job_digest"]),"outer result "+k)
        src=v["body"].replace("'<FAMILY1>'","'/home/'").replace("'<FAMILY2>'","'/Users/'").encode()
        need(data["pins"]["source197/"+TASKS[k]+".py"]==[len(src),sha(src)],"runner "+k)
        for n in ("logs/rog-"+k+"-succeeded.json","runs/rog-"+k+".py","runs/rog-"+k+".job"):
            size,h=data["pins"][n]
            need(size>0 and re.fullmatch(HEX,h),"provenance "+n)
    test=cases["s198full"]["body"]
    expect=[s for s in test.splitlines()if s.startswith("code=")]
    need(len(expect)==1 and sha(ast.literal_eval(expect[0][5:]).encode())==CODE,"scope197 exact preflight")
    need(all(k in test for k in
         ("NEXTEST_TEST_THREADS='2'","CARGO_BUILD_JOBS='2'","CARGO_NET_OFFLINE='true'",
          "RUSTUP_TOOLCHAIN='1.96.0'","'--all-tracked','--metadata-stdin','--codex'",
          "a=inspect('before')","c=inspect('after')","assert a==c","sys.exit(rc)")),
          "test setup")
    need("shutil.disk_usage(d).free>45*1024**3"in cases["s197current"]["body"]and
         "args=[*cargo,'build','--locked','--offline','-j','2','-p','codex-cli','--bin','codex']"
          in cases["s197current"]["body"],"CLI build")
    need("replace(str(Path.home()),'<HOME>')"in cases["s205collect"]["body"]and
         "assert before==(w/'after.json').read_bytes()"in cases["s205collect"]["body"],
         "collector performs redaction after original comparison")
    return {k:v["output"].rstrip("\n").splitlines()for k,v in cases.items()}


def tree_check(w,data,pre):
    earlier=scope.verify(w)
    nodes=scope.reconstruct(w)
    pub=data["publication"]
    need((pub["parent"],pub["ancestor"])==REF["192"]and pub["tree"]==TREE and
         pub["after"]==pub["dest"]==HEAD and pub["branch"]=="feature/hepta-chain-joint-26b5-ce49",
         "private joint branch published identity")
    delta={p:["100644",h]for p,h in pub["files"]}
    need(len(delta)==len(pub["files"])==PUBLISHED_ROWS and
         sum(Path(p).name not in nodes["192"].get(str(Path(p).parent),{}) for p in delta)==49,"published file count")
    need(scope.edits(nodes["192"],delta)==nodes["197"],"full publication overlay vs 193 + 133")
    need(scope.root(nodes["197"],True)==pre["tree"]==TREE,"linked directory witness")
    need(pre["tag"]=="197"and pre["reference_commit"]is None and pre["executed_tests"]==0 and
         pre["tracked"]==22838 and pre["all_tracked_verified"]is True and pre["docs_modules_verified"]==114,
         "checkout vs standalone preflight")
    need(pre["codex"]==BINARY and pre["c1_exact"]==8 and
         pre["metadata"]=={"bins":[list(k)for k in scope.BINS],"chain_packages":3,
                 "driver_targets":list(TARGETS),"joint_revision_checked":CHAIN,"packages":list(CRATES)},
         "selected preflight metadata")
    files=pre["selected_files"]
    need(len(files)==25,"direct inputs")
    aux={d+"/"+k:v for d,rows in w["helper_trees"].items()for k,v in rows.items()}
    for path,info in files.items():
        leaf=aux[path]if path in aux else lookup(nodes["197"],path)
        need(leaf and leaf[1]==info["blob"]and info["bytes"]>0 and re.fullmatch(HEX,info["sha256"]),
             "input "+path)
    for path,h in scope.LOCKS.items():
        need(files[path]["sha256"]==h,"joint lock")
    for path in MAIN:
        if path!=scope.LIB:
            need(files[path]["sha256"]==w["c1"]["measured"][path]["sha256"],"C1 source "+path)
        else:
            need(files[path]["blob"]==scope.SAVED,"joint exports")
    need(data["pins"][GATE][1]==w["file_pins"][GATE],"gate identity")
    old=data["prior_summaries"]
    gates=earlier["c1"]["original_gate"]
    need(set(old)==set(gates) and all(old[k]["rc"]==gates[k]["rc"] for k in old),"old gate outcomes")
    need(old["tests"]["summary"]==[] and
         old["tests2"]["summary"]==["     Summary [  90.941s] 553 tests run: 550 passed, 3 failed, 6 skipped",
                                    "error: test run failed"]and
         old["tests3"]["summary"]==["     Summary [   1.195s] 3 tests run: 3 passed, 0 skipped"],"old gates")
    return earlier,nodes


def receipts(log,pre,nodes):
    b=log["s197current"]
    stamp=lambda p:[s[len(p):]for s in b if s.startswith(p)]
    vcs=[s.split()for s in b if s.startswith("verified ")]
    need([s[1:3]for s in vcs]==[[REF["193"][1],"22708"],[TREE,"22838"]] and
         b[1]=="combined "+TREE and b[6]=="metadata 3","staged root")
    need([s for s in b if s.startswith("mode ")]==
         ["mode "+k+" "+nodes["197"]["."][k][1]for k in ("experiments","research","tools")],
         "replacement trees")
    need([s for s in b if s.startswith("program ")]==[
        "program cargo 0 cargo 1.96.0 (30a34c682 2026-05-25)",
        "program just 0 just 1.58.0",
        "program cargo 0 cargo-nextest 0.9.154 (9849ad241 2026-12-14)"],"tool versions")
    build=stamp("build ")
    need(len(build)==1 and build[0].split()[:3]==["0","80026","3631ff19502f068695f6a8b07a9e034eb0dfa839ba7621c1b015c59a6e660b2b"],
         "codex build result")
    need(len(stamp("codex "))==1 and b[-1].startswith("codex 563915296 "+BINARY["sha256"]+" "),"codex binary")
    rd=log["s198full"]
    need(len(rd)==6,"single just test invocation")
    for when,s in (("before",rd[0]),("after",rd[-1])):
        prefix="preflight "+when+" 6216 "+PRE+" 8 22838 "+str(BINARY)+" "
        need(s.startswith(prefix)and re.fullmatch(STAMP,s[len(prefix):]),"preflight "+when)
    need(rd[1].startswith("begin "+repr(scope.COMMAND)+" ")and
         rd[2].startswith("terminal 0 143233 "+RAW+" ")and rd[3:5]==[START,END],"native terminal and summary")
    times=[s[-1]for s in vcs]
    times+=[stamp("codex ")[0].split()[-1]]+[s.split()[-1]for s in (rd[0],rd[1],rd[2],rd[-1])]
    need(all(re.fullmatch(STAMP,t)for t in times)and times==sorted(times),"build before tests")
    need(log["s205collect"]==["preflight 6216 0 0","test 143233 152 571","capture 38460 "+EXACT,"exe 0"],
         "same raw files and no executable deps at collection")
    return {"before":times[-4],"begin":times[-3],"terminal":times[-2],"after":times[-1],
            "command":scope.COMMAND,"test_rc":0,"codex_rc":0,"codex":pre["codex"],
            "preflight_sha256":PRE,"index_sha256":pre["index_sha256"],"preflight_executed_tests":0,
            "matched_selected_files":25,"all_tracked_checked_by_runner":pre["tracked"],
            "unredacted_original_bytes":143233,"unredacted_original_sha256_from_receipt":RAW,
            "unredacted_bytes_rederived":False,"capture_present_deps_executables":0}


def parse(raw):
    rows=raw.splitlines()
    need(rows.count(START)==rows.count(END)==1 and rows[-1]==END,"unique Nextest summary")
    need(rows[0]=='RUST_MIN_STACK=8388608 NEXTEST_PROFILE=local python3 ../scripts/run-nextest.py "$@"',
         "actual recipe")
    i=rows.index(START)
    need(re.fullmatch(r" Nextest run ID [0-9a-f-]{36} with nextest profile: local",rows[i-1])and
         rows[i-3]=="    Finished \x60test\x60 profile [unoptimized] target(s) in 7m 35s",
         "profile and build summary")
    need(rows[i-2]==rows[-2]=="────────────"and
         not any(re.match(r" *(PASS |FAIL |SKIP |Starting |Summary |error:)",s)for s in rows[:i]),"one run")
    events=[]
    for n,line in enumerate(rows[i+1:-2],1):
        match=PASS.fullmatch(line)
        need(match and int(match[2])==n,"native PASS ordinal "+str(n))
        binary,name=(match[3],match[4])
        need(binary.split("::")[0]in CRATES and ":::"not in binary,"package")
        events.append((binary,name))
    need(len(events)==len(set(events))==571,"571 unique package-qualified names")
    counts=Counter(b for b,name in events)
    packages=Counter(b.split("::")[0]for b,name in events)
    need(packages==dict(zip(CRATES,(159,65,347)))and len(counts)==27 and counts[CRATES[2]]==286,
         "package totals")
    warns=[s for s in rows[:i]if s.startswith("warning: ")]
    need(len(warns)==99 and sum(s.startswith("warning: \x60")for s in warns)==16,"warning headers")
    info={"tests":571,"passed":571,"skipped":37,"total":608,"summary_seconds":"182.071",
          "declared_binaries":32,"binaries_with_pass":len(counts),"pass_per_binary":dict(counts),
          "pass_per_package":dict(packages),"run_id_sha256":sha(rows[i-1].split()[3].encode()),
          "ordered_names_sha256":sha("".join(k+"\t"+n+"\n"for k,n in events).encode()),
          "warning_headers":99,"crate_summary_headers":16,"deprecated_headers":sum(
              s.startswith("warning: use of deprecated ")for s in warns),
          "first_profile":"local","projected_log_bytes":len(raw.encode()),"projected_log_sha256":sha(raw.encode())}
    return events,info

def map_prior(w,older,nodes,events):
    # Exact crate + test identities, not a search in warning text.
    line={k:i for i,k in enumerate(events,1)}
    rows=[]
    for group in older["existing_883_tests"]:
        command=group["command_in_record"]
        pkg=command[command.index("-p")+1]
        selector=command[command.index("-p")+2]
        matches={(b,n) for b,n in events if b==pkg and selector in n}
        names={(pkg,n)for n in group["identities"]}
        need(len(names)==group["passed"] and matches==names,"legacy selector delta "+selector)
        for b,n in sorted(names):
            path,num=w["historical"]["cases"][n]
            source=w["historical"]["sources"][path]
            need(lookup(nodes["197"],path)==lookup(nodes["883"],path)==["100644",source[0]],
                 "historical case source identity")
            rows.append({"selector":selector,"package":b,"name":n,"pass_ordinal":line[(b,n)],
                         "unchanged_test_source":path,"line_in_historical_source":num,"blob":source[0]})
    need(len(rows)==len({r["pass_ordinal"]for r in rows})==39,"distinct old tests")
    need(Counter(r["selector"]for r in rows)==dict(zip(
         ("research_joint_portfolio","retained_selection","joint_","modality_portfolio"),(7,4,22,6))),
         "historical denominators")
    matched={r["pass_ordinal"]for r in rows}
    need(all(events[n-1][0]in CRATES for n in matched),"library labels only")
    current=[]
    for target,ncases in zip(TARGETS,[1,3,1],strict=True):
        path=TESTS+target+".rs"
        names=[(n,line[(b,n)])for b,n in events if b==CRATES[2]+"::"+target]
        need(len(names)==ncases,"recorded driver coverage")
        current.append({"target":target,"current_cases":names,"blob_main192":lookup(nodes["192"],path)[1],
                        "blob_joint197":lookup(nodes["197"],path)[1]})
    need([x["blob_main192"]==x["blob_joint197"]for x in current]==[False,False,True],"driver lineage")
    b04={b+" "+n:line[(b,n)] for b,n in events if b.startswith(CRATES[2]+"::b04_")}
    need(len(b04)==4 and all(BASELINE not in k for k in b04),"B04 scope")
    return {"same_883_tests":rows,"named_driver_targets":current,"targeted_old_individual_names_known":False,
            "b04_integration_passes":b04,"193_dual_revocation_in_pass_lines":False,
            "prior_883_count_already_in_571":39,"old_three_driver_count_already_in_571_assumed":False}


def read_inputs(source=None):
    proof=pinned("proof.zb64",scope.WITNESS)
    exact=pinned("exact.zb64",EXACT)
    records=scope.load(pinned("events.zb64",EVENTS))
    inv=pinned("inventory.zb64",INVENTORY)if INVENTORY else None
    if source:
        need(project(source,inv is not None)==records,"raw receipts vs projection")
        need((source/"c1scope197/proof.zb64").read_bytes()==proof,"C1 scope bytes")
        need((source/"source197/exact.zb64").read_bytes()==exact,"redacted original bytes")
        if inv:
            need((source/"source197/inventory.zb64").read_bytes()==inv,"later inventory")
    return scope.load(proof),scope.load(exact),records,inv


def assess(inputs):
    w,x,data,inv=inputs
    need(set(x)=={"preflight","test"}and sha(x["preflight"].encode())==PRE and
         len(x["preflight"].encode())==6216,"actual preflight")
    pre=json.loads(x["preflight"])
    earlier,nodes=tree_check(w,data,pre)
    log=logs(data)
    job=receipts(log,pre,nodes)
    raw=x["test"]
    events,run=parse(raw)
    need(raw.count("<HOME>")==152 and all(s not in raw for s in ("/home/","/Users/","/root/","/workspace/"))
         and len(raw.encode())==142169 and sha(raw.encode())==SAFE,"exact desensitized log")
    coverage=map_prior(w,earlier,nodes,events)
    followup=roster(inv,log,events,job)if inv is not None else {"available":False,"cannot_allocate_skips":True}
    identity={"branch":data["publication"]["branch"],"published":HEAD,"tree":TREE,
              "parent":REF["192"][0],"prior_193_codex_rs_unchanged":True,
              "codex_rs_tree":nodes["197"]["."]["codex-rs"][1],
              "publication_edits":97,"new_files":49,"changes_relative_to_193":133,
              "chain_packages":3,"chain_rev":CHAIN,"joint_lock_sha256":scope.LOCKS,
              "matching_c1_blobs":pre["c1_exact"],"all_nine_byte_equal":False,
              "merged_lib":earlier["c1"]["merged"],"c1_original":REF["c1"][0]}
    need(nodes["197"]["."]["codex-rs"]==nodes["193"]["."]["codex-rs"],"source joint subtree")
    report={"identity":identity,"prior_original_gate":earlier["c1"]["scope_receipt"],
            "prior_exit_codes":{k:v["rc"]for k,v in earlier["c1"]["original_gate"].items()},
            "execution":job,"native":run,"history_overlap":coverage,"later_inventory":followup,
            "outer_jobs":{k:{"state":v["state"],"exit":v["exit"],
                 "receipt_sha256":data["pins"]["logs/rog-"+k+"-succeeded.json"][1]}for k,v in data["jobs"].items()},
            "warning_free_claim":False,"fresh_production_adoption":False,"full_repository_claim":False,
            "metrics_or_effectiveness_claim":False,"chain_executed_here":False}
    return report,events


def output(report):
    return (json.dumps(report,sort_keys=True,indent=2)+"\n").encode()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,help="also compare local stage96 raw originals")
    parser.add_argument("--check",action="store_true")
    parser.add_argument("--list",action="store_true",help="print the recorded PASS order only")
    args=parser.parse_args()
    report,events=assess(read_inputs(args.source))
    data=output(report)
    if args.check:
        need(data==(HERE/"verified.json").read_bytes(),"recorded statistics")
    if args.list:
        for i,(b,n)in enumerate(events,1):
            print(str(i)+"\t"+b+"\t"+n)
    elif not args.check:
        sys.stdout.buffer.write(data)
    else:
        print("PASS 571 / SKIP 37, exact legacy subset 39 / 39, later inventory:",
              report["later_inventory"]["available"])

def roster(blob,log,events,test_run):
    lines=log["s205roster"]
    cmd=["cargo","+1.96.0","nextest","list","--locked","--offline","--message-format","json",
         "-p",CRATES[0],"-p",CRATES[1],"-p",CRATES[2]]
    need(lines[0]=="existing 0 True"and lines[1].startswith("begin "+repr(cmd)+" ")and
         lines[2].startswith("exit 0 ")and lines[3].startswith("fields "),"post-test inventory invocation")
    started,finished=(lines[i].split()[-1]for i in (1,2))
    need(re.fullmatch(STAMP,started)and re.fullmatch(STAMP,finished)and
         test_run["after"]<started<=finished,"inventory was obtained after test")
    raw_size,raw_sha=lines[2].split()[2:4]
    need(int(raw_size)>0 and re.fullmatch(HEX,raw_sha),"list stdout metadata")
    inv=scope.load(blob)
    need(lines[3].endswith(" "+str(len(inv)))and len(lines)==len(inv)+5 and
          lines[-1]==f"saved {len(blob)} {sha(blob)} 608","inventory counts")
    found={}
    for row in lines[4:-1]:
        binary,n,ign,size,h=row.split()
        need(binary not in found and binary in inv,"unique subsequent suite")
        item=inv[binary]
        need(set(item)=={"file","bytes","sha256","tests"}and "/"not in item["file"]and
             item["bytes"]==int(size)>0 and re.fullmatch(HEX,item["sha256"]) and item["sha256"]==h,
             "relisted program inventory")
        tests=item["tests"]
        need(len(tests)==int(n)and all(type(t["ignored"])is bool for t in tests.values())and
              sum(t["ignored"]for t in tests.values())==int(ign),"listing totals by suite")
        found[binary]=tests
    lineset=set(events)
    ignored=set()
    plain=set()
    package=Counter()
    missing=Counter()
    bins={}
    for binary,tests in sorted(found.items()):
        pkg=binary.split("::")[0]
        need(pkg in CRATES,"inventory package")
        package[pkg]+=len(tests)
        n=0
        for name,t in tests.items():
            need(t["kind"]=="test" and t["filter-match"]==(
                {"reason":"ignored","status":"mismatch"}if t["ignored"] else {"status":"matches"}),
                "nextest active or ignored status")
            if t["ignored"]:
                ignored.add((binary,name))
                missing[pkg]+=1
                n+=1
            else:
                plain.add((binary,name))
        bins[binary]={"listed":len(tests),"ignored":n,"passed":sum(b==binary for b,_ in events)}
    need(len(found)==32 and len(ignored)==37 and len(plain)==571 and plain==lineset and not ignored&lineset,
         "relisted active set vs actual pass pairs")
    need(package==dict(zip(CRATES,(159,65,384)))and missing=={CRATES[2]:37} and
         all(b.startswith("codex-hepta-ndu::bin/") for b,t in found.items() if not t)
         and sum(not t for t in found.values())==5,"later inventory distribution")
    need(Counter(b for b,_ in ignored)=={CRATES[2]+suffix:count for suffix,count in
         (("",2),("::b04_ordinary",27),("::b04_withdraw",1),("::cognitive_product_e2e",4),
          ("::native_terminal_capture_durable_driver",1),("::optional_module_restart",1),
          ("::terminal_cell_owner",1))},"ignored suites")
    need((CRATES[-1]+"::b04_ordinary",BASELINE)in ignored,"controlled selector remained ignored")
    need(not any(n=="ordinary_turn_reopens_completed_checkpoint_after_dispatch_hold"for b,n in plain|ignored),
         "future selector not yet present")
    return {"available":True,"type":"later nextest list, not a second test run",
            "command":cmd,"started":started,"finished":finished,"outer_rc":0,"list_rc":0,
            "original_deps_observation":lines[0],"list_json_reported_bytes":int(raw_size),
            "list_json_reported_sha256":raw_sha,"stored_projection_sha256":sha(blob),
            "original_test_binary_identity_proved":False,"scope_matches":True,
            "binaries":len(found),"empty_suites":sum(not t for t in found.values()),
            "ignored_only_suites":sum(bool(t)and all(c["ignored"]for c in t.values())for t in found.values()),
            "nonignored_matches":571,"ignored":37,"listed_per_package":dict(package),
            "ignored_per_package":{k:missing[k]for k in CRATES},
            "ignored_names_in_later_list":[list(x)for x in sorted(ignored)],"per_binary":bins}


if __name__=="__main__":
    main()
