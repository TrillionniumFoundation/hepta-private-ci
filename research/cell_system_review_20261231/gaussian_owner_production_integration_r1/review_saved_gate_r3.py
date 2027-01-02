#!/usr/bin/env python3
"""Read original completed Gaussian CI bytes; never run a candidate or subprocess."""
import argparse, collections, difflib, hashlib, json, os, pathlib, resource, sys, time, traceback, zipfile
import xml.etree.ElementTree as ET
P=""
A_SHA="a1fda3aa47ba05e31116a1c157bca2f50580185856038601bd51632b94e1b2d5"
F_SHA="4252dee4d59fc1e5060bc380e5d7f6f6f8e7fba2303638d1dbd11ad0d5b9e5b4"
B3="515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a"
N=0
def need(ok, why):
    global N
    N+=1
    if not ok: raise ValueError(why)
def sha(b): return hashlib.sha256(b).hexdigest()
def identity(p):
    h=hashlib.sha256(); n=0
    with open(p,"rb") as f:
        for b in iter(lambda:f.read(1048576),b""):h.update(b);n+=len(b)
    return {"bytes":n,"sha256":h.hexdigest()}
def j(z,n):return json.loads(z.read(P+n))
def sid(p,t,mode="100644"):
    b=t.encode("utf-8")
    return dict(path=p,bytes=len(b),sha256=sha(b),git_blob=hashlib.sha1(b"blob "+str(len(b)).encode()+bytes([0])+b).hexdigest(),mode=mode)
def digest(rows):return sha(json.dumps(rows,sort_keys=True).encode())
def rows_map(rows):
    paths=[r["path"] for r in rows]
    need(paths==sorted(set(paths)),"row path order/unique")
    return {r["path"]:dict(r) for r in rows}
def sources(z,r,plan):
    cap=j(z,"INPUT_SOURCE_CAPSULE.json")
    need(len(cap["files"])==43 and len(cap["before_files"])==26,"initial43/26")
    need(sha(z.read(P+"INPUT_SOURCE_CAPSULE.json"))==plan["source_capsule_sha256"],"input capsule pin")
    base=rows_map(j(z,"SOURCE_BASELINE.json")); current={k:dict(v) for k,v in base.items()}
    text={}; initial_paths=set()
    parents={x["path"]:x for x in cap["before_files"]}
    for x in cap["files"]:
        p=x["path"];initial_paths.add(p); b=x["before"];v=sid(p,x["content"])
        need(all(v[k]==val for k,val in x["candidate"].items()),"candidate "+p)
        if b is None:need(p not in base,"new path existed "+p)
        else:
            need(p in base and all(base[p][k]==val for k,val in b.items()),"base "+p)
            old=parents[p];need(all(sid(p,old["content"])[k]==old[k] for k in ("bytes","sha256","git_blob")),"parent text "+p)
        current[p]=v;text[p]=x["content"]
    need(len(current)==56493 and len(initial_paths)==43,"initial inventory")
    states={"PRE":[current[k] for k in sorted(current)]}; summaries=[]
    original_lock=None
    for phase in ("fmt_initial","bazel_lock_update","scoped_fix","fmt_final"):
        raw=z.read(P+"gate/"+phase+".source-capsule.json");q=json.loads(raw)
        need(q["original_26_before_files"]==cap["before_files"],"parents immutable "+phase)
        if original_lock is None:original_lock=q["module_lock_original"]
        need(q["module_lock_original"]==original_lock,"original lock immutable")
        lock=sid("MODULE.bazel.lock",original_lock)
        need(all(base[lock["path"]][k]==lock[k] for k in lock),"original MODULE lock")
        need(q["fixed_source_commit"]==plan["fixed_source_commit"],"phase base")
        need(q["input_capsule_sha256"]==plan["source_capsule_sha256"],"phase input")
        filemap=rows_map(q["files"]);need(set(filemap)==initial_paths,"43 phase set")
        changed=[];patch=[]
        for p in sorted(filemap):
            x=filemap[p]; v=sid(p,x["content"],x["mode"])
            need(all(v[k]==x[k] for k in v),"phase complete source "+p)
            if current[p]!=v:
                changed.append(p)
                patch.extend(difflib.unified_diff(text[p].splitlines(True),x["content"].splitlines(True),fromfile="a/"+p,tofile="b/"+p))
            current[p]=v;text[p]=x["content"]
        patch="".join(patch).encode()
        need(patch==z.read(P+"gate/"+phase+".source.patch"),"exact patch "+phase)
        need(changed==[x["path"] for x in q["changed_paths_this_phase"]],"changed paths "+phase)
        need(all(p.startswith(("codex-rs/hepta-neuron/src/","codex-rs/hepta-infer-worker-host/src/")) for p in changed),"formal input unchanged")
        rows=[current[k] for k in sorted(current)]
        need(rows==j(z,"gate/"+phase+".complete-source.json"),"all metadata "+phase)
        state=next(x for x in r["formatted_states"] if x["label"]==phase)
        need(state["capsule_bytes"]==len(raw) and state["capsule_sha256"]==sha(raw),"result capsule "+phase)
        need(state["patch_bytes"]==len(patch) and state["patch_sha256"]==sha(patch),"result patch "+phase)
        need([x["path"] for x in state["changed_paths"]]==changed,"result changed "+phase)
        states[phase]=rows
        summaries.append(dict(phase=phase,changed_paths=changed,patch_bytes=len(patch),patch_sha256=sha(patch),source_digest=digest(rows),capsule_sha256=sha(raw)))
    need([len(x["changed_paths"]) for x in summaries]==[18,0,1,1],"mutation count")
    need(sha(z.read(P+"gate/fmt_final.source-capsule.json"))==F_SHA,"final source pin")
    need(states["PRE"]==j(z,"SOURCE_EXPECTED.json"),"initial expected source")
    records=[]
    for n in sorted(z.namelist()):
        if n.startswith(P+"gate/") and n.endswith(".source.json"):
            label=pathlib.PurePosixPath(n).name[:-12]
            expected=states["PRE"] if label=="PRE" else states["fmt_initial"] if label in ("LOCK_CHECKED","METADATA","build_hia_initial") else states["fmt_final"]
            q=json.loads(z.read(n))
            need(q==dict(all_source_bytes_checked=True,files=len(expected),sha256=digest(expected)),"source guard "+label)
            records.append(dict(label=label,files=q["files"],sha256=q["sha256"]))
    need(len(records)==12,"12 actual source guards")
    compiler=j(z,"COMPILER_SOURCE_BASELINE.json");rows_map(compiler)
    cs=[]
    for n in sorted(z.namelist()):
        if n.startswith(P+"gate/") and n.endswith(".compiler.json"):
            q=json.loads(z.read(n))
            need(q==dict(complete_bytes_checked=True,files=len(compiler),sha256=digest(compiler)),"compiler guard")
            cs.append(pathlib.PurePosixPath(n).name)
    need(len(compiler)==3546 and len(cs)==5,"compiler coverage")
    return dict(baseline_files=len(base),final_files=len(current),final_overlay=43,parents=26,added=17,phases=summaries,source_records=records,compiler_records=cs,compiler_files=len(compiler),compiler_digest=digest(compiler)),current


def commands(z,plan):
    calls=j(z,"gate/CALLS.json");need(len(calls)==19,"19 commands")
    binding=j(z,"gate/build_hia_initial.formal-binding.json")
    by={x["label"]:x for x in calls};need(len(by)==19 and set(by)==set(plan["commands"])-{"build_hia_final"},"command set")
    build=by["build_hia_initial"]["argv"]
    substitutions={"@SOURCE@":str(pathlib.PurePosixPath(by["fmt_initial"]["cwd"]).parent),"@COMPILER@":build[build.index("--hepta-root")+1],"@NATIVE@":binding["native_directory"],"@EVIDENCE@":str(pathlib.PurePosixPath(j(z,"gate/CLOSED_PRODUCTS.json")["archive"]["path"]).parent)}
    summary=[]
    for c in calls:
        label=c["label"];expected=plan["commands"][label];argv=expected["argv"]
        for a,b in substitutions.items():argv=[s.replace(a,b) for s in argv]
        need(c["argv"]==argv and c["timeout_seconds"]==expected["timeout_seconds"],"planned argv "+label)
        need(c["returncode"]==0 and c["failure"] is None and c["automatic_retries"]==0,"command success "+label)
        need(c["reaped"] and c["held_original_leader"] and c["complete_original_group_closed"],"lifecycle "+label)
        need(c["descendant_escape_isolation_qualified"] is False,"group scope "+label)
        need(j(z,"gate/"+label+".receipt.private.json")==c,"receipt "+label)
        intent=j(z,"gate/"+label+".intent.private.json")
        need(all(intent[k]==c[k] for k in intent),"intent binding "+label)
        observations=c["group_observations"];leader=c["child"]
        need(len(observations)>=2,"observations "+label)
        for ob in observations[-2:]:
            m=ob["members"]
            need(len(m)==1 and all(m[0][k]==leader[k] for k in ("pid","pgid","start_ticks")) and m[0]["state"]=="Z","held terminal leader "+label)
        for kind in ("stdout","stderr"):
            b=z.read(P+"gate/"+label+"."+kind)
            need(c[kind]==dict(bytes=len(b),sha256=sha(b)),"complete log "+label+kind)
        summary.append(dict(label=label,returncode=0,elapsed_seconds=c["elapsed_seconds"],held_leader=True,reaped=True,original_group_closed=True))
    return summary

def tests(z,r,plan):
    raw=z.read(P+"gate/list_selected.stdout");listing=json.loads(raw)
    selected=[];ignored=[];excluded=[];total=0
    for bid,suite in listing["rust-suites"].items():
        need(bid==suite["binary-id"],"suite id")
        for name,t in suite["testcases"].items():
            total+=1;row=dict(binary_id=bid,name=name)
            if t["ignored"]:ignored.append(row)
            elif t["filter-match"]["status"]=="matches":selected.append(row)
            else:need(t["filter-match"]["status"]=="mismatch","filter status");excluded.append(row)
    required=sorted((x["binary_id"],x["name"]) for x in plan["required_tests"])
    need(sorted((x["binary_id"],x["name"]) for x in selected)==required and len(required)==28,"selected listing")
    inv=j(z,"gate/list_selected.inventory.private.json")
    need(total==listing["test-count"]==inv["complete_inventory_count"]==r["actual_complete_library_inventory"]==792,"full inventory")
    need(len(ignored)==2 and len(excluded)==762,"ignored and filtered")
    need(inv["listing_bytes"]==len(raw) and inv["listing_sha256"]==sha(raw),"listing hash")
    need(sorted(inv["cases"],key=lambda x:(x["binary_id"],x["name"]))==sorted(selected,key=lambda x:(x["binary_id"],x["name"])),"saved selected")
    xml=ET.fromstring(z.read(P+"gate/selected_tests.junit.xml"));cases=list(xml.iter("testcase"))
    need(len(cases)==28 and sorted((x.attrib["classname"],x.attrib["name"]) for x in cases)==required,"28 exact JUnit")
    need(all(not any(t.tag in ("failure","error","skipped") for t in c) for c in cases),"all28 passed")
    need(collections.Counter(x.attrib["classname"] for x in cases)=={"codex-hepta-infer-worker-host":9,"codex-hepta-neuron":19},"9+19 split")
    v=j(z,"gate/selected_tests.verification.private.json")
    need(v["accepted"] and v["command_exit"]==0 and v["passed_case_count"]==28 and v["retry_option"]==0,"original test verification")
    need(r["actual_selected_passes"]==28 and r["required_selected_tests"]==28,"result28")
    b=z.read(P+"gate/registration_tests.stderr")
    need(b"Ran 4 tests" in b and b"\nOK\n" in b,"four registration tests")
    return dict(required=[dict(binary_id=b,name=n) for b,n in required],complete_inventory=total,selected_pass=28,ignored=ignored,filtered=len(excluded),registration_tests=4)

def formal(z,current):
    raw=z.read(P+"gate/build_hia_initial.produced-build-report.original.json")
    need(raw==z.read(P+"gate/build_hia_initial.build.json"),"complete report equality")
    r=json.loads(raw);b=j(z,"gate/build_hia_initial.formal-binding.json")
    need(sha(raw)==b["report_sha256"],"formal report binding")
    need(len(r["modules"])==b["module_count"]==193 and len(r["platform_components"])==b["platform_count"]==2,"193+2")
    need(r["status"]=="built" and r["build_mode"]=="native-selfhost" and r["compiler_fixed_point"],"formal fixed point")
    need(r["whole_codex_rewritten"] is False and r["production_dispatch_migrated"] is False,"formal scope")
    gs=r["bootstrap_generations"];need([g["case"] for g in gs]==["B1","B2","B3"],"three generations")
    for g in gs:
        need(g["status"]=="returned" and g["abi_status"]==0 and g["result_u64"]==627843 and g["produced_bytes"]==627843 and g["produced_sha256"]==B3 and g["source_unchanged"] and not g["forbidden_compiler_modules_loaded"],"B return "+g["case"])
    for key,path in {"toolchain_lock_sha256":"hia/toolchain.json","build_driver_sha256":"hia/build.py","owned_build_helper_sha256":"hia/owned_allocator_backend.py","owned_cargo_helper_sha256":"hia/cargo_owned_build.rs","owned_object_helper_sha256":"hia/cargo_owned_object.rs"}.items():
        need(r[key]==current[path]["sha256"],"formal final source "+path)
    need(j(z,"gate/FINAL_FORMAL_REUSE.json")==dict(formal_report_sha256=sha(raw),not_prior_CI_or_remote_qualification=True,same_current_hia_bytes=True),"same-run reuse")
    return dict(report_sha256=sha(raw),module_count=193,platform_count=2,bootstrap_sha256=B3,bootstrap_bytes=627843,source_binding=b["source_binding"],archives={k:{f:v[f] for f in ("bytes","sha256")} for k,v in b["archives"].items()},formal_builds=1)
def products(z,path,formal_result):
    expected=j(z,"gate/CLOSED_PRODUCTS.json")
    need(identity(path)=={k:expected["archive"][k] for k in ("bytes","sha256")},"product archive identity")
    payload={}
    with zipfile.ZipFile(path) as a:
        names=a.namelist();need(len(names)==len(set(names))==2371,"product2371")
        m=json.loads(a.read("MANIFEST.json"))
        need(m["test_binary_full_bytes_included"] is False,"no full test ELFs claim")
        need(set(names)==set(m["members"])|{"MANIFEST.json"} and len(m["members"])==2370,"closed product namespace")
        for n,row in m["members"].items():
            need(not n.startswith("/") and ".." not in pathlib.PurePosixPath(n).parts and not n.endswith("/"),"safe member")
            h=hashlib.sha256();size=0
            with a.open(n) as f:
                for b in iter(lambda:f.read(1048576),b""):h.update(b);size+=len(b)
            info=dict(bytes=size,sha256=h.hexdigest());payload[n]=info
            need(info=={k:row[k] for k in info},"member complete hash/CRC "+n)
        worker=j(z,"gate/WORKER_PRODUCT.json")
        need(payload["worker/hepta-infer-worker"]=={k:worker[k] for k in ("bytes","sha256")} and worker["bytes"]<=536870912,"worker product cap")
        fault=z.read(P+"gate/gaussian_calloc_null.so")
        need(payload["fault/gaussian_calloc_null.so"]==dict(bytes=len(fault),sha256=sha(fault)),"F1 product bytes")
        for name,row in formal_result["archives"].items():need(payload["native/initial/libcodex_hia_"+name+".a"]==row,"formal archive "+name)
        for case in ("B1","B2","B3"):
            need(payload["native/initial/bootstrap/"+case+".image.bin"]==dict(bytes=627843,sha256=B3),"fixed point machine bytes "+case)
    return dict(archive={k:expected["archive"][k] for k in ("bytes","sha256")},members=2371,fully_hashed_payloads=2370,crc_complete=True,worker=payload["worker/hepta-infer-worker"],fault=payload["fault/gaussian_calloc_null.so"],test_ELFs_full_bytes_retained=False)

def save(directory,name,obj):
    raw=(json.dumps(obj,sort_keys=True,indent=2)+"\n").encode()
    with (directory/name).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
def main():
    global P
    ap=argparse.ArgumentParser();ap.add_argument("--archive",required=True);ap.add_argument("--products",required=True);ap.add_argument("--output",required=True);a=ap.parse_args()
    out=pathlib.Path(a.output);out.mkdir(mode=0o700,parents=False,exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU,(90,100));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
    import signal
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError("readonly 120 seconds")))
    signal.alarm(120)
    start=time.monotonic();source=identity(__file__);before=identity(a.archive);pbefore=identity(a.products)
    save(out,"INTENT.json",dict(reader=source,archive=before,products=pbefore,read_only=True,candidate_calls=0,limits=dict(cpu_soft=90,cpu_hard=100,address_bytes=536870912,wall_seconds=120)))
    try:
        need(before==dict(bytes=153653731,sha256=A_SHA),"original archive pin")
        with zipfile.ZipFile(a.archive) as z:
            names=z.namelist();need(len(names)==len(set(names))==176,"original176")
            prefix=[n[:-len("gate/RESULT.json")] for n in names if n.endswith("/evidence/gate/RESULT.json")]
            need(len(prefix)==1,"unique original namespace");P=prefix[0]
            need(not any(pathlib.PurePosixPath(n).name.startswith("FAILURE") for n in names),"no failure original")
            for n in names:
                with z.open(n) as f:
                    while f.read(1048576):pass
            r=j(z,"gate/RESULT.json");outer=j(z,"OUTER_RESULT.json");plan=j(z,"PROTOCOL.json")
            need(r["status"]=="passed" and r["main_modified"] is False and r["old_CI_or_remote_result_reused"] is False and r["final_source_and_products_unchanged"],"original result")
            need(outer["accepted"] and outer["returncode"]==0 and outer["failure"] is None and outer["cgroup_closed"] and outer["cgroup_observed_empty"],"original outer")
            need(outer["unit_properties"]["CPUUsageNSec"]=="[not set]" and outer["unit_properties"]["MemoryPeak"]=="[not set]","cost unknown")
            sr,current=sources(z,r,plan)
            cr=commands(z,plan);tr=tests(z,r,plan);fr=formal(z,current);pr=products(z,a.products,fr)
            answer=dict(schema="hepta.gaussian.owner43.independent-saved-review.r3",status="passed",source=sr,commands=cr,tests=tr,formal=fr,products=pr,original_archive=before,original_archive_members=176,original_outer_exit=0,original_cgroup_closed=True,original_cpu_usage_nsec=None,original_memory_peak_bytes=None,stat_bytes_are_not_rss=True,new_build_test_native_calls=0,baseline_rows_not_reacquired_checkout=True,reader_source=source)
        need(identity(a.archive)==before and identity(a.products)==pbefore and identity(__file__)==source,"read-only identities after")
        answer.update(checks=N,elapsed_seconds=time.monotonic()-start)
        need(answer["elapsed_seconds"]<120,"reader wall")
        save(out,"RESULT.json",answer)
        save(out,"OUTER.json",dict(returncode=0,elapsed_seconds=time.monotonic()-start,checks=N,source_unchanged=True,originals_unchanged=True,new_candidate_execution=0))
        signal.alarm(0);print(json.dumps(dict(status="passed",checks=N,elapsed_seconds=time.monotonic()-start),sort_keys=True))
        return 0
    except BaseException as e:
        save(out,"FAILURE.json",dict(type=type(e).__name__,message=str(e),traceback=traceback.format_exc(),checks=N,elapsed_seconds=time.monotonic()-start,new_candidate_execution=0))
        save(out,"OUTER.json",dict(returncode=1,checks=N,elapsed_seconds=time.monotonic()-start,new_candidate_execution=0))
        signal.alarm(0);raise
if __name__=="__main__":sys.exit(main())
