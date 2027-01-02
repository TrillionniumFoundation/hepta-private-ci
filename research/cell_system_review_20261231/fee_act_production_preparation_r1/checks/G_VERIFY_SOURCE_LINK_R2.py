"""One bounded ordinary-filesystem regression; no Git/compiler/native dispatch."""
import ast
import copy
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
import zipfile

EXPECTED_NAMES=(
    "original_saved_tree_modes", "original_link_literal_git_object",
    "held_link_reads_literal_not_target", "complete_fixture_inventory_and_recheck",
    "snapshot_after_fix_label_only", "snapshot_after_fmt_label_only", "snapshot_after_locks_label_only",
    "both_saved_reader_link_guards", "compiler_fixture_without_link",
    "reject_wrong_inventory_revision", "reject_unknown_link_name", "reject_absolute_link_literal",
    "reject_parent_link_literal", "reject_changed_same_length_literal", "reject_extra_literal_byte",
    "reject_link_as_regular_file", "reject_missing_link", "reject_same_literal_new_inode",
    "reject_replacement_during_held_read", "reject_symlink_ancestor", "reject_symlink_source_root",
    "reject_ancestor_replacement_during_read", "reject_unknown_directory_link",
    "reject_untracked_regular_file", "reject_changed_regular_target", "reject_execution_mode_change",
    "reject_gitlink_tree_mode", "reject_nonblob_tree_kind", "reject_duplicate_tracked_row",
    "reject_missing_required_link_row", "reject_link_in_compiler_inventory",
    "reject_saved_literal_change", "reject_saved_identity_bool", "reject_final_link_identity_change",
    "reject_intermediate_link_identity_change", "reject_fifo_source_member",
    "ordinary_product_guard_still_rejects_link", "ordinary_tree_budget_still_rejects_link",
    "unchanged_regular_custody_function_bytes", "ordinary_file_pin_stays_exact",
)
CHECKS=0

def need(value,message):
    global CHECKS
    CHECKS+=1
    if not value:raise AssertionError(message)

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def read_exact(path,limit):
    st=path.lstat();need(stat.S_ISREG(st.st_mode) and st.st_size<=limit,"bounded frozen ordinary input")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    def key(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    with os.fdopen(fd,"rb") as f:
        need(key(os.fstat(f.fileno()))==key(st),"original input fd")
        raw=f.read(limit+1)
        need(len(raw)==st.st_size and key(os.fstat(f.fileno()))==key(st),"stable full input EOF")
    need(key(path.lstat())==key(st),"same input path after read")
    return raw

def save(path,value):
    raw=(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode()
    need(len(raw)<=16<<20,"bounded mechanical output")
    path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
    with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return pin(raw)

class OSProxy:
    def __init__(self,**overrides):self.overrides=overrides
    def __getattr__(self,name):return self.overrides.get(name,getattr(os,name))

def main(root,protocol_sha):
    start=time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU,(10,12))
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(32<<20,32<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.signal(signal.SIGXCPU,signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
    need(not ({signal.SIGALRM,signal.SIGXCPU}&signal.pthread_sigmask(signal.SIG_BLOCK,set())),"unblocked actual timers")
    signal.alarm(20)
    root=Path(root);need(root.is_absolute(),"explicit absolute mechanical root")
    protocol_raw=read_exact(root/"MECHANICAL_PROTOCOL_R2.json",1<<20)
    need(pin(protocol_raw)["sha256"]==protocol_sha,"frozen mechanical protocol")
    protocol=json.loads(protocol_raw)
    need(protocol["expected_case_names"]==list(EXPECTED_NAMES),"frozen exact forty-case sequence")
    for name,wanted in protocol["input_files"].items():
        need(pin(read_exact(root/name,16<<20))==wanted,"frozen input "+name)
    need({p.name for p in (root/"source").iterdir()}==
         {name.split("/",1)[1] for name in protocol["input_files"] if name.startswith("source/")},
         "complete exact control-module namespace before import")
    need(sys.version==protocol["runtime"]["python_version"] and
         os.uname().sysname==protocol["runtime"]["system"] and
         os.uname().machine==protocol["runtime"]["machine"],"actual frozen ordinary-filesystem runtime")
    need(str(Path(sys.executable).resolve())==protocol["runtime"]["python_path"] and
         pin(read_exact(Path(protocol["runtime"]["python_path"]),16<<20))==protocol["runtime"]["python_pin"],
         "original interpreter bytes")
    attempt=root/"attempt_r2";attempt.mkdir(exist_ok=False)
    save(attempt/"INTENT.json",{"protocol":pin(protocol_raw),"pid":os.getpid(),
         "mode":"ordinary-filesystem-and-saved-bytes-only","expected_cases":40,
         "Git_processes":0,"B3_Rust_native_model_calls":0,"retry":0})
    sys.path.insert(0,str(root/"source"))
    import custody as C
    import qualification_common as Q
    import preparation_common as P
    core=read_exact(root/"evidence/ORIGINAL_CORE.bin",1<<20)
    need(pin(core)==Q.CORE,"original Core bytes used as inert fixture only")
    LINK="codex-rs/vendor/bubblewrap/LICENSE"
    target=Path(LINK).with_name("COPYING").as_posix()
    literal=b"COPYING"
    rows=[];fixture_counter=0;control_stubs=[]

    def object_identity(st):
        return {k:getattr(st,"st_"+k) for k in
                ("dev","ino","mode","nlink","uid","gid","size","mtime_ns","ctime_ns")}

    def reference_row(source,name):
        path=source/name;st=path.lstat()
        if stat.S_ISLNK(st.st_mode):
            raw=os.readlink(os.fsencode(path))
            extra={"mode":"120000","literal_hex":raw.hex(),"symlink_identity":object_identity(st)}
        else:
            need(stat.S_ISREG(st.st_mode),"ordinary reference fixture member")
            raw=path.read_bytes();extra={"mode":"100755" if st.st_mode&0o111 else "100644"}
        return {"path":name,**extra,**pin(raw),
                "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}

    def fixture(compiler=False):
        nonlocal fixture_counter
        fixture_counter+=1
        directory=attempt/"fixtures"/("case_%02d"%fixture_counter);source=directory/"source"
        source.mkdir(parents=True,exist_ok=False)
        files={"app.txt":b"fixture application text; never executed\n",
               "hia/fee_aware_act.hepta":core}
        if not compiler:files[target]=b"independent ordinary license fixture\n"
        for name,raw in files.items():
            p=source/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
        os.chmod(source/"app.txt",0o755)
        if not compiler:(source/LINK).symlink_to(literal.decode())
        names=sorted(set(files)|({LINK} if not compiler else set()))
        member_rows=[reference_row(source,n) for n in names]
        inv={"revision":Q.OFFICIAL if compiler else Q.SOURCE_REVISION,
             "files":member_rows,"bytes":sum(x["bytes"] for x in member_rows)}
        return source,inv,directory

    def stub_inventory(source,inventory,listing=None,compiler=False):
        if listing is None:
            listing=b"".join((r["mode"]+" blob "+r["git_blob"]+"\t"+r["path"]).encode()+b"\0"
                             for r in inventory["files"])
        original=Q.control;calls=[]
        def stub(argv,directory,label,seconds=30,cap=4*C.MiB,env=None):
            words=[str(v) for v in argv];calls.append({"words":words[3:],"cap":cap})
            need(words[:3]==["MECHANICAL_GIT_STUB_NOT_EXECUTED","-C",str(source)],"explicit inert Git stub")
            if words[3:]==["rev-parse","HEAD"]:return (inventory["revision"]+"\n").encode(),b""
            if words[3:]==["ls-tree","-r","-z",inventory["revision"]]:
                need(cap==16*C.MiB,"original source-list cap unchanged");return listing,b""
            if words[3:]==["status","--porcelain","--untracked-files=all"]:return b"",b""
            raise AssertionError("unexpected control call")
        Q.control=stub
        try:return Q.tracked_inventory(source,inventory["revision"],source.parent,
                    "compiler_base" if compiler else "source_base","MECHANICAL_GIT_STUB_NOT_EXECUTED",{})
        finally:Q.control=original;control_stubs.append(calls)

    def saved_records(inv):
        return {"SOURCE_BASE_INVENTORY.json":copy.deepcopy(inv),"SOURCE_FINAL_INVENTORY.json":copy.deepcopy(inv),
                "preparation/FINAL_SOURCE_INVENTORY.json":copy.deepcopy(inv),
                **{"preparation/"+label+".inventory.json":{"base_revision":inv["revision"],
                   "files":copy.deepcopy(inv["files"])} for label in ("after_fix","after_fmt","after_locks")}}

    def run_saved_guards(records):
        # Execute only the exact newly added saved-link AST statements. The
        # complete readers, compiler, native paths and their main() never run.
        source=(root/"source/read_preparation.py").read_text();tree=ast.parse(source)
        function=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="main")
        assignment=[n for n in ast.walk(function) if isinstance(n,ast.Assign) and
                    any(isinstance(t,ast.Name) and t.id=="base_links" for t in n.targets)]
        messages={"same complete original source symlink before overlay and after preparation",
                  "every intermediate source revision retains the original link object"}
        calls={n.value.args[-1].value:n for n in ast.walk(function) if isinstance(n,ast.Expr)
               and isinstance(n.value,ast.Call) and n.value.args and isinstance(n.value.args[-1],ast.Constant)
               and n.value.args[-1].value in messages}
        need(len(assignment)==1 and set(calls)==messages,"exact in-job saved-link guard AST")
        env={"Q":Q,"C":C,"base":records["SOURCE_BASE_INVENTORY.json"],
             "initial":records["SOURCE_FINAL_INVENTORY.json"],"final":records["preparation/FINAL_SOURCE_INVENTORY.json"]}
        exec(compile(ast.Module(body=assignment+[calls["same complete original source symlink before overlay and after preparation"]],type_ignores=[]),"<frozen-read-preparation-link-guards>","exec"),env)
        node=calls["every intermediate source revision retains the original link object"]
        for label in ("after_fix","after_fmt","after_locks"):
            env["revision"]=records["preparation/"+label+".inventory.json"]
            env["rows"]=env["revision"]["files"]
            exec(compile(ast.Module(body=[node],type_ignores=[]),"<frozen-read-preparation-intermediate-link-guard>","exec"),env)
        tree=ast.parse((root/"source/verify_download.py").read_text())
        function=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="verify_preparation_archive")
        assignment=[n for n in function.body if isinstance(n,ast.Assign) and
                    any(isinstance(t,ast.Name) and t.id=="base_links" for t in n.targets)]
        call=[n for n in function.body if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call)
              and n.value.args and isinstance(n.value.args[-1],ast.Constant) and
              n.value.args[-1].value=="saved source link literal and identity retained from original checkout"]
        loop=[n for n in function.body if isinstance(n,ast.For) and isinstance(n.target,ast.Name)
              and n.target.id=="label"]
        need(len(assignment)==len(call)==len(loop)==1,"exact external saved-link guard AST")
        env={"Q":Q,"C":C,"j":lambda n:records[n],"initial":records["SOURCE_FINAL_INVENTORY.json"],
             "final":records["preparation/FINAL_SOURCE_INVENTORY.json"]}
        exec(compile(ast.Module(body=assignment+call+loop,type_ignores=[]),"<frozen-external-saved-link-guards>","exec"),env)
        return {"in_job_and_external_guards":True,"full_readers_run":False}

    def run_case(name,fn,exception=None,message=None):
        need(name==EXPECTED_NAMES[len(rows)],"exact case ordinal")
        fds_before=set(os.listdir("/proc/self/fd"));began=time.monotonic()
        result={"ordinal":len(rows),"name":name,"expected":"reject" if exception else "accept"}
        try:
            value=fn()
            need(exception is None,"expected rejection did not occur: "+name)
            result["observed"]="accept";result["value"]=value
        except BaseException as error:
            if exception is None or not isinstance(error,exception):raise
            need(message is None or message in str(error),"specific rejection reason: "+name)
            result.update(observed="reject",error_type=type(error).__name__,
                          error=str(error).replace(str(root),"<mechanical-root>"))
        need(set(os.listdir("/proc/self/fd"))==fds_before,"all original mechanical descriptors closed")
        result.update(passed=True,elapsed_seconds=time.monotonic()-began)
        rows.append(result);save(attempt/"cases"/("%02d.json"%result["ordinal"]),result)

    def original_tree():
        raw=read_exact(root/"evidence/ORIGINAL_SOURCE_BASE_TREE.bin",16<<20)
        modes={};names=set();links=[]
        for part in raw.split(b"\0"):
            if not part:continue
            meta,name=part.split(b"\t",1);mode,kind,blob=meta.decode().split();name=name.decode()
            need(name not in names,"unique original saved path");names.add(name)
            modes[mode]=modes.get(mode,0)+1
            need(kind=="blob" and len(blob)==40,"actual original saved blob entry")
            if mode not in ("100644","100755"):links.append({"path":name,"mode":mode,"git_blob":blob})
        need(modes=={"100644":58102,"100755":104,"120000":1} and len(names)==58207,"original full tree mode count")
        need(links==[{"path":LINK,"mode":"120000","git_blob":Q.SOURCE_SYMLINKS[LINK]["git_blob"]}],"only original Git symlink")
        return {"entries":len(names),"modes":modes,"gitlinks":0}

    def original_literal():
        raw=read_exact(root/"evidence/ORIGINAL_LINK_LITERAL.bin",4096)
        need(raw==literal and {**pin(raw),"git_blob":hashlib.sha1(b"blob 7\0"+raw).hexdigest(),
              "literal_hex":raw.hex()}==Q.SOURCE_SYMLINKS[LINK],"independent original literal hash")
        return {"literal_hex":raw.hex(),"bytes":len(raw)}

    def held_literal():
        source,inv,_=fixture();opened=[];original=Q.os
        def traced_open(path,flags,*a,**kw):
            opened.append({"path":os.fsdecode(path),"flags":flags});return os.open(path,flags,*a,**kw)
        Q.os=OSProxy(open=traced_open)
        try:actual=Q.source_symlink_pin(source,LINK)
        finally:Q.os=original
        expected=next(x for x in inv["files"] if x["path"]==LINK)
        need({"path":LINK,**actual}==expected,"held read exact independent lstat/literal reference")
        need(all(x["flags"]&os.O_NOFOLLOW and x["flags"]&os.O_PATH for x in opened),"every open is O_PATH NOFOLLOW")
        need(all(x["path"]!="COPYING" for x in opened),"target never opened")
        return {"literal_hex":actual["literal_hex"],"all_opens_nofollow":True,"target_opened":False,
                "original_link_identity":actual["symlink_identity"]}

    def full_fixture():
        source,inv,_=fixture();actual=stub_inventory(source,inv)
        need(actual==inv,"new complete fixture inventory equals independent reference")
        review=Q.recheck_inventory(source,actual)
        need(P.source_names(source)=={x["path"] for x in inv["files"]},"preparation source namespace")
        return review

    def snapshot(label):
        source,inv,directory=fixture();revision=P.capture_revision(source,inv,{},
          {"allowed_paths":[],"files":{}},directory/"observations",label,start+19)
        need(revision["files"]==inv["files"] and revision["changes"]==[],"complete snapshot preserves original link")
        return {"label_only_no_formatter":label,"source_files":len(inv["files"]),"changes":0}

    def compiler_ok():
        source,inv,_=fixture(True);actual=stub_inventory(source,inv,compiler=True)
        need(actual==inv,"ordinary compiler fixture unchanged");return Q.recheck_inventory(source,inv)

    def link_mutation(kind):
        source,inv,_=fixture();path=source/LINK
        if kind=="unknown":
            (source/"extra-link").symlink_to("COPYING");return Q.source_member_pin(source,"extra-link")
        if kind in ("absolute","parent","case","extra"):
            path.unlink();path.symlink_to({"absolute":"/COPYING","parent":"../COPYING","case":"copying","extra":"COPYING\n"}[kind])
            return Q.source_symlink_pin(source,LINK)
        if kind=="regular":path.unlink();path.write_bytes(literal)
        elif kind=="missing":path.unlink()
        elif kind=="new_inode":
            fd=os.open(path,os.O_PATH|os.O_NOFOLLOW)
            try:path.unlink();path.symlink_to("COPYING");return Q.recheck_inventory(source,inv)
            finally:os.close(fd)
        elif kind=="fifo":path.unlink();os.mkfifo(path)
        return Q.recheck_inventory(source,inv)

    def during_read(ancestor=False):
        source,inv,_=fixture();path=source/LINK;old=Q.os;called=[]
        def replace(path_arg,*a,**kw):
            raw=os.readlink(path_arg,*a,**kw);called.append(True)
            if ancestor:
                parent=path.parent;parent.rename(parent.with_name("old-held-bubblewrap"))
                parent.mkdir();path.symlink_to("COPYING")
            else:path.unlink();path.symlink_to("COPYING")
            return raw
        Q.os=OSProxy(readlink=replace)
        try:return Q.source_symlink_pin(source,LINK)
        finally:Q.os=old;need(len(called)==1,"single controlled real mutation during held read")

    def ancestor_link(root_alias=False):
        source,inv,directory=fixture()
        if root_alias:
            alias=directory/"root-link";alias.symlink_to(source,target_is_directory=True)
            return Q.source_symlink_pin(alias,LINK)
        parent=(source/LINK).parent;held=parent.with_name("retained-original")
        parent.rename(held);parent.symlink_to(held.name,target_is_directory=True)
        return Q.source_symlink_pin(source,LINK)

    def namespace_change(kind):
        source,inv,_=fixture()
        if kind=="dirlink":(source/"directory-link").symlink_to("hia",target_is_directory=True)
        elif kind=="extra":(source/"untracked.txt").write_bytes(b"extra\n")
        elif kind=="target":(source/target).write_bytes(b"changed independent target\n")
        elif kind=="mode":os.chmod(source/"app.txt",0o644)
        return Q.recheck_inventory(source,inv)

    def bad_listing(kind):
        source,inv,_=fixture();data=b"".join((r["mode"]+" blob "+r["git_blob"]+"\t"+r["path"]).encode()+b"\0" for r in inv["files"])
        if kind=="gitlink":data=b"160000 commit "+b"0"*40+b"\tsubmodule\0"
        elif kind=="tree":data=b"040000 tree "+b"0"*40+b"\tdirectory\0"
        elif kind=="duplicate":data+=data.split(b"\0")[0]+b"\0"
        return stub_inventory(source,inv,data)

    def bad_saved(kind):
        _,inv,_=fixture();records=saved_records(inv)
        if kind=="revision":inv["revision"]="0"*40;return Q.source_link_rows(inv)
        if kind=="missing":inv["files"]=[r for r in inv["files"] if r["path"]!=LINK];return Q.source_link_rows(inv)
        if kind=="compiler":inv["revision"]=Q.OFFICIAL;return Q.source_link_rows(inv)
        row=next(r for r in inv["files"] if r["path"]==LINK)
        if kind=="literal":row["literal_hex"]="00";return Q.source_link_rows(inv)
        if kind=="bool":row["symlink_identity"]["ino"]=True;return Q.source_link_rows(inv)
        name="preparation/FINAL_SOURCE_INVENTORY.json" if kind=="final" else "preparation/after_fmt.inventory.json"
        changed=next(r for r in records[name]["files"] if r["path"]==LINK)
        changed["symlink_identity"]["ino"]+=1
        return run_saved_guards(records)

    def unchanged_functions():
        counts={}
        for file,names in (("qualification_common.py",("stream_pin","tree_size","seal_tree","product_inventory","verified_native_custody")),
                           ("custody.py",("read","namespace","run_control","signature"))):
            def functions(path):
                raw=path.read_text();lines=raw.splitlines(True)
                return {n.name:"".join(lines[n.lineno-1:n.end_lineno]) for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef)}
            old=functions(root/"base"/file);new=functions(root/"source"/file)
            need(all(old[n]==new[n] for n in names),"unchanged complete ordinary custody function bytes")
            counts[file]=len(names)
        return counts

    try:
        run_case(EXPECTED_NAMES[0],original_tree)
        run_case(EXPECTED_NAMES[1],original_literal)
        run_case(EXPECTED_NAMES[2],held_literal)
        run_case(EXPECTED_NAMES[3],full_fixture)
        for ordinal,label in ((4,"after_fix"),(5,"after_fmt"),(6,"after_locks")):
            run_case(EXPECTED_NAMES[ordinal],lambda label=label:snapshot(label))
        run_case(EXPECTED_NAMES[7],lambda:run_saved_guards(saved_records(fixture()[1])))
        run_case(EXPECTED_NAMES[8],compiler_ok)
        run_case(EXPECTED_NAMES[9],lambda:bad_saved("revision"),ValueError,"fixed source/compiler")
        run_case(EXPECTED_NAMES[10],lambda:link_mutation("unknown"),ValueError,"explicit original")
        for ordinal,kind in ((11,"absolute"),(12,"parent"),(13,"case"),(14,"extra")):
            run_case(EXPECTED_NAMES[ordinal],lambda kind=kind:link_mutation(kind),ValueError,"exact original Git symlink literal")
        run_case(EXPECTED_NAMES[15],lambda:link_mutation("regular"),ValueError,"tracked source mode")
        run_case(EXPECTED_NAMES[16],lambda:link_mutation("missing"),FileNotFoundError)
        run_case(EXPECTED_NAMES[17],lambda:link_mutation("new_inode"),ValueError,"tracked source mode")
        run_case(EXPECTED_NAMES[18],during_read,ValueError,"stable held and named symlink")
        run_case(EXPECTED_NAMES[19],ancestor_link,ValueError,"ordinary source-link ancestor")
        run_case(EXPECTED_NAMES[20],lambda:ancestor_link(True),ValueError,"ordinary source-link ancestor")
        run_case(EXPECTED_NAMES[21],lambda:during_read(True),ValueError,"connected original source-link ancestors")
        for ordinal,kind,message in ((22,"dirlink","ordinary source directory"),(23,"extra","complete unchanged source namespace"),
                                    (24,"target","tracked source mode"),(25,"mode","tracked source mode")):
            run_case(EXPECTED_NAMES[ordinal],lambda kind=kind:namespace_change(kind),ValueError,message)
        run_case(EXPECTED_NAMES[26],lambda:bad_listing("gitlink"),ValueError,"complete tracked blobs")
        run_case(EXPECTED_NAMES[27],lambda:bad_listing("tree"),ValueError,"complete tracked blobs")
        run_case(EXPECTED_NAMES[28],lambda:bad_listing("duplicate"),ValueError,"unique full tracked inventory")
        for ordinal,kind,message in ((29,"missing","exact one source symlink"),(30,"compiler","exact one source symlink"),
                                    (31,"literal","complete saved source-link literal"),(32,"bool","complete original nofollow"),
                                    (33,"final","same complete original source symlink"),(34,"intermediate","every intermediate source revision")):
            run_case(EXPECTED_NAMES[ordinal],lambda kind=kind:bad_saved(kind),ValueError,message)
        run_case(EXPECTED_NAMES[35],lambda:link_mutation("fifo"),ValueError,"ordinary tracked source")
        run_case(EXPECTED_NAMES[36],lambda:Q.product_inventory(fixture()[0]),ValueError,"nonordinary file")
        run_case(EXPECTED_NAMES[37],lambda:Q.tree_size(fixture()[0],16<<20),ValueError,"ordinary budget file")
        run_case(EXPECTED_NAMES[38],unchanged_functions)
        def ordinary_pin():
            source,_,_=fixture(True);raw=(source/"app.txt").read_bytes()
            got=Q.stream_pin(source/"app.txt",1<<20,True)
            need(got=={**pin(raw),"git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()},"ordinary original full bytes")
            return got
        run_case(EXPECTED_NAMES[39],ordinary_pin)
        need([r["name"] for r in rows]==list(EXPECTED_NAMES) and len(rows)==40,"all frozen cases exactly once")
        for name,wanted in protocol["input_files"].items():
            need(pin(read_exact(root/name,16<<20))==wanted,"original input after mechanical work "+name)
        result={"schema":"hepta.act-preparation.source-link.mechanical-result.r2","status":"passed",
                "cases":rows,"passed_cases":len(rows),"explicit_checks":CHECKS,"fixture_count":fixture_counter,
                "control_stubs":control_stubs,"actual_Git_processes":0,"actual_services_or_cgroups":0,
                "B3_Rust_native_model_calls":0,"original_failed_run_repeated":False,
                "scope":"saved original tree plus ordinary filesystem and explicit injected control stubs",
                "reader_AST_scope":"only exact added link-guard statements, not complete saved readers",
                "elapsed_seconds":time.monotonic()-start}
        result_pin=save(attempt/"RESULT_R2.json",result)
        need(time.monotonic()-start<19,"bounded final mechanical wall")
        files={"RESULT_R2.json":result_pin}
        for p in sorted((attempt/"cases").iterdir()):files[p.relative_to(attempt).as_posix()]=pin(read_exact(p,1<<20))
        closed=save(attempt/"CLOSED_R2.json",{"schema":"hepta.act-source-link.mechanical-closure.r2",
                    "files":files,"case_count":40,"protocol":pin(protocol_raw),"candidate_calls":0})
        for directory in (attempt/"cases",attempt):
            fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
            try:os.fsync(fd)
            finally:os.close(fd)
        need(time.monotonic()-start<20,"post-fsync complete mechanical wall")
        print(json.dumps({"status":"passed","cases":40,"result":result_pin,"closed":closed,
                          "official_Rust_native_calls":0},sort_keys=True),flush=True)
    except BaseException as error:
        save(attempt/"FAILURE_R2.json",{"status":"failed","completed_cases":rows,"checks":CHECKS,
             "error_type":type(error).__name__,"error":str(error),"traceback":traceback.format_exc(),
             "elapsed_seconds":time.monotonic()-start,"official_Rust_native_calls":0})
        raise

if __name__=="__main__":
    if len(sys.argv)!=3:raise ValueError("frozen root and protocol SHA required")
    main(sys.argv[1],sys.argv[2])
