"""Check two original evidence deliveries. Never invoke a bundled command."""
from collections import Counter
from io import BytesIO
from pathlib import Path
import gzip
import json
import subprocess
import sys
import zipfile

from paired_evidence import digest,match,need,safe

TIP="d90963a92223e9d52926c12f94dc81fcb3eb1a9d"
TREE="ed8eaeff4e92b32b83794e8cfb61e103195bb526"
STYLE="da3bcb6dd6dd70585e53d26d2e5923defdcf1609"
COLD="d029d2a9e7a593d31401409127ea170752210887"
FOLDER="research/cell_federation/"
RIDGE=FOLDER+"persistent_memory/online_head/exact_ftrl/"
SOURCE=FOLDER+"observable_ingress/source_bridge/"
STAMP="evidence/20261228/"
ORIGINAL="0dcfcb6642c09ba5c23d3c42589d3f55a86f509026007b7133f4c696a5e66b90"
INDEX="a3aae6c74a42d89745187f3d6d79bb85c22b4a9fd5b43601241c56d3bd513057"


def archive(data,n):
    files={}
    with zipfile.ZipFile(BytesIO(data)) as z:
        entries=z.infolist()
        need(len(entries)==n+1 and sum(e.file_size for e in entries)<5000000,"archive")
        for e in entries:
            p=safe(e.filename)
            need(p not in files,"duplicate")
            files[p]=z.read(e)
    manifest=files.pop("MEMBER_MANIFEST.json")
    items=json.loads(manifest)
    need(len(files)==len(items)==len({r["member"] for r in items})==n,"inventory")
    for row in items:
        match(files[safe(row["member"])],row)
    return manifest,files


def ridge(read):
    folder=RIDGE+STAMP
    info=read(folder+"INDEX.json")
    need(digest(info)==ORIGINAL,"arithmetic delivery")
    index=json.loads(info)
    z=read(folder+"ORIGINAL_EVIDENCE.zip")
    w=read(folder+"WORKFLOW_EVIDENCE.zip")
    match(z,index["original_evidence"])
    match(w,index["workflow_evidence"])
    m,f=archive(z,36)
    _,workflow=archive(w,42)
    match(m,index["readback_manifest"])
    for field in index["source"]:
        name=Path(field["path"]).name
        b=read(RIDGE+name)
        match(b,field)
        need(f["registered/"+name]==b,"registered source")
    result=read(folder+"RESULTS.md")
    match(result,index["results"])
    need(result in f.values(),"archived results")
    status=json.loads(f["operator/STATUS.json"])
    need(status["job_id"]==index["original_job"] and status["exit_code"]==0 and
         status["output_complete"] and not status["automatic_retry"],"run")
    finish=json.loads(f["run/FINISH.json"])
    need(finish["accepted"] and not any(finish[k] for k in
         ("model_calls","provider_calls","production_adoption_executed","rust_builds",
          "actual_user_tasks","automatic_retry","outer_failure")),"scope")
    prefix=json.loads(f["readback/PREFIX_INDEX.json"])
    numbers=Counter()
    seen=Counter()
    entered=[]
    completed=[]
    for i,part in enumerate(prefix,1):
        name=f"F{i:02}"
        need(name==part["control"],"control order")
        summary=json.loads(f["run/"+name+".json"])
        need(summary["accepted"] and not summary["failure"] and not summary["model_calls"] and
             not summary["production_adoption_executed"] and not summary["provider_calls"],"case")
        numbers.update(summary["counts"])
        data=f["run/"+name+".prefix.jsonl"]
        match(data,part["original"])
        offset=0
        for pos,(line,row) in enumerate(zip(data.splitlines(keepends=True),part["lines"],strict=True),1):
            match(line,row)
            r=json.loads(line)
            k=r["kind"]
            need(row["line_number"]==pos and row["byte_offset"]==offset and row["kind"]==k
                 and row["call"]==r.get("call"),"prefix event")
            seen[k]+=1
            offset+=len(line)
            if k=="oracle_entered":
                need(entered==completed,"unfinished oracle")
                entered.append(r["call"])
            if k=="oracle_completed":
                completed.append(r["call"])
                need(entered==completed,"completion order")
        need(offset==len(data),"prefix tail")
    need(len(prefix)==8 and entered==completed==list(range(1,85)) and sum(seen.values())==238 and
         numbers==finish["counts"]==dict(oracle_entered=84,oracle_completed=84,objective_evaluations=65),
         "arithmetic counts")
    case=json.loads(f["run/F06.json"])["actual"]
    for field,value in (("actual_loss",209715200),("comparator_loss",109051904),("deployed_regret",100663296)):
        need(case[field]==dict(numerator=str(value),denominator="1"),"quantization result")
    return dict(original=len(f),workflow=len(workflow),embedded_manifests=2,controls=len(prefix),
                counts=dict(numbers),events=dict(seen),original_job=status["job_id"],model_calls=0)


def tree(git,rev,paths):
    rows={}
    data=git("ls-tree","-r","-z","--full-tree",rev)
    for line in data.split(b"\0"):
        if not line:
            continue
        meta,p=line.split(b"\t",1)
        k=p.decode(errors="surrogateescape")
        if k in paths:
            rows[k]=meta.decode().split()
    return rows


def ingress(read,git):
    folder=SOURCE+STAMP
    index=read(folder+"INDEX.json")
    need(digest(index)==INDEX,"HMI index")
    meta=json.loads(index)
    files={}
    for row in meta["git_files"]:
        path=safe(row["repo_path"])
        need(path.startswith(folder) and path not in files,"repository path")
        data=read(path)
        match(data,row["committed"])
        uncompressed=gzip.decompress(data) if row["gzip"] else data
        match(uncompressed,row["original"])
        files[path]=uncompressed
    need(len(files)==9 and not meta["git_index_is_complete_raw_archive"] and
         not meta["new_combined_full_pass_claim"] and meta["tests_after_style"]==0 and
         meta["no_new_production_authorization_or_replay_grant"],"delivery scope")
    raw=files[folder+"FULL_MEMBER_MANIFEST.jsonl.gz"]
    match(raw,meta["full_original_member_manifest"])
    entries=[json.loads(line) for line in raw.splitlines()]
    items={safe(r["archive_path"]):r for r in entries}
    sources={r["source_path"]:r for r in entries}
    need(len(items)==len(entries)==25625 and
         sum(e["bytes"] for e in items.values())==1882623876,"archive inventory")
    for b in meta["all_four_original_binaries_retained_outside_git"]:
        row=sources[b["path"]]
        need(b["sha256"]==row["sha256"] and b["bytes"]==row["bytes"],"binary index")
    binding=json.loads(files[folder+"FINAL_SOURCE_BINDING_V1.json.gz"])
    data=json.loads(files[folder+"PUBLICATION_ANALYSIS_V3.json.gz"])
    skips=json.loads(files[folder+"SIX_ORIGINAL_SKIPS_READBACK.json.gz"])
    costs=json.loads(files[folder+"ACTUAL_COMMAND_COSTS.json.gz"])
    gate=meta["actual_full_gate"]
    need(gate==dict(failed=1,passed=351,nextest_ignored=6,junit_skipped_entries=0) and
         all(data["original_full_gate"][k]==v for k,v in gate.items()) and
         len(skips["records"])==skips["nextest_ignored"]==6 and
         meta["separate_targeted_c03"]==dict(failed=0,passed=1,prior_351_reexecuted=False)
         and data["completed_fixture_markers"]==11,"original outcomes")
    need(not binding["bazel_gate_passed"] and not binding["tests_after_fix_or_fmt"] and
         data["isolated_bazel_exit"]==meta["bazel_dependency_gate"]["isolated_exit"]==37,
         "Bazel scope")
    rows={safe(e["path"]):e for e in binding["source_files"]}
    need(len(rows)==len(binding["source_files"])==1275,"source entries")
    tested,final,tip=[tree(git,rev,rows) for rev in (COLD,STYLE,TIP)]
    mismatches={}
    changed=[]
    divergent=[]
    for p,r in rows.items():
        member=sources[r["snapshot"]]
        need(member["bytes"]==r["bytes"] and member["sha256"]==r["sha256"],"recorded snapshot")
        if final[p]!=[r["mode"],"blob",r["git_blob"]]:
            need(final[p][:2]==[r["mode"],"blob"],"kind")
            mismatches[p]=[r["git_blob"],final[p][2]]
        if final[p]!=tested.get(p):
            changed.append(p)
        if final[p]!=tip.get(p):
            divergent.append(p)
    need(mismatches=={"codex-rs/Cargo.lock":["a3ceebc722895edaebeb58d73987ee1bfeae185c",
                                             "ad7517944c396491cd08f1dc5f0dd12e221a795c"]},
         "measured vs published lock divergence")
    need(sorted(changed)==sorted(binding["source_changes_after_test"]),"post-test scope")
    return dict(payloads=len(files),commands=len(costs["commands"]),manifest=len(items),
                archive=meta["full_archive"]["sha256"],manifest_sha256=digest(raw),
                original_git_head=binding["final_rust_head"],published_style=STYLE,
                original_and_published_id_match=STYLE==binding["final_rust_head"],
                source_blobs=len(rows),source_mismatches=mismatches,
                source_matches=len(rows)-len(mismatches),exact_source_match=not mismatches,
                changed_after_test=sorted(changed),later_changes=sorted(divergent),
                raw_archive_checked_in_this_program=False,original_full=gate,c03_separate=True,
                original_bazel_exit=37,original_post_style_tests=0,production=False)


def audit(repo):
    def git(*args):
        return subprocess.check_output(["git","-C",str(repo),*args],timeout=260)
    need(git("rev-parse",TIP+"^{tree}").decode().strip()==TREE,"snapshot")
    def read(path):
        return git("show",TIP+":"+safe(path))
    return dict(snapshot=TIP,tree=TREE,ridge=ridge(read),ingress=ingress(read,git),reexecuted=False)


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),sort_keys=True,indent=2))
