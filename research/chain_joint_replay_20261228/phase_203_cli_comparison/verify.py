"""Offline receipt reconciliation, using only local files and the Python standard library."""
from pathlib import Path
import argparse
import ast
import base64
from collections import Counter
import datetime as dt
import json
import re
import sys
import zlib

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from project import gather,need,sha,SCRIPTS,FIRST

PINS={"inputs":"d0b808a3920ea1296a69763fba03a0d8dacdff16010326f933125e4f134563a0",
      "first196":"7a541d377094feb70324bc488ba1872dc486ed3ee51065152380aa35d4b696a9",
      "cross203":"eb67e0d3788c3ea8af77b8ff070a06c5751654fe27f107d52b9b75e7f45843b7"}
RAW=["8d30bef28e9ea42b9940abd863e9c160b390b48c1772bfbe426316c8ac9b0a5a",
     "5b501bf5bf629164573918fcb892d2a0de312d752c62df7d6f4c2f6d90eb088c"]
TREE="c4f720be7cbc23de6bd12b678e5031e045597cc2"
COMMIT="5e401b0dd3417c2e7327b1ddb0ee524d76de1b24"
PROVIDER="025d702440db4b11d6a1b482bd50a43a8bc4cf018fc907b9d149f3aa64a2e58a"
PROG="fdab6e1cba12b328b0c6b23c1052047a191c1fbaa6ec96c3083ad2053dec1ccb"
CLI="baf2b27966e724f1cdf45cb92913a30c384a2969115fa0faf54d04af54e8a68b"
LAYOUT=["ABBA","BAAB","ABBA","BAAB","ABBA"]
MOUNT={"A":["ext4","8:2"],"B":["tmpfs","0:24"]}
TREE_LINE=f"tree {TREE} 5694 36222"
RELEASE="provider OpenSSL 3.5.9 29 Sep 2026 (Library: OpenSSL 3.5.9 29 Sep 2026)"
FAILED=[[23,24,25,26,27],[0,3,8,11,13,14,16,19]]
PATTERN=r"test result: (ok|FAILED)\. ([01]) passed; ([01]) failed; 0 ignored; 0 measured; (\d+) filtered out; finished in ([0-9]+\.[0-9]+)s"
SOURCE={
    "pq_parent_cli/support.rs":"c1c2ad3e5264a5d15ac51aecd39000f98c1de817dda073e77c5e72e833bcee32",
    "pq_parent_cli.rs":"75d666267a6eedd197fe26f2e59d2b7404bfbca6f3b70410242f8d154ffce9d0",
    "pq_parent_npq6_cli.rs":"f5ca50f60d1d6a5706a58479a9b590f883e862f3fb001a878ece503c500b465a",
    "pq_tls_cli.rs":"392d23322002d3b65b2c95520ff581805189a9b5f1d3b331d3c6c0f071bc8a8c"}


def load(key):
    blob=(HERE/(key+".zb64")).read_bytes()
    need(sha(blob)==PINS[key],"packed bytes "+key)
    return json.loads(zlib.decompress(base64.b64decode(blob,validate=True)))


def runner(v):
    jobs=v["jobs"]
    need(set(jobs)==set(SCRIPTS)and len({r["job_digest"]for r in jobs.values()})==7,"seven distinct jobs")
    need(sha(v["prior_checksums"])=="8a24f7655ea545a63665455d3629326a6a63f3f08662c8ee0dc5ddd639a0f7c4",
         "original 196 checksums")
    f=v["files"]
    for line in v["prior_checksums"].splitlines():
        h,key=line.split()
        need(v["inputs"][FIRST+key][1]==h,"prior seal "+key)
        if key in f:
            need(sha(f[key])==h,"previous raw material "+key)
    for label,j in jobs.items():
        expected=("failed",1) if label=="s196native" else ("succeeded",0)
        need((j["state"],j["exit"])==expected and type(j["exit"])is int,"controller exit "+label)
        need(sha(j["body"])==j["body_sha256"],"runner hash "+label)
        if SCRIPTS[label]:
            need(j["body_sha256"]==v["inputs"][SCRIPTS[label]][1],"runner identity")
    fail=jobs["s196native"]["output"]
    need("FileExistsError: [Errno 17]"in fail and "begin "not in fail and "status "not in fail,
         "unexecuted first attempt")
    inv=json.loads(f["verified.json"])
    need(sha(f["verified.json"])==PROG and inv["tree"]==TREE and inv["commit"]==COMMIT and
         inv["provider"]==PROVIDER and inv["elf_count"]==len(inv["harness"])==389 and
         inv["production_activation"]is False and inv["cli"]["sha256"]==CLI,"frozen program set")
    cases=json.loads(f["cases.json"])
    need(sha(f["cases.json"])=="7766eb86f3842df3019f8644f69f8467f3fe89590501bf6ea676306451702431"
         and len(cases)==len({(k,t)for k,t,ig in cases})==28 and
         [i for i,(k,t,ig)in enumerate(cases)if ig]==[20],"prior exact cases")
    roster=json.loads(f["roster.json"])
    listing=jobs["s196list"]["output"].splitlines()
    need(len(roster)==26 and "complete 15773 "+sha(f["roster.json"])+" 26"in listing and
         len([k for k in listing if k.startswith("roster ")])==52,"listed suite counts")
    for n,item in roster.items():
        desc=inv["harness"][item["exe"]]
        need(desc["target"]==[item["crate"],"test",n] and desc["sha256"]==item["sha256"],
             "test executable binding "+n)
        for kind in ("all","ignored"):
            content=item[kind]
            need(f"roster {n} {kind} {len(content.splitlines())} {sha(content)}"in listing,"roster "+kind)
        need(set(item["ignored"].splitlines())<=set(item["all"].splitlines()),"ignored set")
    need([sum(len(item[k].splitlines())for item in roster.values())for k in ("all","ignored")]==[130,2],
         "roster totals")
    launch=[]
    for name in ("s196resume","s203cross"):
        body=jobs[name]["body"]
        lines=body.splitlines()
        selected=[s for s in lines if s.startswith("selections=")]
        need(len(selected)==1 and ast.literal_eval(selected[0].partition("=")[2])==cases,"producer cases")
        for word in (COMMIT,TREE,PROVIDER,PROG,"(5694,36222)","86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e",
                     "args=['--exact',case,'--test-threads=1','--nocapture']","'TMPDIR':t,'TMP':t,'TEMP':t",
                     "timeout=740","if ignored else []"):
            need(word in body,"launch constraints")
        need(body.count("exact(path,desc);exact(cli,inv['cli'])")==2 and
             body.count("assert check()==candidate")==2,"before and after identity checks")
        launch.append([l.strip() for l in lines if "q=subprocess.run("in l or l.startswith(" args=")])
    need(launch[0]==launch[1]and len(launch[0])==2,"unmodified test invocation")
    cross=jobs["s203cross"]["body"]
    need(RAW[0]in cross and "patterns="+str(LAYOUT).replace(" ","") in cross and
         all(x in cross for x in ("k=23+i//4","cond=patterns[k-23][i%4]","fp=tmp if cond=='A'else Path('/dev/shm')",
          "with tempfile.TemporaryDirectory(dir=fp)as t:","assert not ignored","for i in range(20):")),
         "fixed source order / arms")
    need("with tempfile.TemporaryDirectory(dir=tmp)as t:"in jobs["s196resume"]["body"],"old default directory")
    return cases,roster,inv


def source_receipt(jobs):
    text=jobs["s203paths"]["output"]
    need(re.findall(r"^mount (\w+) (\w+)[ \t]+([0-9:]+)[ \t]*\n\s*(\d+)$",text,re.M)==[
         ("tmp","ext4","8:2","62975602688"),("shm","tmpfs","0:24","1962221568")],"mount observations")
    seen={}
    paths={}
    for line in text.splitlines()[4:]:
        if line.startswith("file "):
            _,path,h=line.split()
            need(path not in seen,"unique file")
            seen[path]=h
            paths[path]={}
        elif line:
            i,code=line.split(" ",1)
            paths[path][int(i)]=code.strip()
    need(seen==SOURCE,"source snapshot")
    support=paths["pq_parent_cli/support.rs"]
    need([support[i] for i in range(148,153)]==[
         "let output = process.output().unwrap();","assert!(","output.status.success(),",'"\u007b\u007d",',
         "String::from_utf8_lossy(&output.stderr)"],"status guard and stderr")
    need("Duration::from_millis(2000)"in support[24],"local policy excerpt")
    temp={}
    for path,i in (("pq_parent_cli.rs",87),("pq_parent_npq6_cli.rs",237),("pq_tls_cli.rs",175)):
        need("Duration::from_secs(5)"in paths[path][i],"recorded send timeout")
        temp[path]=[k for k,t in paths[path].items()if "tempfile::tempdir()" in t]
        need(temp[path],"temporary root use")
    return dict(file_sha256=seen,tempfile_lines=temp,source_excerpts_only=True,full_sources_rehashed_here=False,
                process_timeout_s=740,observed_local_policy_ms=2000,three_visible_send_timeouts_s=5)

def typed_log(raw,case,n_tests,passed):
    need(raw.count("running 1 test\n")==1 and raw.count("test "+case+" ... ")==1 and
         raw.count("test result: ")==1,"single native case")
    result=re.findall("^"+PATTERN+"$",raw,re.M)
    need(len(result)==1,"native summary")
    label,ok,bad,other,seconds=result[0]
    need((label,int(ok),int(bad),int(other))==
         (("ok",1,0,n_tests-1)if passed else ("FAILED",0,1,n_tests-1)),"exit vs test result")
    panics=re.findall(r"panicked at crates/trnm-pon-node/tests/([^ \n]+?\.rs:\d+:\d+):",raw)
    if passed:
        need("panicked at"not in raw and "ok\n"in raw,"success")
    else:
        need(len(panics)==1 and f"thread '{case}'"in raw and "\n    "+case+"\n" in raw,"test failure")
    detail={}
    if panics:
        detail["failure_site"]=panics[0]
        if panics[0].startswith("pq_parent_cli/support.rs:149:5"):
            need(panics[0]+":\n\nnote:"in raw,"empty stderr at success assertion")
            detail["caller"]="child_status_not_success_no_message"
        else:
            signs=[k for k in ("WouldBlock","ConnectionReset","UnexpectedEof")if k in raw]
            need(len(signs)==1,"distinct caller observation")
            detail["caller"]=signs[0]
    mark="TRNM_PQ_TLS_CONNECTION_REFUSAL "
    if mark in raw:
        need(raw.count(mark)==1,"refusal count")
        part=raw.partition(mark)[2].splitlines()[0]
        try:
            e=json.loads(part)
        except json.JSONDecodeError:
            # The older witness message is physically interrupted by the harness output.
            # Do not join, repair or assert that this is a complete structured record.
            need('"error_code":"PQ_WITNESS_DEADLINE"'in part and
                 '"stage":"ingress_admission"'in raw and
                 '"ingress_charge_calls":0' in part and not part.endswith("}")and
                 detail.get("caller")=="ConnectionReset","observed interleaving")
            detail["interleaved_visible_tokens"]=["PQ_WITNESS_DEADLINE","ingress_admission"]
        else:
            need(e["schema"]=="pq-tls-connection-refusal-v1" and
                 e["stage"] in ("request_read","request_dispatch","ingress_admission","tls_handshake"),
                 "test process diagnostic")
            detail["diagnostic"]={k:e[k]for k in ("stage","error_code","bio_error_code","elapsed_us",
                    "stage_elapsed_us","deadline_elapsed","ingress_charge_calls","ingress_charge_us")}
    return seconds,detail


def attempt(v,edition,cases,roster):
    d=load("cross203"if edition else "first196")
    return evidence(v,edition,cases,roster,d)


def evidence(v,edition,cases,roster,d):
    logs=d["logs"]
    raw=d["records"]
    jobs=v["jobs"]
    n=(28,20)[edition]
    tag=("s196resume","s203cross")[edition]
    rec=("s196cap","s203capture")[edition]
    lines=jobs[tag]["output"].strip().splitlines()
    need(len(lines)==6+n*(2+edition)and lines[:2]==[RELEASE,""]and lines[3]==lines[-2]==TREE_LINE,
         "tree and bounds")
    need(lines[2].split()[0]=="space"and int(lines[2].split()[1])>22*2**30,"disk precondition")
    expected=23 if not edition else 12
    need(lines[-1]==f"terminal {len(raw.encode())} {sha(raw)} {expected} {n}"and
         sha(raw)==RAW[edition],"prior JSONL and native terminal")
    entries=[json.loads(x)for x in raw.splitlines()]
    need(len(entries)==n and set(logs)=={str(i)for i in range(n)}and
         raw=="".join(json.dumps(x,sort_keys=True)+"\n" for x in entries),"exact original rows")
    pos=4
    expected_capture=""
    rows=[]
    stamps=[lines[2].split()[-1]]
    for i,r in enumerate(entries):
        k=23+i//4 if edition else i
        key,case,ignored=cases[k]
        line=logs[str(i)]
        item=roster[key]
        need(r["index"]==i and (r["name"],r["case"],r["ignored"])==(key,case,ignored),"indexed selector")
        need(case+": test"in item["all"].splitlines() and
             (case+": test"in item["ignored"].splitlines())==bool(ignored),"test roster linkage")
        need(r["exe_hash"]==item["sha256"] and sha(line)==r["sha256"] and len(line.encode())==r["bytes"],
             "actual program and stdout")
        need(type(r["code"])is int and r["code"] in (0,101)and r["passed"]is (r["code"]==0)and
             type(r["elapsed_ns"])is int and r["elapsed_ns"]>0,"native outcome and time")
        seq=[]
        if edition:
            condition=LAYOUT[k-23][i%4]
            need(ignored==0 and r["source"]==k and r["condition"]==condition and
                 r["mount"]==MOUNT[condition],"source, position, filesystem")
            seq.append(f"condition {i} {k} {condition} {MOUNT[condition]}")
        seq.extend([f"begin {i} {key}",f"status {i} {r['code']} {r['passed']} {r['bytes']} {r['sha256']}"])
        for expected_line in seq:
            value,stamp=lines[pos].rsplit(" ",1)
            need(value==expected_line,"ordered trace "+tag+" at "+str(i))
            need(re.fullmatch("2026-12-29T[0-9:]{8}Z",stamp),"outer timestamp")
            stamps.append(stamp)
            pos+=1
        # The two clocks have different resolution. Require consistency to a whole second.
        wall=(dt.datetime.fromisoformat(stamps[-1][:-1])-dt.datetime.fromisoformat(stamps[-2][:-1])).seconds
        need(abs(wall*10**9-r["elapsed_ns"])<=10**9,"whole-second trace agrees with monotonic interval")
        printed,detail=typed_log(line,case,len(item["all"].splitlines()),r["passed"])
        if not r["passed"]:
            expected_capture+=f"failure {i} 101 "+line[:(105 if edition else 780)]+"\n"
        rows.append(dict(index=i,source=k,condition=r.get("condition"),native_code=r["code"],
            binary_target=key,ignored_override=bool(ignored),rust_seconds=printed,elapsed_ns=r["elapsed_ns"],
            begin=stamps[-2],end=stamps[-1],log_sha256=r["sha256"],log_bytes=r["bytes"],**detail))
    need(pos==len(lines)-2 and stamps==sorted(stamps),"chronological status")
    need([x["index"]for x in rows if x["native_code"]]==FAILED[edition],"original failures")
    packet=("first196","cross203")[edition]
    expected_capture+=f"rows {n} {sha(raw)}\nselected {(7152,3944)[edition]} {PINS[packet]}\n"
    need(jobs[rec]["output"].rstrip("\n")==expected_capture.rstrip("\n"),"capture including actual failure excerpts")
    return rows


def observation(rows,cross):
    facts={}
    for index,m in enumerate(rows):
        if "failure_site"in m:
            facts[index]=m["failure_site"]
    if cross:
        expect={0:0,3:0,8:0,11:0,13:2,14:2,16:3,19:3}
        clients={13:"ConnectionReset",14:"ConnectionReset",16:"ConnectionReset",19:"ConnectionReset"}
        diag={4:("tls_handshake",970),5:("tls_handshake",321943),6:("tls_handshake",457231),
              7:("tls_handshake",1428),13:("ingress_admission",267518),14:("ingress_admission",277960),
              16:("request_read",3037629),19:("request_read",2350091)}
    else:
        expect={23:0,24:1,25:0,26:2,27:3}
        clients={24:"WouldBlock",26:"ConnectionReset",27:"UnexpectedEof"}
        diag={23:("request_read",2343016),27:("request_dispatch",3169763)}
    sites=("pq_parent_cli/support.rs:149:5","pq_parent_cli.rs:88:10","pq_parent_npq6_cli.rs:238:10",
           "pq_tls_cli.rs:176:10")
    need(facts=={n:sites[k]for n,k in expect.items()},"failure locations")
    for i in expect:
        need(rows[i].get("caller")==clients.get(i,"child_status_not_success_no_message"),
             "observable caller result")
    need([x["index"]for x in rows if "interleaved_visible_tokens"in x]==([]if cross else[26]),
         "separate non-JSON observation")
    need([x["index"]for x in rows if "diagnostic"in x]==list(diag),"diagnostic position")
    for i,(stage,elapsed)in diag.items():
        d=rows[i]["diagnostic"]
        need((d["stage"],d["elapsed_us"])==(stage,elapsed),"elapsed diagnostic fields")
        code,bio=d["error_code"],d["bio_error_code"]
        if stage=="tls_handshake":
            need(code is None and bio is None and d["deadline_elapsed"]is False and
                 rows[i]["native_code"]==0,"non-failing diagnostic")
        elif stage=="ingress_admission":
            need(code=="PQ_WITNESS_DEADLINE"and bio is None and d["deadline_elapsed"]is False and
                 d["ingress_charge_calls"]==d["ingress_charge_us"]==0,"witness deadline only")
        else:
            through_bio=(i==19 if cross else i==23)
            wanted=("PQ_NETWORK_DEADLINE",None)
            need((code,bio)==(wanted[::-1]if through_bio else wanted)and d["deadline_elapsed"]is True,
                 "network deadline field")

def pairs(rows,cases):
    need(len(rows)==20,"5 x 4")
    by_case=[]
    counts=Counter()
    orders=Counter()
    totals=Counter()
    by_position=[Counter() for _ in range(4)]
    for idx,layout in enumerate(LAYOUT):
        k=23+idx
        cells=rows[4*idx:4*idx+4]
        need(all(r["source"]==k and r["index"]==idx*4+i for i,r in enumerate(cells))and
             "".join(r["condition"]for r in cells)==layout,"unaltered block order")
        within=Counter()
        for slot,r in enumerate(cells):
            arm=r["condition"]
            within[arm]+=int(r["native_code"]==0)
            by_position[slot][arm+"_attempts"]+=1
            by_position[slot][arm+"_passes"]+=int(r["native_code"]==0)
        totals.update(within)
        sequence=[]
        for a,b in (cells[:2],cells[2:]):
            winner="".join(sorted(r["condition"]for r in (a,b)if r["native_code"]==0))
            order=a["condition"]+b["condition"]
            need(order in ("AB","BA"),"one arm each")
            result={"":"neither","A":"only_A","B":"only_B","AB":"both"}[winner]
            orders[order]+=1
            counts[result]+=1
            sequence.append(dict(indices=[a["index"],b["index"]],order=order,observed=result))
        by_case.append(dict(source=k,test_target=cases[k][0],test_name=cases[k][1],sequence=layout,
                passes_A=within["A"],passes_B=within["B"],pairs=sequence))
    need(orders=={"AB":5,"BA":5}and counts=={"only_B":8,"both":2}and totals=={"A":2,"B":10}
         and [g["passes_A"]for g in by_case]==[0,2,0,0,0]and all(g["passes_B"]==2 for g in by_case),
         "actual order and paired totals")
    return dict(first_by_position=[dict(x)for x in by_position],sequence=LAYOUT,order_counts=dict(orders),
                adjacent_pairs={k:counts[k]for k in ("neither","only_A","only_B","both")},
                distinct_selectors=5,descriptive_pairs=10,independent_trials_assumed=False,
                randomized=False,counterfactual_cause_identified=False,by_source=by_case,
                passes_A=totals["A"],passes_B=totals["B"],attempts_per_arm=10,failures_by_arm={"A":8,"B":0},
                four_of_five_selectors_higher_B=True,descriptive_difference_percentage_points=80)


def check(source=None):
    v=load("inputs")
    if source:
        need(gather(source)==v,"original workspace material")
    cases,roster,inv=runner(v)
    path=source_receipt(v["jobs"])
    old=attempt(v,0,cases,roster)
    current=attempt(v,1,cases,roster)
    observation(old,0)
    observation(current,1)
    need(old[-1]["end"]<current[0]["begin"],"first vs subsequent timing")
    groups=sorted({t[0] for t in cases[-5:]})
    need(groups==["pq_parent_cli","pq_parent_npq6_cli","pq_tls_cli"],"three relevant executables")
    affected={k:inv["harness"][roster[k]["exe"]] for k in groups}
    return dict(scope={"commit":COMMIT,"tree":TREE,"tracked_present":5694,"evidence_only_missing":36222,
                   "tree_checked_on_host":True,"binary_bytes_locally_available":False,
                   "provider_sha256":PROVIDER,"provider_report":RELEASE,"cli":inv["cli"],
                   "harness":affected,"ledger_sha256":inv["ledger"],"source_observations":path},
            controllers={k:{"exit":j["exit"],"state":j["state"],"script_sha256":j["body_sha256"]}
                         for k,j in v["jobs"].items()},
            setup={"first_controller_exit":1,"reason":"FileExistsError","tests_launched":0},
            initial={"passed":23,"attempted":28,"failures":FAILED[0],"jsonl_sha256":RAW[0],
                     "old_five":old[-5:],"separate_mount_observation_for_old_run":False},
            cross={"passed":12,"attempted":20,"failed_attempts":FAILED[1],"jsonl_sha256":RAW[1],
                   "temporary_directory_conditions":MOUNT,"records":current},
            comparison=pairs(current,cases),proof_of_transport_stability=False,production_activation=False,
            inference_about_cryptographic_security=False)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check",action="store_true")
    ap.add_argument("--source",type=Path,help="also compare original project files")
    opts=ap.parse_args()
    report=check(opts.source)
    raw=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
    if opts.check:
        need(raw==(HERE/"verified.json").read_bytes(),"sealed replay")
        print("196: 23/28; 203: A 2/10, B 10/10; 5 fixed selectors, 10 ordered pairs")
    else:
        sys.stdout.buffer.write(raw)


if __name__=="__main__":
    main()
