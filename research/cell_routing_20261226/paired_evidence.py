"""Read committed direct-pair evidence without running any archived command."""
from hashlib import sha256
from io import BytesIO
import gzip
import json
from pathlib import Path,PurePosixPath
import subprocess
import sys
import tarfile
from xml.etree import ElementTree as ET

BASE="37c0f226bf80182f47ebef9dff6f50e055f579da"
SNAPSHOT="cfa12c4a8306c89d495cf7c409370955cd3dc71e"
TREE="61ac277f9b9616b86fba5880fa114bd649483332"
PARTS="8c9d6a1dfee8212a629b8fadb33f374ca6e37dceb3e056f899947ac01d3f48d9"
INDEX="c9802f7b892435c2c80c19dbc0dfc3891aa5e2ddac23cc2f2562fe86a88c306a"
EVIDENCE="research/cell_federation/direct_pair_utility/evidence/20261228-v6/"
ROOT="direct-pair-evidence/"
D08="controls-v6/test_D08_missing_wait4_is_not_complete_cost/"
COUNTS=(3921,443,289,3995)


def need(ok,msg):
    if not ok:
        raise ValueError(msg)


def digest(b):
    return sha256(b).hexdigest()


def match(data,row):
    need(row["bytes"]==len(data) and row["sha256"]==digest(data),"member bytes")


def safe(name):
    p=PurePosixPath(name)
    need(not p.is_absolute() and ".." not in p.parts and name==str(p) and p.parts,"member")
    return name


def verify_archive(data,records,field,n,select):
    rows={safe(r[field]):r for r in records}
    need(len(rows)==len(records)==n,"index size")
    found={}
    size=0
    with tarfile.open(fileobj=BytesIO(data),mode="r:gz") as t:
        for member in t:
            name=member.name
            need(member.isfile() and name in rows and member.size==rows[name]["bytes"],"entry")
            size+=member.size
            need(size<300000000,"size")
            raw=t.extractfile(member).read()
            match(raw,rows.pop(name))
            if select(name):
                found[name]=raw
    need(not rows,"missing entries")
    return found,dict(archive=digest(data),stored=len(data),actual=size,members=n)


def jsonl(b):
    return [json.loads(s) for s in b.splitlines()]


def source(git,files,supplement):
    source_path=ROOT+"source-commits-v2/SOURCE_COMMITS.json"
    raw=supplement[source_path]
    need(digest(raw)=="a44d5bb5a452252bef6121355a6c52504ea26e015e8e933ca4787f99ee7f6f29","mapping")
    mapping=json.loads(raw)
    paths=jsonl(files["SOURCE_FILES.jsonl"])
    history=jsonl(files["SOURCE_COMMITS.jsonl"])
    need(len(history)==29 and len(paths)==39 and paths==mapping["final_source_files"],"phase")
    replay=git("rev-list","--reverse","--first-parent",BASE+".."+SNAPSHOT).decode().splitlines()
    need(len(replay)==58,"source and delivery history")
    old=mapping["initial_head"]
    parent=BASE
    prev=None
    same_id=0
    transitions=0
    originals=0
    for i,(r,item,commit) in enumerate(zip(history,mapping["commits"],replay[:29],strict=True),1):
        need(r["parent"]==old and r["ordinal"]==i and all(r[k]==item[k] for k in r),"phase order")
        need(prev is None or prev==r["before_tree"],"phase link")
        actual=git("show","-s","--format=%P%n%s",commit).decode().splitlines()
        need(actual[0]==parent and actual[1]==item["command"]["argv"][-1].splitlines()[0],
             "replay sequence")
        records={x["path"]:x for x in item["source_mapping"]}
        actual_names=git("diff","--no-renames","--name-only",parent,commit).decode().splitlines()
        need(len(records)==len(item["source_mapping"])==len(actual_names) and
             set(actual_names)==set(records),"replay file set")
        for name in actual_names:
            m=records[safe(name)]
            for ref,tag in ((parent,"before"),(commit,"after")):
                tree=git("ls-tree",ref,"--",name).decode().rstrip()
                expected=m[tag]
                if expected is None:
                    need(not tree,"file must be absent")
                else:
                    need(tree==expected["mode"]+" blob "+expected["git_blob"]+"\t"+name,"blob history")
            raw=git("show",commit+":"+name)
            match(raw,m["after"])
            archived=ROOT+m["retained_original"].split("/"+ROOT,1)[1]
            need(supplement[archived]==raw,"archived source")
            originals+=1
        transitions+=len(actual_names)
        same_id+=int(commit==r["commit"])
        old,prev,parent=r["commit"],r["after_tree"],commit
    need(old==mapping["final_head"] and mapping["original_bazel_exit_code"]==37,"phase result")
    need(mapping["tested_source_commit"] is None and not mapping["tests_reexecuted"],"original")
    changed=set(git("diff","--name-only",BASE,parent).decode().splitlines())
    need(changed=={x["path"] for x in paths},"source set")
    for r in paths:
        path=safe(r["path"])
        need(git("ls-tree",SNAPSHOT,"--",path).decode().rstrip()==
             r["mode"]+" blob "+r["git_blob"]+"\t"+path,"source blob")
        match(git("show",SNAPSHOT+":"+path),r)
    need(not git("diff","--name-only",parent,SNAPSHOT,"--",*sorted(changed)),"source moved")
    return dict(transitions=transitions,archived_sources=originals,documents=len(paths),phases=len(history),matching_commit_ids=same_id,
                phase_end=parent,archived_end=old,post_source=len(replay)-29,
                bazel_exit=37,original_tested_source_commit=None)


def records(t,version):
    ctl="controls-v"+str(version)+"/"
    run=json.loads(t[ctl+"RUN_RESULT.json"])
    need(run["tested_source_commit"] is None and run["production_reward_authorized"] is False and
         run["full_lifecycle_net_utility_established"] is False,"authority")
    marks=[len(run[x]) for x in ("errors","failures","skipped")]
    need(not marks[-1] and all("test_D08_" in v[0] for v in run["errors"]+run["failures"]),"errors")
    need([run["tests_run"],*marks,run["success"]]=={3:[16,1,0,0,False],5:[8,0,1,0,False],
         6:[1,0,0,0,True]}[version],"control history")
    counts=run["actual"]
    starts=counts["arm_starts"]
    need([starts["Parent"],starts["Candidate"],counts["observer_attempts"]]==
         ([25,23,23] if version==3 else [1,0,0]),"counts")
    result=dict(runs=run["tests_run"],errors=marks[0],failures=marks[1],
                parent=starts["Parent"],candidate=starts["Candidate"],attempts=counts["observer_attempts"])
    if version==3:
        tree=ET.fromstring(t["validation-v3/junit.actual.original.xml"])
        cases=list(tree.iter("testcase"))
        need(len(cases)==187 and all(not list(tree.iter(k)) for k in ("error","failure","skipped")),
             "junit")
        result["executed_in_junit"]=len(cases)
    return result


def recovery(v,supplement):
    def report(prefix):
        key,=[p for p in v if p.startswith(D08+prefix)]
        return json.loads(v[key])
    before=report("010-")
    newer=report("011-")
    after=report("012-")
    path=D08+"case/host-archive/"
    data={p[len(path):]:raw for p,raw in v.items() if p.startswith(path)}
    new="command-0006/"
    new_parts={p[len(new):] for p in data if p.startswith(new)}
    need(new_parts=={"completion.finish.json","completion.request.json","kind.txt"},"recovery scope")
    execution="execution-f53c9317fe872a9ac386b79ab6274e7db6277c7c612318051a0903f6a340ba9c/"
    extra={execution+p for p in ("claim.bin","original.json","registration.bin","request.bin")}
    need(set(data)==set(before["files"])|extra|{new+p for p in new_parts},"archive files")
    need(all(p.startswith("command-") for p in before["files"]) and
         len(before["files"])==62 and len(data)==69 and all(data[k] for k in extra),
         "old set")
    receipt=json.loads(data[execution+"original.json"])
    need(not any(receipt[k] for k in ("source_independence_established",
         "production_adoption_authorized","production_reward_authorized",
         "full_lifecycle_net_utility_established","end_to_end_cost_complete")),"authority")
    need(digest(data[execution+"claim.bin"])==receipt["execution_claim_sha256"] and
         digest(data[execution+"request.bin"])==receipt["request_sha256"],"claim and request")
    for name,r in before["files"].items():
        match(data[name],r)
    need(len(before["commands"])==6 and after["commands"]==before["commands"]+
         [["command-0006","completion-cost"]],"new entry")
    for name,kind in after["commands"]:
        need(data[name+"/kind.txt"].decode().strip()==kind,"entry kind")
    for k in ("request","finish"):
        need(newer[k]==json.loads(data[new+"completion."+k+".json"]),"retry")
    finish=newer["finish"]
    need(newer["new_owned_processes"]==0 and newer["permanent_claims_equal"] and
         newer["original_unknown_tail_retained"] and newer["old_claimed_original_fields_equal"],"claims")
    original="command-0003/"
    need(data[original+"kind.txt"].strip()==b"arm-Parent","parent identity")
    missing=[original+"owned/wait4."+suffix for suffix in ("json","complete")]
    clean=json.loads(data[original+"owned/collector-cleanup.json"])
    error=json.loads(data[original+"controller-failure.json"])
    need(not any(p in data for p in missing) and clean["collector_reaped"] and
         not clean["cleanup_confirmed"] and not clean["original_wait4_confirmed"] and
         clean["unknown_group_tail"] and not error["scope_complete"],"unknown original cost")
    need(not any(finish[x] for x in ("phase_complete","end_to_end_cost_complete",
         "production_reward_authorized","full_lifecycle_net_utility_established",
         "source_independence_established","production_adoption_authorized")),"finish")
    check=json.loads(supplement[ROOT+"v6-readback/D08_CLAIM_COST_READBACK.json"])
    need(check["old_unknown_tail_retained"] and not check["production_reward_authorized"] and
         not check["actual_recovery_cost"]["phase_complete"],"preserved outcome")
    need(finish["current_process_cpu_ns"]==94250000 and finish["wall_ns"]==94293708,"cost")
    return dict(old_files=62,execution_files=4,extra_files=len(new_parts),new_processes=0,
                new_commands=1,unknown_tail=True,cleanup_confirmed=False,original_wait4=False,
                recovery_cpu_ns=finish["current_process_cpu_ns"],recovery_wall_ns=finish["wall_ns"],
                complete=False)


def audit(repo,folder):
    def git(*args):
        return subprocess.check_output(["git","-C",str(repo),*args],timeout=180)
    need(git("rev-parse",SNAPSHOT+"^{tree}").decode().strip()==TREE,"tree")
    def read(name):
        data=(folder/safe(name)).read_bytes()
        need(data==git("show",SNAPSHOT+":"+EVIDENCE+name),"delivery bytes")
        return data
    index=read("DELIVERY_INDEX.json")
    meta=read("TRANSPORT_PARTS.json")
    need(digest(index)==INDEX and digest(meta)==PARTS,"delivery")
    expected=json.loads(index)
    files={}
    parts=0
    for archive,n in zip(json.loads(meta)["archives"],(8,4,4,3),strict=True):
        name=safe(archive["filename"])
        need(name not in files and len(archive["parts"])==n,"archive")
        raw=bytearray()
        for i,p in enumerate(archive["parts"],1):
            need(p["name"]==f"{name}.part-{i:03d}" and len(raw)==p["offset"],"segment")
            chunk=read(p["name"])
            match(chunk,p)
            raw.extend(chunk)
            parts+=1
        match(raw,archive)
        files[name]=bytes(raw)
    need(len(expected["payloads"])==8,"payload count")
    for row in expected["payloads"]:
        name=row["filename"]
        if name not in files:
            files[name]=read(name)
        match(files[name],row)
    need(len(files)==8,"payloads")
    sm=gzip.decompress(files["SUPPLEMENT_ORIGINAL_MANIFEST.json.gz"])
    need(digest(sm)=="2253f47814fade8501879ba4afa8a8a3d2401e074bd419d4f953072dd7596513","supplement")
    supplement,sa=verify_archive(files["DIRECT_PAIR_SOURCE_STYLE_AND_COMMIT_ORIGINALS.tar.gz"],
                    json.loads(sm)["members"],"name",3995,
                    lambda p:p.startswith(ROOT+"style-v6/") or
                    p.endswith(("ORIGINAL_MANIFEST.json","SOURCE_COMMITS.json",
                                         "D08_CLAIM_COST_READBACK.json","STYLE_RESULT.json")))
    history={}
    archives={}
    for number,n in zip((3,5,6),COUNTS[:3],strict=True):
        key=ROOT+f"v{number}-original-seal/ORIGINAL_MANIFEST.json"
        m=json.loads(supplement[key])
        data,stamp=verify_archive(files[f"DIRECT_PAIR_V{number}_ORIGINALS.tar.gz"],
                m["files"],"member",n,lambda p:p.endswith(("/RUN_RESULT.json","/junit.actual.original.xml"))
                or p.startswith(D08))
        archives[str(number)]=stamp
        history[str(number)]=records(data,number)
    archives["supplement"]=sa
    total=sum(x["members"] for x in archives.values())
    need(total==8648,"member count")
    return dict(snapshot=SNAPSHOT,tree=TREE,archives=archives,parts=parts,members=total,
                controls=history,recovery=recovery(data,supplement),source=source(git,files,supplement),
                production_authority=False,lifecycle_utility=False,original_filesystem_compared=False,
                controls_reexecuted=False)


if __name__=="__main__":
    print(json.dumps(audit(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
