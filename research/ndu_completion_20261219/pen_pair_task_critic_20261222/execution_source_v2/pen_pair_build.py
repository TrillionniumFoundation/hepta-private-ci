"""Two genuine Cargo artifacts plus eight wire tests, using the original PEN preparation/Owner."""
from pathlib import Path
import json
import os
import re
import byte_inputs as bio
import build_profile
import pen_prepare
import pen_checks
import worker_checks as checks

NAMES=tuple("wire_tests::"+n for n in (
    "fixed_teacher_shape_is_admitted_without_forward","label_field_is_not_an_inference_input",
    "missing_teacher_row_is_rejected","outside_raw_coordinate_domain_is_rejected",
    "alternative_model_bytes_are_rejected","zero_data_identity_is_rejected",
    "request_pin_is_not_self_declared","failed_prefix_serialization_keeps_the_first_error"))
BINARY="hepta-pen-pair-experiment"
OVERLAYS={"hepta-pen-pair-experiment.rs":"codex-rs/hepta-neuron/src/bin/hepta-pen-pair-experiment.rs",
          "pen_pair_policy.rs":"codex-rs/hepta-neuron/src/bin/pen_pair_support/mod.rs"}

ARTIFACT_NAMES=("inference","wire_tests")
ARTIFACT_COPY_CAP=16*1024**2

def retain_artifact(path,key,output,work,retention,deadline,meter):
    """Preserve the first complete Cargo bytes in two fixed, independent files."""
    destination=output/"execution_artifacts"/key
    row=dict(name=key,path=str(destination),source_path=str(path),reserved_bytes=0,
             source_pin=None,source_metadata=None,pin=None,metadata=None,complete=False,first_error=None)
    bio.require(key in ARTIFACT_NAMES and len(retention["attempts"])<2 and
        all(r["name"]!=key for r in retention["attempts"]),"two_unique_retained_artifacts")
    retention["attempts"].append(row)
    try:
        bio.check_time(deadline)
        size=path.lstat().st_size
        bio.require(0<size<=ARTIFACT_COPY_CAP-retention["reserved_bytes"],
                    "retained_artifact_aggregate_16_MiB")
        bio.require(size<=meter.aggregate_limit-meter.sample(output,deadline,strict=True),
                    "retained_artifact_disk_reservation")
        retention["reserved_bytes"]+=size;row["reserved_bytes"]=size
        p,raw,metadata=bio.read_file(path,deadline,size,keep=True)
        bio.require(p["bytes"]==size,"retained_source_size")
        row.update(source_pin=p,source_metadata=metadata)
        saved=pen_prepare.materialize(destination,raw,"100755",output,work,deadline)
        written=work["writes"][-1]
        bio.require(saved=={**p,"mode":"100755"} and written["path"]==str(destination)
            and written["complete"] is True,"retained_executable_full_readback")
        current=written["metadata"]
        bio.require(current[:2]!=metadata[:2] and current[5]==1 and
            current[2]&0o7777==0o755 and os.access(destination,os.X_OK),
            "independent_regular_executable_inode")
        row.update(pin=p,metadata=current,complete=True)
        return p,metadata,row
    except BaseException as exc:
        row["first_error"]=dict(type=type(exc).__name__,message=str(exc)[:2000])
        raise

def no_configs(cwd,deadline):
    rows=[]
    for base in (cwd,*cwd.parents):
        for suffix in (".cargo/config",".cargo/config.toml"):
            bio.check_time(deadline);p=base/suffix;absent=not os.path.lexists(p)
            rows.append(dict(path=str(p),absent=absent))
            bio.require(absent,"no_undeclared_ancestor_cargo_config")
    return rows

def select(raw,workspace,target,test,deadline,output,work,retention,meter):
    chosen=[];finished=[]
    lines=raw.splitlines()
    bio.require(len(lines)<=20000,"bounded_Cargo_records")
    for line in lines:
        bio.check_time(deadline);r=json.loads(line)
        if r.get("reason")=="build-finished": finished.append(r)
        if r.get("reason")!="compiler-artifact" or r["target"]["name"]!=BINARY: continue
        item=r["target"];crate=workspace/"codex-rs/hepta-neuron"
        bio.require(item["kind"]==["bin"] and item["crate_types"]==["bin"] and
            r["manifest_path"]==str(crate/"Cargo.toml") and
            item["src_path"]==str(crate/"src/bin"/(BINARY+".rs")) and r["profile"]["test"] is test,
            "real_PEN_bin_or_bin_test_artifact")
        chosen.append(r)
    bio.require(len(chosen)==len(finished)==1 and finished[0]["success"] is True,
                "one_closed_Cargo_artifact")
    path=Path(chosen[0]["executable"])
    bio.require(path.resolve(strict=True)==path and path.is_relative_to(target) and
        str(path) in chosen[0]["filenames"] and os.access(path,os.X_OK),"actual_independent_executable")
    key="wire_tests" if test else "inference"
    pin,metadata,saved=retain_artifact(path,key,output,work,retention,deadline,meter)
    return dict(path=str(path),pin=pin,metadata=metadata,compiler_artifact=chosen[0],
                build_finished=finished[0],execution_artifact=saved)

def compile_stage(source,output,base,source_raw,deadline,final_deadline,result):
    bio.require(not output.exists() and output.resolve(strict=False)==output,
                "create_only_independent_compile_root")
    output.mkdir(mode=0o700)
    result.update(schema="hepta.pen-pair.compile-result.v1",passed=False,first_error=None,
        cleanup_errors=[],inputs_before={},inputs_after={},compiler={},artifacts={},wire_cases=[],
        expected_names=list(NAMES),models_executed=0,execution_artifacts_after={},
        artifact_retention=dict(schema="hepta.pen-pair.retained-artifacts.v1",
            root=str(output/"execution_artifacts"),aggregate_limit=ARTIFACT_COPY_CAP,
            reserved_bytes=0,attempts=[],directory_before=None,directory_after=None))
    work=pen_prepare.new_work();result["preparation"]=work
    raw_inputs={};workspace=vendor_expected=config=None;expected=None
    meter=pen_checks.Meter(output)
    try:
        bio.require(not checks.OBSERVED and not checks.RESERVATIONS,"fresh_original_checks")
        for path,pin in base["external"].items():
            p,raw,meta=bio.read_file(Path(path),deadline,pin["bytes"],keep=True)
            bio.require(p==pin,"original_external_complete_pin")
            raw_inputs[path]=raw;result["inputs_before"][path]=dict(pin=p,metadata=meta)
        current=build_profile.snapshot(deadline)
        profile_path=base["compiler_epoch"]["current_profile_path"]
        bio.require(current==json.loads(raw_inputs[profile_path]),"whole_current_compiler_epoch")
        result["compiler"]["before"]=current
        bio.require(len(base["workspace_after"])==183 and
            sum(r["bytes"] for r in base["workspace_after"].values())==1987197,
            "accepted_parent_whole_183_source_tree")
        workspace,vendor_expected,config=pen_prepare.prepare(base,
            {n:source_raw[n] for n in base["source_bundles"]},raw_inputs,output,deadline,work)
        preserved=output/"execution_artifacts"
        bio.require(not os.path.lexists(preserved),"create_only_retained_artifact_directory")
        pen_prepare.directory(preserved,output,work)
        result["artifact_retention"]["directory_before"]=list(bio.stamp(preserved.lstat()))
        expected=dict(base["workspace_after"])
        for local,relative in OVERLAYS.items():
            bio.require(relative not in expected,"two_new_paths_not_parent_overwrite")
            expected[relative]=pen_prepare.materialize(workspace/relative,source_raw[local],
                                                     "100644",output,work,deadline)
        bio.require(len(expected)==185,"exact_joined_185_source_files")
        result["workspace_before"]=bio.tree_identities(workspace,expected,deadline)
        result["configs_before"]=no_configs(workspace/"codex-rs",deadline)
        tool=Path(current["toolchain"])
        env={"PATH":str(tool/"bin")+":/usr/bin:/bin","LANG":"C.UTF-8","LC_ALL":"C.UTF-8",
            "TMPDIR":str(output/"tmp"),"CARGO_HOME":str(output/"cargo_home"),
            "CARGO_TARGET_DIR":str(output/"target"),"CARGO_NET_OFFLINE":"true",
            "CARGO_TERM_COLOR":"never","CARGO_INCREMENTAL":"0","RUST_BACKTRACE":"0",
            "RUSTC":str(tool/"bin/rustc"),"RUSTDOC":str(tool/"bin/rustdoc"),
            "CC":"/usr/bin/x86_64-linux-gnu-gcc-13","AR":"/usr/bin/x86_64-linux-gnu-ar",
            "CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER":"/usr/bin/x86_64-linux-gnu-gcc-13",
            "GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":str(bio.ROOT/"empty_git_config"),
            "GIT_TERMINAL_PROMPT":"0","GIT_NO_LAZY_FETCH":"1"}
        result["environment"]=env
        meter.sample(output,deadline,strict=True)
        for test,name in ((False,"compile_pair_binary"),(True,"compile_pair_wire_tests")):
            argv=[str(tool/"bin/cargo"),"test" if test else "build","--offline","--locked",
                "--manifest-path",str(workspace/"codex-rs/Cargo.toml"),"-p","codex-hepta-neuron",
                "--bin",BINARY]
            if test: argv.append("--no-run")
            argv+=["--profile","ci-test","--target","x86_64-unknown-linux-gnu","-j","1","--message-format=json"]
            streams,_=checks.command(argv,workspace/"codex-rs",env,output,name,deadline,210,16*1024**2,meter)
            result["artifacts"]["wire_tests" if test else "inference"]=select(
                streams["stdout"],workspace,output/"target",test,deadline,output,work,
                result["artifact_retention"],meter)
        executable=result["artifacts"]["wire_tests"]["execution_artifact"]["path"]
        bio.require(executable!=result["artifacts"]["inference"]["execution_artifact"]["path"],
                    "distinct_retained_real_bin_and_test")
        streams,_=checks.command([executable,"--list"],workspace/"codex-rs",env,output,
            "list_pair_wire_tests",deadline,10,1024**2,meter)
        listed=[line[:-6] for line in streams["stdout"].decode().splitlines() if line.endswith(": test")]
        bio.require(len(listed)==8 and set(listed)==set(NAMES),"all_eight_names_no_empty_filter")
        streams,_=checks.command([executable,"--test-threads=1","--color","never","--format","pretty"],
            workspace/"codex-rs",env,output,"all_eight_wire_tests",deadline,30,1024**2,meter)
        text=streams["stdout"].decode()
        actual=re.findall(r"(?m)^test (\S+) \.\.\. ok$",text)
        bio.require(len(actual)==8 and set(actual)==set(NAMES) and
            re.search(r"test result: ok\. 8 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;",text),
            "eight_actual_wire_tests_no_model_forward")
        result["wire_cases"]=actual
        bio.require(len(checks.OBSERVED)==4 and all(r["complete"] is True for r in checks.OBSERVED),
                    "four_closed_original_owner_commands")
        result["passed"]=True
    except BaseException as exc:
        result["first_error"]=dict(type=type(exc).__name__,message=str(exc)[:2000])
    def close(name,fn):
        try: fn()
        except BaseException as exc:
            result["cleanup_errors"].append(dict(stage=name,type=type(exc).__name__,message=str(exc)[:2000]))
            result["passed"]=False
    for path,before in result["inputs_before"].items():
        def again(path=path,before=before):
            p,_,meta=bio.read_file(Path(path),final_deadline,before["pin"]["bytes"])
            result["inputs_after"][path]=dict(pin=p,metadata=meta)
            bio.require(result["inputs_after"][path]==before,"original_inputs_unchanged")
        close("input_after",again)
    if result["compiler"]:
        def profile_after():
            current=build_profile.snapshot(final_deadline);result["compiler"]["after"]=current
            bio.require(current==result["compiler"]["before"],"complete_compiler_before_after")
        close("compiler_after",profile_after)
    if expected is not None:
        def tree_after():
            result["workspace_after"]=bio.tree_identities(workspace,expected,final_deadline)
            bio.require(result["workspace_after"]==result["workspace_before"],"whole_185_join_unchanged")
        close("workspace_after",tree_after)
    if vendor_expected is not None:
        close("vendor_after",lambda:bio.tree_identities(output/"vendor",vendor_expected,final_deadline))
    if config is not None:
        def config_after():
            p,raw,_=bio.read_file(output/"cargo_home/config.toml",final_deadline,len(config),keep=True)
            bio.require(raw==config and not os.path.lexists(output/"cargo_home/config"),"same_owned_cargo_config")
            result["configs_after"]=no_configs(workspace/"codex-rs",final_deadline)
            bio.require(result["configs_after"]==result["configs_before"],"same_parent_config_absence")
        close("configs_after",config_after)
    for name,item in result["artifacts"].items():
        def artifact_after(name=name,item=item):
            p,_,meta=bio.read_file(Path(item["path"]),final_deadline,512*1024**2)
            result.setdefault("artifacts_after",{})[name]=dict(path=item["path"],pin=p,metadata=meta)
            bio.require(p==item["pin"] and meta==item["metadata"],"full_artifact_first_last")
        close("artifact_after",artifact_after)
    if result["artifact_retention"]["directory_before"] is not None:
        def retained_after():
            root=output/"execution_artifacts";retention=result["artifact_retention"]
            bio.require(root.resolve(strict=True)==root and root.is_dir(),"same_retained_directory")
            current=list(bio.stamp(root.lstat()));retention["directory_after"]=current
            bio.require(current[:6]==retention["directory_before"][:6],
                        "retained_directory_identity")
            names=set();total=0
            for path in sorted(root.iterdir()):
                bio.require(path.name in ARTIFACT_NAMES,"only_two_retained_names")
                p,_,meta=bio.read_file(path,final_deadline,ARTIFACT_COPY_CAP)
                total+=p["bytes"];bio.require(total<=ARTIFACT_COPY_CAP,"retained_total_after")
                observed=dict(path=str(path),pin=p,metadata=meta)
                result["execution_artifacts_after"][path.name]=observed;names.add(path.name)
                if path.name in result["artifacts"]:
                    original=result["artifacts"][path.name];saved=original["execution_artifact"]
                    bio.require(observed=={k:saved[k] for k in ("path","pin","metadata")}
                        and p==original["pin"],"retained_artifact_first_last_and_Cargo_pin")
            bio.require(names<={r["name"] for r in retention["attempts"]},"retained_attempt_inventory")
            if result["passed"]:
                bio.require(names==set(ARTIFACT_NAMES) and len(retention["attempts"])==2 and
                    all(r["complete"] is True and r["first_error"] is None for r in retention["attempts"]),
                    "two_complete_retained_artifacts")
        close("retained_artifacts_after",retained_after)
    close("disk_final",lambda:meter.sample(output,final_deadline,strict=True))
    result.update(commands=checks.OBSERVED,stdout_reservations=checks.RESERVATIONS,
        IO=dict(bio.IO),python_cleanup=list(bio.CLEANUP),disk=meter.report())
    result["passed"]=result["passed"] and not bio.CLEANUP and not result["cleanup_errors"]
    return result
