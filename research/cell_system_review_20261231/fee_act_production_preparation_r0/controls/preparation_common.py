"""Preparation-only source/product custody; no candidate imports or calls."""
import os
from pathlib import Path
import stat
import time
import custody as C
import qualification_common as Q

def source_names(source):
    names=set()
    for here,dirs,files in os.walk(source,followlinks=False):
        if Path(here)==source:dirs[:]=[d for d in dirs if d!=".git"]
        for name in dirs:
            C.need(stat.S_ISDIR((Path(here)/name).lstat().st_mode),"ordinary source directory")
        for name in files:
            p=Path(here)/name
            C.need(stat.S_ISREG(p.lstat().st_mode),"ordinary source member")
            names.add(p.relative_to(source).as_posix())
            C.need(len(names)<=75002,"complete source namespace count")
    return names

def mutable_start(source,overlay,harnesses):
    rows=Q.unique_source_rows(overlay["files"],23)
    allowed={r["path"] for r in rows if r["path"]!="hia/fee_aware_act.hepta"}
    allowed.update(harnesses)
    allowed.update(("codex-rs/Cargo.lock","MODULE.bazel.lock"))
    saved={};total=0
    for name in sorted(allowed):
        raw=C.read(source/C.relative(name),16*C.MiB)
        total+=len(raw);C.need(total<=64*C.MiB,"all mutable original bytes")
        saved[name]={"content":raw.decode("utf-8"),"mode":
            "100755" if (source/name).stat().st_mode&0o111 else "100644",
            **Q.stream_pin(source/name,16*C.MiB,True)}
    return {"schema":"fee-act.production.preparation-mutable-start.r0",
            "allowed_paths":sorted(allowed),"files":saved,"bytes":total,
            "Core_immutable":Q.CORE,"permission_to_promote":False}

def capture_revision(source,initial,harnesses,mutable,root,label,deadline):
    """Save changed ordinary bytes before accepting the allowed change scope."""
    C.need(label.replace("_","").isalnum(),"literal revision label")
    expected={r["path"]:r for r in initial["files"]}
    for name in harnesses:
        C.need(name not in expected,"separate original harness overlay")
        before=mutable["files"][name]
        expected[name]={"path":name,**{k:before[k] for k in ("mode","bytes","sha256","git_blob")}}
    observed=source_names(source)
    C.save(root/"preparation"/(label+".namespace.json"),{
        "missing":sorted(set(expected)-observed),"extra":sorted(observed-set(expected))},16*C.MiB)
    C.need(observed==set(expected),"complete source namespace; no added/deleted source")
    rows=[];changes=[];changed_bytes=0;total=0
    for name in sorted(expected):
        C.need(time.monotonic()<deadline,"bounded original source snapshot deadline")
        path=source/name
        p=Q.stream_pin(path,256*C.MiB,True);total+=p["bytes"]
        C.need(total<=2*C.GiB,"same complete source byte ceiling")
        row={"path":name,"mode":"100755" if path.stat().st_mode&0o111 else "100644",**p}
        rows.append(row);before=expected[name]
        if any(row[k]!=before[k] for k in ("mode","bytes","sha256","git_blob")):
            raw=C.read(path,16*C.MiB);changed_bytes+=len(raw)
            C.need(changed_bytes<=64*C.MiB,"complete changed-source custody cap")
            C.need(C.pin(raw)=={k:p[k] for k in ("bytes","sha256")},"same changed bytes")
            output="preparation/changed/"+label+"/"+name
            C.write_new(root/output,raw,16*C.MiB)
            changes.append({"path":name,"before":{k:before[k] for k in ("mode","bytes","sha256","git_blob")},
                "after":{k:row[k] for k in ("mode","bytes","sha256","git_blob")},
                "saved_path":output,"allowed":name in mutable["allowed_paths"]})
    summary={"schema":"fee-act.production.preparation-source-revision.r0","label":label,
        "files":rows,"bytes":total,"changes":changes,"changed_bytes":changed_bytes,
        "base_revision":initial["revision"],"candidate_calls":0}
    C.save(root/"preparation"/(label+".inventory.json"),summary,16*C.MiB)
    C.need(all(r["allowed"] for r in changes),"only declared preparation edits")
    C.need(Q.stream_pin(source/"hia/fee_aware_act.hepta",C.MiB)==Q.CORE,"Core original bytes")
    return summary

def actual_inventory(revision,initial,harnesses):
    rows=[r for r in revision["files"] if r["path"] not in harnesses]
    return {"revision":initial["revision"],"files":rows,"bytes":sum(r["bytes"] for r in rows),
        "candidate_overlay":initial["candidate_overlay"],"preparation_label":revision["label"]}

def formal_binding(native,source):
    raw=C.read(native/"build.json",32*C.MiB);report=C.strict(raw)
    lock_raw=C.read(source/"hia/toolchain.json",2*C.MiB);lock=C.strict(lock_raw)
    C.need(report["status"]=="built" and report["build_mode"]=="native-selfhost" and
        report["compiler_fixed_point"] is True and report["compiler_sha256"]==Q.BOOTSTRAP and
        len(report["bootstrap_generations"])==3 and all(x["produced_sha256"]==Q.BOOTSTRAP
        for x in report["bootstrap_generations"]),"actual complete B1=B2=B3")
    C.need(report["toolchain"]==lock and report["toolchain_lock_sha256"]==C.pin(lock_raw)["sha256"] and
        len(lock["modules"])==194 and set(report["modules"])==set(lock["modules"]) and
        set(report["platform_components"])=={"fd_transfer","fd_sync"},"exact 194+2 preparation closure")
    C.need(report["fee_aware_act_allocator_profile"]=="libc-calloc-free-v1" and
        report["gaussian_pairwise_allocator_profile"]=="libc-calloc-free-v1","separate owned profiles")
    archives={}
    for name in ("fee_aware_act","gaussian_pairwise_forecast"):
        r=report["modules"][name];a=r["codex_link_abi"]
        C.need(r["allocator_profile"]=="libc-calloc-free-v1" and
            r["source_sha256"]==Q.stream_pin(source/("hia/"+name+".hepta"),C.MiB)["sha256"] and
            a["symbol"]=="codex_hia_"+name and a["archive"]=="libcodex_hia_"+name+".a" and
            a["archive_member"]=="hia.o" and a["defined_symbols"]==["codex_hia_"+name] and
            sorted(a["undefined_symbols"])==["calloc","free"],"actual original static profile")
        pin=Q.stream_pin(native/a["archive"],16*C.MiB)
        C.need(pin=={"bytes":a["archive_bytes"],"sha256":a["archive_sha256"]},"archive complete identity")
        archives[name]=pin
    return {"report":C.pin(raw),"archive_pins":archives,"modules":194,"platform_components":2,
        "bootstrap_sha256":Q.BOOTSTRAP,"production_extent":1048576,
        "source_toolchain":C.pin(lock_raw),"application_calls":0}

def proposed_inputs(source,overlay,harnesses,mutable,final,base_inventory):
    base={r["path"]:r for r in base_inventory["files"]}
    rows=[];names=set()
    for old in Q.unique_source_rows(overlay["files"],23):
        name=old["path"];names.add(name);raw=C.read(source/name,16*C.MiB)
        p=Q.stream_pin(source/name,16*C.MiB,True);before=old["before"]
        if before is None:
            C.need(name not in base,"new path absent from exact production parent")
        else:
            C.need(all(before[k]==base[name][k] for k in ("bytes","sha256","git_blob")),
                   "before identity remains exact original production parent")
        rows.append({"path":name,"mode":"100755" if (source/name).stat().st_mode&0o111 else "100644",
            "content":raw.decode("utf-8"),**p,"before":before})
    # Changed locks are explicit extra rows, never silently admitted by the
    # existing exact-23 qualification contract.
    for name in ("codex-rs/Cargo.lock","MODULE.bazel.lock"):
        if name in names:continue
        p=Q.stream_pin(source/name,16*C.MiB,True);before=mutable["files"][name]
        mode="100755" if (source/name).stat().st_mode&0o111 else "100644"
        if any(p[k]!=before[k] for k in ("bytes","sha256","git_blob")) or mode!=before["mode"]:
            C.need(all(before[k]==base[name][k] for k in ("bytes","sha256","git_blob")),
                   "lock before identity is production parent")
            rows.append({"path":name,"mode":mode,"content":C.read(source/name,16*C.MiB).decode(),
                **p,"before":{"path":name,**before}})
    C.need(len(rows)==len({r["path"] for r in rows}),"proposed source paths unique")
    harness=[]
    for name in sorted(harnesses):
        raw=C.read(source/name,C.MiB)
        harness.append({"path":name,"mode":"100755" if (source/name).stat().st_mode&0o111 else "100644",
                        "content":raw.decode(),**Q.stream_pin(source/name,C.MiB,True),
                        "before":harnesses[name]})
    return ({"schema":"fee-act.production.preparation-proposed-source.r0",
             "base_commit":overlay["base_commit"],"files":rows,
             "status":"review-required-not-qualified",
             "requires_qualification_count_revision":len(rows)!=23,"application_calls":0},
            {"schema":"fee-act.production.preparation-proposed-harnesses.r0","files":harness,
             "status":"review-required-not-qualified","application_calls":0})
