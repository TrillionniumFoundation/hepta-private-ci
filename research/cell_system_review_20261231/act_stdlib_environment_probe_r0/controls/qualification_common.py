"""Binding, streaming custody and complete source guards. No HIA imports."""
import hashlib
import io
import os
from pathlib import Path
import shutil
import stat
import sys
import time
import zipfile
import custody as C

REPOSITORY="TrillionniumFoundation/hepta-private-ci"
OFFICIAL="dc7c2d68440cc030426054e19665b6f20a85290a"
CORE={"bytes":79438,"sha256":"243e6b8e156c09d95667b3de11500d7ba73d576188a126145e80e0d069ceb174"}
BOOTSTRAP="515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a"
SOURCE_REVISION="f9357e12607725ac29e957b7dc683a20b9009025"
# The sole 120000 entry in the original complete f935 Git tree.  These are
# the bytes of the link itself, never bytes read through its target.
SOURCE_SYMLINKS={"codex-rs/vendor/bubblewrap/LICENSE":{
    "literal_hex":"434f5059494e47","bytes":7,
    "sha256":"400d38e5cfee181230373a8b02d38f50271a5bf62c62410382efddb8e8b19e22",
    "git_blob":"d24842f3cdcf2e447f9a7a26fa387ad63f5c4b91"}}

def source_object_identity(st):
    return {k:getattr(st,"st_"+k) for k in
            ("dev","ino","mode","nlink","uid","gid","size","mtime_ns","ctime_ns")}

def source_symlink_pin(source,name):
    """Linux O_PATH|O_NOFOLLOW reads only the held, explicitly allowed link."""
    source=Path(source);relative=C.relative(name)
    C.need(name in SOURCE_SYMLINKS,"explicit original tracked symlink")
    C.need(source.is_absolute() and source.anchor=="/" and ".." not in source.parts,
           "absolute original source root")
    C.need(hasattr(os,"O_PATH"),"Linux held symlink descriptor support")
    wanted=SOURCE_SYMLINKS[name]
    flags=os.O_PATH|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC
    descriptors=[];chain=[]
    try:
        current=os.open("/",flags);descriptors.append(current)
        for part in source.parts[1:]+relative.parts[:-1]:
            before=os.stat(part,dir_fd=current,follow_symlinks=False)
            C.need(stat.S_ISDIR(before.st_mode),"ordinary source-link ancestor")
            child=os.open(part,flags,dir_fd=current);descriptors.append(child)
            key=(before.st_dev,before.st_ino,before.st_mode)
            held=os.fstat(child)
            C.need((held.st_dev,held.st_ino,held.st_mode)==key,"held original source-link ancestor")
            chain.append((current,part,child,key));current=child
        leaf=relative.name
        before=os.stat(leaf,dir_fd=current,follow_symlinks=False)
        C.need(stat.S_ISLNK(before.st_mode) and 0<before.st_size<=4096,
               "bounded original symlink object")
        identity=source_object_identity(before)
        fd=os.open(leaf,os.O_PATH|os.O_NOFOLLOW|os.O_CLOEXEC,dir_fd=current)
        descriptors.append(fd)
        C.need(source_object_identity(os.fstat(fd))==identity,"opened original symlink object")
        raw=os.readlink(b"",dir_fd=fd)
        C.need(type(raw) is bytes and len(raw)==before.st_size,"exact held link literal length")
        pin={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
             "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest(),
             "literal_hex":raw.hex()}
        C.need(pin==wanted,"exact original Git symlink literal")
        C.need(source_object_identity(os.fstat(fd))==identity and
               source_object_identity(os.stat(leaf,dir_fd=current,follow_symlinks=False))==identity,
               "stable held and named symlink after read")
        for parent,part,child,key in chain:
            held=os.fstat(child);named=os.stat(part,dir_fd=parent,follow_symlinks=False)
            C.need((held.st_dev,held.st_ino,held.st_mode)==key==
                   (named.st_dev,named.st_ino,named.st_mode),"connected original source-link ancestors")
        return {"mode":"120000",**pin,"symlink_identity":identity}
    finally:
        for fd in reversed(descriptors):os.close(fd)

def source_member_pin(source,name):
    """Ordinary source bytes keep their old guard; one link has its own guard."""
    source=Path(source);path=source/C.relative(name);before=path.lstat()
    if stat.S_ISLNK(before.st_mode):return source_symlink_pin(source,name)
    C.need(stat.S_ISREG(before.st_mode),"ordinary tracked source or explicit original link")
    pin=stream_pin(path,256*C.MiB,True)
    C.need(source_object_identity(path.lstat())==source_object_identity(before),
           "stable ordinary source object and mode")
    return {"mode":"100755" if before.st_mode&0o111 else "100644",**pin}

def source_namespace(source):
    source=Path(source);C.need(stat.S_ISDIR(source.lstat().st_mode),"ordinary source root")
    observed=set();links={}
    for here,dirs,files in os.walk(source,followlinks=False):
        if Path(here)==source:dirs[:]=[d for d in dirs if d!=".git"]
        for name in dirs:C.need(stat.S_ISDIR((Path(here)/name).lstat().st_mode),"ordinary source directory")
        for name in files:
            p=Path(here)/name;relative=p.relative_to(source).as_posix();st=p.lstat()
            if stat.S_ISLNK(st.st_mode):
                links[relative]={"path":relative,**source_symlink_pin(source,relative)}
            else:C.need(stat.S_ISREG(st.st_mode),"ordinary source member")
            observed.add(relative);C.need(len(observed)<=75002,"complete source namespace count")
    return observed,links

def source_link_rows(inventory):
    """Validate saved link literals without following or reopening any source."""
    revision=inventory["revision"]
    C.need(revision in (SOURCE_REVISION,OFFICIAL),"fixed source/compiler inventory revision")
    rows=inventory["files"];C.need(len(rows)==len({r["path"] for r in rows}),"unique source inventory rows")
    links={}
    for row in rows:
        name=row["path"];C.relative(name)
        C.need(row["mode"] in ("100644","100755","120000"),"tracked Git blob mode; no gitlink")
        if row["mode"]!="120000":continue
        C.need(name in SOURCE_SYMLINKS and set(row)==
               {"path","mode","bytes","sha256","git_blob","literal_hex","symlink_identity"},
               "exact saved original source-link schema")
        C.need({k:row[k] for k in SOURCE_SYMLINKS[name]}==SOURCE_SYMLINKS[name],
               "complete saved source-link literal")
        identity=row["symlink_identity"]
        C.need(type(identity) is dict and set(identity)==
               {"dev","ino","mode","nlink","uid","gid","size","mtime_ns","ctime_ns"} and
               all(type(v) is int for v in identity.values()) and
               stat.S_ISLNK(identity["mode"]) and identity["size"]==row["bytes"] and
               identity["nlink"]>0,"complete original nofollow link identity")
        links[name]=row
    wanted=set(SOURCE_SYMLINKS) if revision==SOURCE_REVISION else set()
    C.need(set(links)==wanted,"exact one source symlink and no compiler symlink")
    return links

def stream_pin(path,cap,git_blob=False,fsync=False,on_failure=None):
    """Original no-follow pin, with optional pre-propagation failure evidence."""
    path=Path(path);before=opened=finished=after=None;total=0
    operation="lstat";reported=False
    def report(code,message,error=None):
        nonlocal reported
        if on_failure is None or reported:return
        reported=True
        def observed(st):
            if st is None:return None
            value=source_object_identity(st)
            value["file_type"]=( "regular" if stat.S_ISREG(st.st_mode) else
                "directory" if stat.S_ISDIR(st.st_mode) else
                "symlink" if stat.S_ISLNK(st.st_mode) else
                "fifo" if stat.S_ISFIFO(st.st_mode) else
                "socket" if stat.S_ISSOCK(st.st_mode) else
                "character_device" if stat.S_ISCHR(st.st_mode) else
                "block_device" if stat.S_ISBLK(st.st_mode) else "other")
            return value
        on_failure({"error_code":code,"original_message":message,"operation":operation,
            "path":str(path),"cap_bytes":cap,"bytes_read":total,
            "lstat_before":observed(before),"opened_fd":observed(opened),
            "finished_fd":observed(finished),"lstat_after":observed(after),
            "exception":None if error is None else {"type":type(error).__name__,
                "message":str(error),"errno":getattr(error,"errno",None)}})
    def require(ok,code,message):
        if not ok:report(code,message)
        C.need(ok,message)
    try:
        before=path.lstat()
        operation="ordinary_file_guard"
        require(stat.S_ISREG(before.st_mode),"FILE_NOT_REGULAR","bounded ordinary file")
        operation="file_size_guard"
        require(before.st_size>=0,"FILE_NEGATIVE_SIZE","bounded ordinary file")
        require(before.st_size<=cap,"FILE_EXCEEDS_REMAINING_CAP","bounded ordinary file")
        operation="open_no_follow"
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
        sha=hashlib.sha256();git=hashlib.sha1(b"blob "+str(before.st_size).encode()+b"\0")
        operation="fdopen"
        with os.fdopen(fd,"rb") as f:
            operation="opened_fd_identity";opened=os.fstat(f.fileno())
            require(C.signature(opened)==C.signature(before),"FILE_OPEN_IDENTITY_CHANGED","opened original file")
            while True:
                operation="read";block=f.read(min(1<<20,before.st_size-total+1))
                if not block:break
                total+=len(block)
                require(total<=before.st_size,"FILE_EXCEEDS_DECLARED_EOF","exact bounded EOF")
                sha.update(block);git.update(block)
            operation="exact_EOF_guard"
            require(total==before.st_size,"FILE_SHORT_EOF","stable complete file")
            operation="finished_fd_identity";finished=os.fstat(f.fileno())
            require(C.signature(finished)==C.signature(before),"FILE_FD_IDENTITY_CHANGED","stable complete file")
            if fsync:
                operation="fsync";os.fsync(f.fileno())
        operation="path_lstat_after";after=path.lstat()
        require(C.signature(after)==C.signature(before),"FILE_PATH_IDENTITY_CHANGED","stable path after complete read")
        out={"bytes":total,"sha256":sha.hexdigest()}
        if git_blob:out["git_blob"]=git.hexdigest()
        return out
    except OSError as error:
        report("FILE_IO_ERROR","original file operation failed",error)
        raise
    except Exception as error:
        report("FILE_UNEXPECTED_EXCEPTION","original file operation raised an unexpected exception",error)
        raise

def unique_source_rows(rows,expected):
    C.need(type(rows) is list and len(rows)==expected,"exact candidate source row count")
    seen=set()
    for row in rows:
        C.need(type(row) is dict and type(row.get("path")) is str,"ordinary source row")
        name=row["path"]
        C.need(str(C.relative(name))==name and name not in seen,
               "candidate source paths must be canonical and unique")
        seen.add(name)
        C.need(row.get("mode") in ("100644","100755") and
               type(row.get("content")) is str,"explicit source mode and text")
        before=row.get("before")
        C.need(before is None or (type(before) is dict and before.get("path")==name),
               "before-image path equals unique destination")
    return rows

def load_capsule(root,wanted_sha):
    root=Path(root).resolve(strict=True)
    raw=C.read(root/"CAPSULE_MANIFEST.json",2*C.MiB)
    C.need(C.pin(raw)["sha256"]==wanted_sha,"exact reviewed capsule manifest")
    m=C.strict(raw); C.need(m["schema"]=="fee-act.production.capsule.r0","capsule schema")
    C.need(type(m["files"]) is dict and len(m["files"])<=80,"finite capsule")
    C.check_namespace(root,set(m["files"])|{"CAPSULE_MANIFEST.json"})
    for name,pin in m["files"].items():
        C.need(stream_pin(root/C.relative(name),16*C.MiB)==pin,"capsule original "+name)
    binding=C.strict(C.read(root/"BINDING.json",2*C.MiB))
    # First executable gate. This draft must fail here, before a compiler,
    # dependency preparation, or native subprocess is started.
    C.need(binding["status"]=="root-reviewed-bound" and binding["execution_enabled"] is True,
           "UNBOUND_PRODUCTION_PARENT: draft is not executable")
    for key in ("production_parent_commit","production_parent_tree","source_overlay_inventory_sha256","source_merge_review_sha256","trigger_parent_commit"):
        C.need(type(binding.get(key)) is str and len(binding[key]) in (40,64) and
               all(x in "0123456789abcdef" for x in binding[key]),"explicit frozen "+key)
    protocol=C.strict(C.read(root/"PROTOCOL.json",2*C.MiB))
    C.need(binding["protocol"]==C.pin(C.read(root/"PROTOCOL.json",2*C.MiB)),"protocol binding")
    C.need(protocol.get("operation_mode") in ("qualification","preparation-only") and
           binding.get("operation_mode")==protocol["operation_mode"],"exact separately reviewed operation")
    prefixes={"qualification":"hepta-fee-act-production-r1",
              "preparation-only":"hepta-fee-act-production-preparation-r1"}
    C.need(binding.get("work_prefix")==prefixes[protocol["operation_mode"]],"explicit independent work identity")
    C.need(binding.get("artifact_prefix")==binding["work_prefix"].removeprefix("hepta-"),
           "same artifact operation identity")
    C.need(protocol["automatic_retries"]==0 and protocol["production_modules"]==194 and
           protocol["production_common_extent"]==1048576 and protocol["Core"]==CORE,
           "fixed production scope, no inherited qualification")
    C.need(binding["candidate_source_count"]==protocol["candidate_source_files"]==23,
           "canonical23 source count; duplicate-path draft rejected")
    C.need(protocol["resources"]["complete_native_raw_plus_manifest_bytes"]==
           (512 if protocol["operation_mode"]=="preparation-only" else 256)*C.MiB and
           protocol["resources"]["complete_native_archive_bytes"]==256*C.MiB and
           protocol["resources"]["evidence_bytes"]==512*C.MiB,"exact per-mode raw and archive budgets")
    return root,m,binding,protocol

def actions(binding):
    mapping={"repository":"GITHUB_REPOSITORY","sha":"GITHUB_SHA","ref":"GITHUB_REF",
        "event_name":"GITHUB_EVENT_NAME","run_id":"GITHUB_RUN_ID","run_attempt":"GITHUB_RUN_ATTEMPT",
        "job":"GITHUB_JOB","workflow_ref":"GITHUB_WORKFLOW_REF","workflow_sha":"GITHUB_WORKFLOW_SHA"}
    a={k:os.environ.get(v,"") for k,v in mapping.items()}
    C.need(a["repository"]==REPOSITORY and a["ref"]=="refs/heads/main" and
        a["event_name"]=="push" and a["run_attempt"]=="1" and a["job"]=="qualification" and
        a["run_id"].isascii() and a["run_id"].isdecimal(),"unique original push attempt")
    C.need(a["workflow_sha"]==a["sha"] and a["workflow_ref"]==REPOSITORY+"/"+
        binding["workflow_path"]+"@refs/heads/main","actual workflow source identity")
    C.need(len(a["sha"])==40 and all(c in "0123456789abcdef" for c in a["sha"]),"head commit")
    return a

def control(argv,root,label,timeout=30,cap=4*C.MiB,cwd=None,env=None):
    result,out,err=C.run_control([str(x) for x in argv],Path(root)/"control"/"commands",label,
        timeout,env=env,cwd=cwd,cap=cap)
    C.need(result["exit_code"]==0,"original control failed: "+label)
    return out,err

def tracked_inventory(source,revision,root,label,git,env):
    source=Path(source)
    head,_=control([git,"-C",source,"rev-parse","HEAD"],root,label+"_head",env=env)
    C.need(head.decode().strip()==revision,"fixed checkout revision")
    C.need(label in ("source_base","compiler_base"),"only two frozen full-tree inventories")
    listing,_=control([git,"-C",source,"ls-tree","-r","-z",revision],root,label+"_tree",
                      cap=16*C.MiB,env=env)
    C.need(revision==(SOURCE_REVISION if label=="source_base" else OFFICIAL),"fixed inventory source policy")
    rows=[]; total=0
    for part in listing.split(b"\0"):
        if not part:continue
        meta,name=part.split(b"\t",1);mode,kind,blob=meta.decode().split();name=name.decode()
        C.need(mode in ("100644","100755","120000") and kind=="blob","complete tracked blobs; no gitlink")
        p=source_member_pin(source,name)
        C.need(p["mode"]==mode and p["git_blob"]==blob,"exact tracked Git mode and blob "+name)
        total+=p["bytes"];C.need(len(rows)<75000 and total<=2*C.GiB,"tracked source bound")
        rows.append({"path":name,**p})
    C.need(rows and len({r["path"] for r in rows})==len(rows),"unique full tracked inventory")
    inventory={"revision":revision,"files":rows,"bytes":total};source_link_rows(inventory)
    status,_=control([git,"-C",source,"status","--porcelain","--untracked-files=all"],root,
        label+"_status",env=env)
    C.need(status==b"","clean immutable checkout before control overlays")
    return inventory

def recheck_inventory(source,inventory,overlays=None):
    source=Path(source);expected_links=source_link_rows(inventory)
    expected={r["path"] for r in inventory["files"]}
    for r in inventory["files"]:
        C.need({"path":r["path"],**source_member_pin(source,r["path"])}==r,
               "tracked source mode, full bytes and retained link identity before/after "+r["path"])
    overlays=overlays or {}
    for name,pin in overlays.items():
        C.need(name not in expected and stream_pin(source/C.relative(name),C.MiB)==pin,
               "declared qualification-only overlay")
        expected.add(name)
    observed,observed_links=source_namespace(source)
    C.need(observed_links==expected_links,"complete retained source-link objects")
    C.need(observed==expected,"complete unchanged source namespace")
    return {"files":len(expected),"inventory_sha256":C.pin(C.encode(inventory))["sha256"],
            "qualification_overlays":overlays}

def tree_size(root,cap,count=500000):
    total=0;n=0
    if not Path(root).exists():return {"bytes":0,"files":0}
    for here,ds,fs in os.walk(root,followlinks=False):
        for d in ds:C.need(stat.S_ISDIR((Path(here)/d).lstat().st_mode),"ordinary budget directory")
        for f in fs:
            st=(Path(here)/f).lstat();C.need(stat.S_ISREG(st.st_mode),"ordinary budget file")
            total+=st.st_size;n+=1
            C.need(total<=cap and n<=count,"finite complete tree capacity")
    return {"bytes":total,"files":n}

def seal_tree(root,archive,raw_cap=512*C.MiB,archive_cap=None):
    archive_cap=raw_cap if archive_cap is None else archive_cap
    C.need(type(raw_cap) is int and type(archive_cap) is int and
           0<raw_cap<=512*C.MiB and 0<archive_cap<=512*C.MiB,"separate bounded raw and archive caps")
    root=Path(root);archive=Path(archive)
    C.need(not archive.exists() and root not in archive.parents,"archive outside captured tree")
    files,dirs=C.namespace(root); C.need(len(files)<=50000,"artifact member count")
    rows=[];total=0
    for name in sorted(files):
        p=stream_pin(root/name,256*C.MiB,fsync=True);total+=p["bytes"]
        C.need(total<=raw_cap,"all original evidence bytes before compression")
        rows.append({"path":name,**p})
    C.need("MANIFEST.json" not in files,"new original manifest name")
    manifest=C.encode({"schema":"fee-act.production.original-manifest.r0","files":rows,"bytes":total})
    C.need(total+len(manifest)<=raw_cap,"complete uncompressed archive including manifest")
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for row in rows:z.write(root/row["path"],row["path"])
        z.writestr("MANIFEST.json",manifest)
    with archive.open("rb") as f:os.fsync(f.fileno())
    archive_pin=stream_pin(archive,archive_cap)
    verified_raw=C.read(archive,archive_cap)
    C.need(C.pin(verified_raw)==archive_pin,"same complete archive bytes for CRC")
    with zipfile.ZipFile(io.BytesIO(verified_raw)) as z:
        C.need(len(z.namelist())==len(set(z.namelist()))==len(rows)+1 and
               set(z.namelist())==files|{"MANIFEST.json"} and z.testzip() is None,
               "all original members and complete CRC")
        C.need(z.read("MANIFEST.json")==manifest,"same manifest bytes")
        for row in rows:
            C.need(C.pin(z.read(row["path"]))=={k:row[k] for k in ("bytes","sha256")},
                   "full archived original member")
            C.need(stream_pin(root/row["path"],256*C.MiB)=={k:row[k] for k in ("bytes","sha256")},
                   "original file unchanged while archiving")
    for d in sorted(dirs,key=lambda x:len(Path(x).parts),reverse=True):C.fsync_dir(root/d)
    C.fsync_dir(root);C.fsync_dir(archive.parent)
    return {"archive":archive_pin,"members":len(rows)+1,"payloads":len(rows),"raw_bytes":total}

def tool_inventory(names,path):
    out={}
    for name in names:
        selected=shutil.which(name,path=path);C.need(selected is not None,"required command "+name)
        resolved=Path(selected).resolve(strict=True)
        C.need(os.access(resolved,os.X_OK),"actual executable")
        out[name]={"path":str(resolved),"selected_path":selected,**stream_pin(resolved,192*C.MiB)}
    return out

def verify_tools(rows):
    for name,row in rows.items():
        C.need(str(Path(row["selected_path"]).resolve(strict=True))==row["path"] and
               stream_pin(row["path"],192*C.MiB)=={k:row[k] for k in ("bytes","sha256")},
               "original tool before/after "+name)

def product_inventory(root):
    root=Path(root);files,dirs=C.namespace(root);C.need(len(files)<=50000,"full B3 product count")
    rows={};total=0
    for name in sorted(files):
        p=stream_pin(root/name,256*C.MiB);total+=p["bytes"]
        C.need(total<=4*C.GiB,"complete B3 product byte bound")
        rows[name]=p
    return {"files":rows,"directories":sorted(dirs),"bytes":total}

def verified_native_custody(archive, receipt_path, native, cap=256*C.MiB, raw_cap=None):
    """A pathname alone is never a completed archive receipt."""
    raw_cap=cap if raw_cap is None else raw_cap
    C.need(type(cap) is int and type(raw_cap) is int and 0<cap<=512*C.MiB and
           0<raw_cap<=512*C.MiB,"separate verified archive and raw caps")
    observation={"archive_present":archive.exists(),"receipt_present":receipt_path.exists(),
                 "verified":False}
    try:
        C.need(observation["archive_present"] and observation["receipt_present"],
               "complete archive and original custody receipt both required")
        receipt=C.strict(C.read(receipt_path,8*C.MiB))
        raw=C.read(archive,cap)
        C.need(C.pin(raw)==receipt["archive"],"same completed archive bytes")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names=z.namelist()
            C.need(len(names)==len(set(names))<=50001 and
                   sum(i.file_size for i in z.infolist())<=raw_cap,"bounded complete archive")
            m=C.strict(z.read("MANIFEST.json"));rows=m["files"]
            C.need(type(rows) is list and len(rows)<=50000,"complete manifest list")
            expected={r["path"] for r in rows}
            C.need(len(expected)==len(rows) and set(names)==expected|{"MANIFEST.json"} and
                   z.testzip() is None,"unique complete payloads and CRC")
            total=0
            for row in rows:
                C.relative(row["path"]);wanted={k:row[k] for k in ("bytes","sha256")}
                C.need(C.pin(z.read(row["path"]))==wanted,"original archived payload")
                C.need(stream_pin(native/row["path"],256*C.MiB)==wanted,
                       "current original native product equals archived payload")
                total+=row["bytes"]
            files,_=C.namespace(native)
            C.need(files==expected and total==m["bytes"]==receipt["raw_bytes"] and
                   receipt["members"]==len(names) and receipt["payloads"]==len(rows),
                   "complete original product namespace and receipt counts")
        observation.update(verified=True,receipt=receipt)
    except Exception as error:
        observation["error"]={"type":type(error).__name__,"message":str(error)}
    return observation

