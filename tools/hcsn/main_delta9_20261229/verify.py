"""Reconcile the 609a source, census, test logs and the rebased Rust execution."""
from collections import Counter
from pathlib import Path
import gzip
import json
import re
import sys

from ..main_delta7_20261229.verify import git, pinned, read, digest, require
from .rebase import REPORT, ROOT, COLD, create, prepare


def coverage(d, snapshot):
    pub=read(d/"PUBLICATION_MANIFEST.json")
    for name,pin in pub["files"].items():
        require(Path(name).name==name,"metadata name")
        x=(d/name).read_bytes()
        require((len(x),digest(x))==(pin["bytes"],pin["sha256"]),name)
    c=read(d/"CURRENT_CENSUS.json")
    rows=json.loads(gzip.decompress((d/"CURRENT_TEXT_MANIFEST.json.gz").read_bytes()))
    selected=json.loads(gzip.decompress((d/"CURRENT_SOURCE_INDEX.json.gz").read_bytes()))
    idx={x["path"]:x for x in rows}
    require(len(idx)==len(rows)==c["eligible_paths"] and c["commit"]==pub["source_commit"],"scope")
    require({k:x for k,x in idx.items() if x["topics"]}=={x["path"]:x for x in selected},"subset")
    by_id={}
    for x in rows:
        v=(x["bytes"],x["sha256"])
        require(by_id.setdefault(x["git_blob"],v)==v,"blob metadata disagreement")
    counts=Counter(k for x in selected for k in x["topics"])
    require(len(by_id)==c["unique_eligible_blobs"] and counts==c["topic_counts"],"counts")
    previous=ROOT/"research/hcsn_content_audit_20261229/objects.jsonl"
    cache={x["oid"]:x for x in map(json.loads,previous.read_bytes().splitlines())}
    matched=0
    content_bytes=0
    objects=set()
    for x in selected:
        if "hcsn" not in x["topics"]:
            continue
        f=snapshot/x["path"]
        require(not f.is_symlink() and f.resolve().is_relative_to(snapshot.resolve()),"snapshot path")
        b=f.read_bytes()
        require((len(b),git(b),digest(b))==(x["bytes"],x["git_blob"],x["sha256"]),"HCSN text")
        b.decode("utf-8")
        objects.add(x["git_blob"])
        content_bytes+=len(b)
        if x["git_blob"] in cache:
            y=cache[x["git_blob"]]
            require((x["sha256"],x["bytes"])==(y["sha256"],y["bytes"]),"HCSN identity")
            matched+=1
    return dict(source=c["commit"],paths=len(rows),objects=len(by_id),keywords=len(selected),
                topics=dict(counts),hcsn_linked_to_previous_objects=matched,hcsn_paths_verified=counts["hcsn"],
                hcsn_bytes_over_paths=content_bytes,hcsn_unique_blobs=len(objects))


def typed(d,root):
    test=read(d/"TEST_RESULT.json")
    fix=read(d/"FIX_FMT_RESULT.json")
    before=read(d/"TESTED_SOURCE_BEFORE.json")
    after=read(d/"FINAL_SOURCE.json")
    require(before["source_set_sha256"]==test["source_set_sha256"],"test source")
    require(set(before["files"])==set(after),"typed files")
    require(all(s["exit_code"]==0 for x in (test,fix) for s in x["steps"]),"steps")
    for name,x in after.items():
        b=(root/name).read_bytes()
        require((git(b),digest(b),len(b))==(x["git_blob"],x["sha256"],x["bytes"]),"source identity")
    changed={k for k,v in after.items() if v["sha256"]!=before["files"][k]["sha256"]}
    require(changed==set(fix["changed_since_test"]),"post-test drift")
    for rec in (test,fix):
        for k,x in rec["streams"].items():
            require(k in ("stdout","stderr") and Path(x["gzip_path"]).name==x["gzip_path"],"path")
            b=(d/x["gzip_path"]).read_bytes()
            log=gzip.decompress(b)
            require((len(b),digest(b))==(x["gzip_bytes"],x["gzip_sha256"]),"stream")
            require((len(log),digest(log))==(x["published_bytes"],x["published_sha256"]),"published")
    log=gzip.decompress((d/"typed_test_stderr.log.gz").read_bytes())
    names=re.findall(rb"^ +PASS +\[[^]]+\] \( *(\d+)/348\) (.+)$",log,re.M)
    require(len(names)==len(set(t[1] for t in names))==348 and
            set(int(t[0]) for t in names)==set(range(1,349)) and
            test["test_summary"].encode() in log and b"0 skipped" in log,"named outcomes")
    return dict(named_passes=len(names),files=len(after),formatted=sorted(changed),
                phases=[x["phase"] for x in test["steps"]],upstream=True)


def selection(root):
    d=root/"tools/hcsn/theta_edit_selection_20261229"
    pre=read(d/"PREREGISTRATION.json")
    for path,v in pre["files_sha256"].items():
        require(digest((root/path).read_bytes())==v,"selection protocol")
    lock=read(d/"SELECTION.lock.json")
    seal=read(d/"SELECTION.seal.json")
    start=read(d/"HOLDOUT_EVALUATION.started.json")
    record=read(d/"RESULTS.local.json")
    identity=digest((d/"SELECTION.lock.json").read_bytes())
    require(all(x["selection_sha256"]==identity for x in (seal,start,record)),"sealed")
    require(pre["registered_at_utc"]<lock["locked_at_utc"]<start["started_at_utc"]<
            record["completed_at_utc"],"reported sequence")
    require(lock["selected_id"]==start["selected_id"]==record["selected_id"] and
            lock["memory_sha256"]==digest((root/"tools/hcsn/theta_memory_20261229/memory.py").read_bytes()),
            "selected")
    rows=record["fresh_holdout"]
    require(rows["evaluation_passes"]==1 and rows["count"]==1024,"scope")
    return dict(selected=lock["selected_id"],sha256=identity,holdout=rows["count"],
                original_metrics=rows["metrics"],new_holdout_runs=0)


def verify(root,snapshot):
    sources=read(REPORT/"SOURCES.json")
    data=dict(main=sources["main"],paths=pinned(root,sources["changes"]),commits=len(sources["commits"]))
    data["coverage"]=coverage(root/"research/hcsn_rollover_theta_20261229/coverage",snapshot)
    data["upstream"]=typed(root/"research/cell_system_review_20261229/typed_integration",root)
    data["selection"]=selection(root)
    base,meta,diff,attached=create(root/"codex-rs")
    require(meta==read(REPORT/"REBASE.json") and diff==(REPORT/"SUCCESSOR.patch").read_bytes(),"rebase")
    result=read(REPORT/"QUALIFIED.json")
    require(result["tree_index"]==meta["index_sha256"] and result["base_index"]==meta["before"] and
            result["patch"]==digest(diff) and result["main"]==sources["main"],"test pin")
    prev=read(COLD.parent/"COLD.json")
    for k in ("passed","failed","ignored","filtered","all_names_sha256","new_and_related","lock","rust"):
        require(result[k]==prev[k],"same suite "+k)
    require(result["passed"]==332 and not result["failed"] and result["temporary_tree_removed"],"result")
    data["replay"]=dict(before=len(base),after=result["tree_count"],passed=result["passed"],
        changed=len(meta["files"]),warnings=result["warnings"],harness_sha256=digest(prepare(base,meta,diff,attached)))
    return data


if __name__=="__main__":
    print(json.dumps(verify(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True,indent=2))
