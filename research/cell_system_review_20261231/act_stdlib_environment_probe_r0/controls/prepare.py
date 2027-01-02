"""One bound source preparation; official compiler and numerical imports stay zero."""
import os
from pathlib import Path
import platform
import shutil
import stat
import sys
import sysconfig
import time
import custody as C
import qualification_common as Q
import panel_codec as P

TOOLS=("python3","git","just","cargo","cargo-nextest","rustc","ld","ar","nm","objcopy",
       "cc","dotslash","bazel","systemd-run","systemctl","sudo","env")

def work_for(a,binding):
    temporary=Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    C.need(temporary.is_absolute() and stat.S_ISDIR(temporary.lstat().st_mode),"real runner temporary root")
    return temporary/(binding["work_prefix"]+"-"+a["run_id"]+"-1")

def preflight(capsule,msha):
    capsule,manifest,binding,protocol=Q.load_capsule(capsule,msha)
    authority=Q.actions(binding);work=work_for(authority,binding)
    work.mkdir(mode=0o700) # create-only, including every failure: no same-run retry.
    evidence=work/"evidence"; evidence.mkdir(mode=0o700)
    for p in ("control/commands","stages","prepared","products"):(evidence/p).mkdir(parents=True,mode=0o700)
    for p in ("resources/bin","resources/tools","resources/tmp","cargo","target","native","resources/bazel-cache"):
        (work/p).mkdir(parents=True,mode=0o700)
    source=Path(sys.argv[4]).resolve(strict=True);official=Path(sys.argv[5]).resolve(strict=True)
    workspace=Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True)
    C.need(source==workspace/"source" and official==workspace/"compiler" and
           source!=official and source not in work.parents and work not in source.parents,"exact separate owned checkouts")
    C.save(evidence/"ORIGINAL_INTENT.json",{"actions":authority,"binding":binding,"protocol":protocol,
        "capsule":C.pin(C.read(capsule/"CAPSULE_MANIFEST.json",2*C.MiB)),"retry":0})
    env={"PATH":os.environ["PATH"],"HOME":os.environ["HOME"],"LANG":"C.UTF-8","LC_ALL":"C.UTF-8",
         "GIT_OPTIONAL_LOCKS":"0","PYTHONDONTWRITEBYTECODE":"1"}
    git=shutil.which("git",path=env["PATH"]);C.need(git is not None,"existing Git")
    parent,_=Q.control([git,"-C",capsule,"rev-parse","HEAD^"],evidence,"control_parent",cwd=capsule,env=env)
    head,_=Q.control([git,"-C",capsule,"rev-parse","HEAD"],evidence,"control_head",cwd=capsule,env=env)
    C.need(head.decode().strip()==authority["sha"] and parent.decode().strip()==binding["trigger_parent_commit"],
           "exact reviewed trigger and its parent")
    message,_=Q.control([git,"-C",capsule,"show","-s","--format=%B","HEAD"],evidence,"control_message",env=env)
    C.need(message.decode().count(binding["sole_marker"])==1,"sole reviewed marker")
    changed,_=Q.control([git,"-C",capsule,"diff","--name-only","-z","HEAD^","HEAD"],evidence,"control_changed",env=env)
    C.need(sorted(x.decode() for x in changed.split(b"\0") if x)==sorted(binding["trigger_changed_paths"]),
           "exact root-reviewed commit paths; no active production promotion implied")
    C.need(shutil.disk_usage(work).free>=60*C.GiB,"original 60GiB cold-capacity floor")
    source_inventory=Q.tracked_inventory(source,binding["production_parent_commit"],evidence,"source_base",git,env)
    compiler_inventory=Q.tracked_inventory(official,Q.OFFICIAL,evidence,"compiler_base",git,env)
    C.need(len(compiler_inventory["files"])==3546,"complete dc7 toolchain, not hosted250 projection")
    C.save(evidence/"SOURCE_BASE_INVENTORY.json",source_inventory,16*C.MiB)
    C.save(evidence/"COMPILER_INVENTORY.json",compiler_inventory,16*C.MiB)
    tree,_=Q.control([git,"-C",source,"rev-parse","HEAD^{tree}"],evidence,"source_tree",env=env)
    C.need(tree.decode().strip()==binding["production_parent_tree"],"exact reviewed production parent tree")
    raw=C.read(capsule/"inputs/SOURCE_OVERLAY.json",4*C.MiB)
    C.need(C.pin(raw)["sha256"]==binding["source_overlay_inventory_sha256"],"reviewed final merged overlay")
    overlay=C.strict(raw)
    C.need(overlay["base_commit"]==binding["production_parent_commit"] and len(overlay["files"])==protocol["candidate_source_files"]==23,
           "canonical23 candidate rebased to this exact production parent")
    rows=Q.unique_source_rows(overlay["files"],protocol["candidate_source_files"])
    import source_rebase
    source_rebase.audit(source,capsule,binding,overlay,source_inventory,evidence)
    wanted={r["path"]:dict(r) for r in source_inventory["files"]}
    for row in rows:
        name=C.relative(row["path"]);path=source/name;new=row["content"].encode()
        C.need(C.pin(new)=={k:row[k] for k in ("bytes","sha256")},"frozen overlay content")
        C.need(Q.stream_pin(path,16*C.MiB,True)=={k:row["before"][k] for k in
               ("bytes","sha256","git_blob")} if row["before"] is not None else not path.exists(),
               "exact original before-image; no concurrent lib/registry loss")
        if row["before"] is None:C.write_new(path,new,16*C.MiB)
        else:
            temporary=path.with_name(path.name+".act-qualification-new")
            C.write_new(temporary,new,16*C.MiB);os.replace(temporary,path);C.fsync_dir(path.parent)
        os.chmod(path,int(row["mode"],8)&0o777)
        actual=Q.stream_pin(path,16*C.MiB,True)
        C.need(actual=={k:row[k] for k in ("bytes","sha256","git_blob")},"complete overlay identity")
        wanted[str(name)]={"path":str(name),"mode":row["mode"],**actual}
    C.need(Q.stream_pin(source/"hia/fee_aware_act.hepta",C.MiB)==Q.CORE,"exact qualified Core unchanged")
    lock=C.strict(C.read(source/"hia/toolchain.json",2*C.MiB))
    roles=C.strict(C.read(source/"hia/joint_module_roles.json",2*C.MiB))
    C.need(len(roles["modules"])==len({r["module"] for r in roles["modules"]})==194,
           "complete distinct 194 production roles")
    C.need(len(lock["modules"])==len(set(lock["modules"]))==194 and
           lock["borrowed_buffer_capacity"]==1048576,"194 modules and production 1MiB common extent")
    C.need(C.pin(C.read(source/"hia/toolchain.json",2*C.MiB))==binding["toolchain_lock"] and
           C.pin(C.read(source/"hia/joint_module_roles.json",2*C.MiB))==binding["module_roles"],
           "exact final roles and lock, not a dynamic count")
    harness={"harness/fee_act_raw_r0.rs":"codex-rs/utils/hia-native/examples/fee_act_raw_r0.rs",
             "harness/fee_act_typed_r0.rs":"codex-rs/hepta-neuron/examples/fee_act_typed_r0.rs"}
    overlays={}
    for origin,target in harness.items():
        raw=C.read(capsule/origin,C.MiB);C.write_new(source/target,raw,C.MiB);overlays[target]=C.pin(raw)
    final={"revision":source_inventory["revision"],"files":sorted(wanted.values(),key=lambda x:x["path"]),
           "bytes":sum(r["bytes"] for r in wanted.values()),"candidate_overlay":C.pin(C.read(capsule/"inputs/SOURCE_OVERLAY.json",4*C.MiB))}
    Q.recheck_inventory(source,final,overlays);Q.recheck_inventory(official,compiler_inventory)
    C.save(evidence/"SOURCE_FINAL_INVENTORY.json",final,16*C.MiB)
    C.save(evidence/"HARNESS_OVERLAYS.json",overlays)
    for name in ("MATHEMATICAL_EXPECTATIONS_R2.zip","captured_examples.json","model.bin",
                 "native_seed.bin","native_t1.bin","native_t64.bin"):
        C.write_new(evidence/"prepared"/name,C.read(capsule/"inputs"/name,16*C.MiB),16*C.MiB)
    P.prepare(C.read(capsule/"inputs/MATHEMATICAL_EXPECTATIONS_R2.zip",C.MiB),evidence/"prepared")
    C.save(evidence/"PREPARED_INPUT_SNAPSHOT.json",Q.product_inventory(evidence/"prepared"),8*C.MiB)
    values={"ACT_WORK":str(work),"ACT_SOURCE":str(source),"ACT_COMPILER":str(official),
        "ACT_EVIDENCE":str(evidence),"ACT_CAPSULE":str(capsule),"ACT_MANIFEST_SHA":msha,
        "ACT_RESOURCE":str(work/"resources"),"CARGO_HOME":str(work/"cargo"),
        "ACT_BAZEL_REAL":str(work/"resources/tools/bazel-real"),
        "BAZEL_OUTPUT_USER_ROOT":str(work/"resources/bazel-cache/output"),
        "BAZEL_REPO_CONTENTS_CACHE":str(work/"resources/bazel-cache/contents"),
        "BAZEL_REPOSITORY_CACHE":str(work/"resources/bazel-cache/repositories"),
        "BAZEL_DISK_CACHE":str(work/"resources/bazel-cache/disk"),
        "CARGO_TARGET_DIR":str(work/"target"),"CODEX_HIA_NATIVE_LIB_DIR":str(work/("native/current"
            if protocol["operation_mode"]=="preparation-only" else "native")),
        "CODEX_HIA_TOOLCHAIN_JSON":str(source/"hia/toolchain.json"),"DOTSLASH_CACHE":str(work/"resources/dotslash-cache"),
        "TMPDIR":str(work/"resources/tmp"),"TMP":str(work/"resources/tmp"),"TEMP":str(work/"resources/tmp"),
        "CARGO_BUILD_JOBS":"2","CARGO_NET_RETRY":"0","CARGO_HTTP_TIMEOUT":"60",
        "CARGO_PROFILE_DEV_DEBUG":"0","CARGO_PROFILE_TEST_DEBUG":"0","CARGO_INCREMENTAL":"0",
        "PYTHONDONTWRITEBYTECODE":"1","PYTHONNOUSERSITE":"1","RUSTUP_TOOLCHAIN":"1.96.0",
        "GIT_OPTIONAL_LOCKS":"0","NEXTEST_PROFILE":"local"}
    C.save(evidence/"PREPARATION_VALUES.private.json",values)
    with open(os.environ["GITHUB_ENV"],"a",encoding="utf-8") as out:
        for key,value in values.items():
            C.need("\n" not in value,"single-line Actions environment");out.write(key+"="+value+"\n")
        out.flush();os.fsync(out.fileno())
    C.save(evidence/"PREPARATION_RESULT.json",{"status":"source_prepared","candidate_calls":0,
        "official_functions":0,"source_files":len(final["files"]),"compiler_files":3546,
        "qualification_only_harnesses":overlays,"module_count":194,"platform_count":2})

def environment(capsule,msha):
    capsule,_,binding,protocol=Q.load_capsule(capsule,msha);a=Q.actions(binding)
    work=work_for(a,binding);e=work/"evidence"
    values=C.strict(C.read(e/"PREPARATION_VALUES.private.json"))
    C.need(all(os.environ.get(k)==v for k,v in values.items()),"original prepared environment")
    path=str(Path(values["CARGO_HOME"])/"bin")+os.pathsep+str(work/"resources/bin")+os.pathsep+os.environ["PATH"]
    environment={k:os.environ[k] for k in ("HOME","RUSTUP_HOME","RUSTY_V8_ARCHIVE","RUSTY_V8_SRC_BINDING_PATH") if k in os.environ}
    environment.update(values);environment.update(PATH=path,CARGO_NET_OFFLINE="true",LANG="C.UTF-8",LC_ALL="C.UTF-8",RUST_BACKTRACE="1",RUST_MIN_STACK="8388608")
    tools=Q.tool_inventory(TOOLS,path)
    C.need(str(Path(sys.executable).resolve(strict=True))==tools["python3"]["path"],"same observed Python executable")
    for k in ("RUSTY_V8_ARCHIVE","RUSTY_V8_SRC_BINDING_PATH"):
        C.need(k in environment,"original checked V8 pair")
    observations={"schema":"fee-act.production.environment.r0","actions":a,"environment":environment,
        "tools":tools,"python_version":sys.version,"platform":platform.platform(),"machine":platform.machine(),
        "byteorder":sys.byteorder,"affinity":sorted(os.sched_getaffinity(0)),
        "V8":{k:{"path":environment[k],**Q.stream_pin(environment[k],256*C.MiB)}
               for k in ("RUSTY_V8_ARCHIVE","RUSTY_V8_SRC_BINDING_PATH")},"stdlib":[],"official_calls":0,"native_calls":0}
    roots=sorted({str(Path(sysconfig.get_path("stdlib")).resolve()),str(Path(sysconfig.get_path("platstdlib")).resolve())})
    observations["stdlib_roots"]=roots
    C.save(e/"ENVIRONMENT_PARTIAL.private.json",observations,4*C.MiB)
    observations["stdlib"]=stdlib_inventory(roots,e,"initial_freeze")
    real=work/"resources/tools/bazel-real"
    observations["Bazel_real"]={"path":str(real),**Q.stream_pin(real,192*C.MiB)}
    C.need(observations["Bazel_real"]["bytes"]==65942537 and observations["Bazel_real"]["sha256"]==
           "7668a95db1250f12c40407251e4e203b4ec8bf39bc495d2f485b2d8c99048694","fixed real Bazel behind wrapper")
    for name,argv,token in (("rustc",["-vV"],"release: 1.96.0"),("just",["--version"],"just 1.58.0"),
         ("cargo-nextest",["--version"],"cargo-nextest 0.9.143")):
        out,_=Q.control([tools[name]["selected_path"],*argv],e,"version_"+name.replace("-","_"),env=environment)
        C.need(token in out.decode(),"fixed command version "+name)
    C.need(platform.system()=="Linux" and platform.machine()=="x86_64" and sys.byteorder=="little" and
           len(observations["affinity"])>=2,"actual native platform")
    C.save(e/"FROZEN_ENVIRONMENT.private.json",observations,4*C.MiB)
    C.save(e/"ENVIRONMENT_RESULT.json",{"status":"prepared","environment":C.pin(C.read(e/"FROZEN_ENVIRONMENT.private.json",4*C.MiB)),
        "candidate_calls":0,"official_calls":0,"native_calls":0})

def stdlib_failure(evidence,phase,roots,unique,total,detail):
    """Save only complete pinned prefix rows; never fabricate an unpinned entry."""
    prefix=[{"path":p,**unique[p]} for p in sorted(unique)]
    C.save(Path(evidence)/"STDLIB_INVENTORY_FAILURE.private.json",{
        "schema":"fee-act.production.stdlib-inventory-failure.r0",
        "phase":phase,"qualification_accepted":False,"roots":list(roots),
        "limits":{"files":4096,"aggregate_bytes":192*C.MiB,
                  "ordinary_files_only":True,"follow_links":False},
        "used_bytes":total,"remaining_bytes":192*C.MiB-total,
        "complete_prefix_count":len(prefix),"complete_prefix":prefix,
        "trigger":detail,"diagnostic_itself":{"candidate_calls":0,"official_calls":0,"native_calls":0},
        "caller_prior_execution_counts_not_inferred":True})
    C.fsync_dir(Path(evidence))

def stdlib_lstat_record(st):
    value=Q.source_object_identity(st)
    value["file_type"]=( "regular" if stat.S_ISREG(st.st_mode) else
        "directory" if stat.S_ISDIR(st.st_mode) else
        "symlink" if stat.S_ISLNK(st.st_mode) else
        "fifo" if stat.S_ISFIFO(st.st_mode) else
        "socket" if stat.S_ISSOCK(st.st_mode) else
        "character_device" if stat.S_ISCHR(st.st_mode) else
        "block_device" if stat.S_ISBLK(st.st_mode) else "other")
    return value

def stdlib_inventory(roots,evidence,phase):
    unique={};total=0
    def reject(code,path,message,st=None,error=None):
        stdlib_failure(evidence,phase,roots,unique,total,{
            "error_code":code,"path":str(path),"original_message":message,
            "lstat_before":None if st is None else stdlib_lstat_record(st),
            "exception":None if error is None else {"type":type(error).__name__,
                "message":str(error),"errno":getattr(error,"errno",None)}})
        C.need(False,message)
    def inspect(path,code):
        try:return path.lstat()
        except OSError as error:
            reject(code,path,"stdlib lstat failed",error=error)
    def walk_error(error):
        reject("DIRECTORY_ENUMERATION_ERROR",error.filename,
               "complete stdlib directory enumeration failed",error=error)
    def pin_failure(detail):
        stdlib_failure(evidence,phase,roots,unique,total,detail)
    for root_name in roots:
        root=Path(root_name)
        if not root.is_absolute():reject("ROOT_NOT_ABSOLUTE",root,"frozen stdlib root")
        st=inspect(root,"ROOT_LSTAT_ERROR")
        if not stat.S_ISDIR(st.st_mode):reject("ROOT_NOT_DIRECTORY",root,"frozen stdlib root",st)
        for here,ds,fs in os.walk(root,followlinks=False,onerror=walk_error):
            ds[:]=[d for d in ds if d not in ("site-packages","dist-packages","__pycache__")]
            for name in ds:
                directory=Path(here)/name;st=inspect(directory,"DIRECTORY_LSTAT_ERROR")
                if not stat.S_ISDIR(st.st_mode):
                    reject("DIRECTORY_NOT_ORDINARY",directory,"ordinary stdlib directory",st)
            for name in fs:
                p=Path(here)/name
                if p.suffix in (".pyc",".pyo"):continue
                if str(p) in unique:continue
                if len(unique)>=4096:
                    try:st=p.lstat();error=None
                    except OSError as error_value:st=None;error=error_value
                    reject("STDLIB_COUNT_EXCEEDED",p,"complete stdlib count bound",st,error)
                value=Q.stream_pin(p,192*C.MiB-total,on_failure=pin_failure)
                total+=value["bytes"];unique[str(p)]=value
    return [{"path":p,**unique[p]} for p in sorted(unique)]

def audit_environment(frozen):
    Q.verify_tools(frozen["tools"])
    actual=stdlib_inventory(frozen["stdlib_roots"],Path(os.environ["ACT_EVIDENCE"]),"frozen_audit")
    if actual!=frozen["stdlib"]:
        current={r["path"]:{k:r[k] for k in ("bytes","sha256")} for r in actual}
        wanted={r["path"]:{k:r[k] for k in ("bytes","sha256")} for r in frozen["stdlib"]}
        path=next(p for p in sorted(set(current)|set(wanted)) if current.get(p)!=wanted.get(p))
        try:st=Path(path).lstat();observation=stdlib_lstat_record(st);stat_error=None
        except OSError as error:
            observation=None;stat_error={"type":type(error).__name__,"message":str(error),"errno":error.errno}
        stdlib_failure(Path(os.environ["ACT_EVIDENCE"]),"frozen_audit",frozen["stdlib_roots"],
            current,sum(r["bytes"] for r in actual),{
                "error_code":"FROZEN_STDLIB_NAMESPACE_OR_PIN_MISMATCH","path":path,
                "original_message":"complete frozen stdlib namespace and bytes unchanged",
                "lstat_before":observation,"lstat_exception":stat_error,
                "expected_pin":wanted.get(path),"actual_pin":current.get(path)})
    C.need(actual==frozen["stdlib"],"complete frozen stdlib namespace and bytes unchanged")
    for row in frozen["V8"].values():
        C.need(Q.stream_pin(row["path"],256*C.MiB)=={k:row[k] for k in ("bytes","sha256")},"same V8 artifact")
    row=frozen["Bazel_real"]
    C.need(Q.stream_pin(row["path"],192*C.MiB)=={k:row[k] for k in ("bytes","sha256")},"same actual Bazel binary")
    return {"tools":len(frozen["tools"]),"stdlib_files":len(actual),
            "stdlib_bytes":sum(r["bytes"] for r in actual),"V8":2,"actual_Bazel":1}
