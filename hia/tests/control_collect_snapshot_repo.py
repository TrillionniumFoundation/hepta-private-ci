"""Real frozen Rust and actual typed-caller comparison; no HIA build or fallback."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import tomllib
import traceback

from prompt_portfolio_selection_compile_originals import identity, verify
from prompt_portfolio_selection_repo import checked_row, command, compiler, track
from prompt_local_shadow_encoding_dependencies import ORIGINAL_PACKAGES, REGISTRY, prepare_sha2
from intuition_request_admission_oracle import original_toolchain_snapshot
from test_network_host_abi import native_inputs, recheck_inputs
from control_snapshot_ingress_preservation import admit_snapshot_ingress

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
FIXTURE=HERE/"fixtures/control_collect_snapshot"
REVISION="f006e7f5fbac5260daf77780f6a510525260d5b6"
TREE="24a0c65690540c52670bf8708bd43dd2b00b42af"
MODULE="control_collect_snapshot"
FILES={"planner","ingress","context","owner_lib","planner_tests","ingress_tests",
       "context_tests","ndu_tests","agentd_context_caller","agentd_candidate_caller",
       "types_bounded","types_identity","types_fixed","types_digest","types_lib",
       "runtime_owner","authenticated_context",
       "owner_manifest","types_manifest","agentd_manifest","original_lock"}
BLOCKS={"original_collect_expression","original_collect_function","original_prefix_statements",
        "original_public_function","original_public_prefix_statements"}
ORIGINAL_LOCK_SHA256="fdd8a153087ebb0ee3d8f6d8d4a9e7d4a27148c5a94cf4ba314e56823a6443e9"


def git(kind,spelling):
    env={**os.environ,"GIT_OPTIONAL_LOCKS":"0","GIT_NO_LAZY_FETCH":"1"}
    result=subprocess.run(["git","-C",str(ROOT),"cat-file",kind,spelling],
                          capture_output=True,timeout=60,env=env)
    assert result.returncode==0,(kind,spelling,result.stderr.decode(errors="replace"))
    return result.stdout


def frozen_sources(work,report):
    path=FIXTURE/"manifest.json";track(report,path);manifest=json.loads(path.read_bytes())
    assert manifest["schema"]=="codex.hia.control-collect-snapshot-original.v1"
    assert (manifest["revision"],manifest["tree"],manifest["original_usize_bits"])==(REVISION,TREE,64)
    assert manifest["original_limits"]==dict(required_owners=32,owner_summaries=32,id_bytes=128)
    assert manifest["whole_owner_migrated"] is False and manifest["productionImplementation"] is False
    assert set(manifest["files"])==FILES and set(manifest["blocks"])==BLOCKS
    commit=checked_row(ROOT,manifest["original_commit"],report).read_bytes()
    assert commit==git("commit",REVISION)
    assert hashlib.sha1(b"commit "+str(len(commit)).encode()+b"\0"+commit).hexdigest()==REVISION
    assert commit.splitlines()[0]==("tree "+TREE).encode()
    files={}
    for key,row in manifest["files"].items():
        raw=checked_row(ROOT,row,report).read_bytes()
        assert git("-t",REVISION+":"+row["source_path"])==b"blob\n"
        assert raw==git("blob",REVISION+":"+row["source_path"])
        assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==row["source_git_blob"]
        files[key]=raw
    blocks={}
    for key,row in manifest["blocks"].items():
        raw=checked_row(ROOT,row,report).read_bytes()
        assert raw==files[row["file"]][row["byte_start"]:row["byte_end"]]
        blocks[key]=raw
    for key in ("planner_tests","ingress_tests","context_tests","ndu_tests",
                "context","runtime_owner","authenticated_context","agentd_context_caller",
                "agentd_candidate_caller","types_bounded","types_identity","types_fixed","types_digest"):
        current=ROOT/manifest["files"][key]["source_path"];track(report,current)
        assert current.read_bytes()==files[key],"original current source changed: "+key
    current=ROOT/"codex-rs/hepta-control-plane/src/planner.rs";track(report,current)
    assert current.read_bytes().count(blocks["original_collect_function"])==1
    current=ROOT/manifest["files"]["ingress"]["source_path"];track(report,current)
    assert current.read_bytes().count(blocks["original_public_function"])==1
    admit_snapshot_ingress(current.read_bytes(),files["ingress"])
    directory=work/"original-source";directory.mkdir()
    materialized={
        "planner.rs":files["planner"]+b'\n#[path="raw_oracle.rs"]\npub mod raw_oracle;\n',
        "planner_ingress.rs":files["ingress"],
        **{"types/"+name+".rs":files["types_"+name] for name in ("bounded","identity","fixed","digest")},
    }
    wrappers={"driver_main.rs.txt":"main.rs","driver_wire.rs.txt":"wire.rs",
              "driver_oracle.rs.txt":"raw_oracle.rs","driver_types.rs.txt":"types/lib.rs"}
    for source,target in wrappers.items():
        wrapper=FIXTURE/source;track(report,wrapper);materialized[target]=wrapper.read_bytes()
    for name in ("original_prefix_statements","original_public_prefix_statements"):
        materialized[name+".rs"]=b"{\n"+blocks[name]+b"\n}\n"
    for name,raw in materialized.items():
        path=directory/name;path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(raw);assert path.read_bytes()==raw;track(report,path)
    report["original_source_authority"]=manifest
    report["original_materialization"]={"complete_original_planner_prefix_unchanged":True,
        "appended_module":"raw_oracle","statement_wrappers":"braces only around exact original byte slices",
        "scalar_count_projection":"Exact original internal and public prefix statements execute with count-only collections over all usize64 counts, preserving the different ingress error priorities without reading rows; complete objects are checked separately without pretending to allocate enormous vectors."}
    return directory,files["original_lock"]

def prepare(args,work,report):
    native=args.library_dir.resolve(strict=True)
    native_inputs(native/"network_host.so",ROOT/"hia/network_host.hepta",args.build_profile,report)
    build=json.loads((native/"build.json").read_bytes());assert MODULE in build["modules"]
    contract_path=ROOT/"hia/control_collect_snapshot.buffer_contract.json";track(report,contract_path)
    contract=json.loads(contract_path.read_bytes())
    assert contract["schema"]=="codex.hia.control-collect-snapshot-buffer-contract.v1"
    assert contract["module"]==MODULE and contract["borrowed_buffer_capacity"]==1048576
    assert (contract["reference"]["revision"],contract["reference"]["tree"])==(REVISION,TREE)
    assert hashlib.sha256((FIXTURE/"manifest.json").read_bytes()).hexdigest()==contract["reference"]["manifest_sha256"]
    kernel=track(report,ROOT/"hia/control_collect_snapshot.hepta")
    assert (kernel["bytes"],kernel["sha256"])==(contract["source_bytes"],contract["source_sha256"])
    seen=set()
    for row in contract["qualification_inputs"]:
        assert set(row)=={"path","bytes","sha256","git_blob"}
        assert row["path"] not in seen;seen.add(row["path"])
        raw=checked_row(ROOT,row,report).read_bytes()
        assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==row["git_blob"]
    assert {"hia/tests/control_collect_snapshot_repo.py","hia/tests/test_control_collect_snapshot_abi.py",
            "hia/tests/control_collect_snapshot_cases.py","hia/tests/control_collect_snapshot_protocol.py",
            "hia/tests/borrowed_over_capacity_probe.py",
            "codex-rs/hepta-control-plane/src/snapshot_native.rs",
            "codex-rs/utils/hia-native/src/control_collect_snapshot.rs"}<=seen
    for name in ("control_collect_snapshot_repo.py","control_collect_snapshot_cases.py",
                 "control_collect_snapshot_protocol.py","test_control_collect_snapshot_abi.py",
                 "prompt_portfolio_selection_repo.py","prompt_portfolio_selection_compile_originals.py",
                 "test_prompt_portfolio_selection_abi.py","test_network_host_abi.py",
                 "borrowed_over_capacity_probe.py",
                 "prompt_local_shadow_encoding_dependencies.py",
                 "prompt_local_shadow_encoding_dependency_custody.py",
                 "intuition_request_admission_dependencies.py","intuition_request_admission_oracle.py",
                 "control_prepare_plan_protocol.py"):
        track(report,HERE/name)
    rustc,env=compiler(args.rustc,work,report)
    host="x86_64-unknown-linux-gnu"
    before=original_toolchain_snapshot(Path(rustc),host,report,record_inputs=True)
    before_path=work/"original-toolchain-before.json"
    before_path.write_text(json.dumps(before,indent=2)+"\n")
    report["original_toolchain"]={"before":track(report,before_path),"unchanged":False}
    oracle,lock=frozen_sources(work,report)
    dep_fixture=work/"dependency-authority";dep_fixture.mkdir()
    lock_path=dep_fixture/"original_Cargo.lock";lock_path.write_bytes(lock)
    lock_row=track(report,lock_path)
    locked={(row["name"],row["version"]):row for row in tomllib.loads(lock.decode())["package"]}
    packages=[]
    for name,version in ORIGINAL_PACKAGES.items():
        row=locked[(name,version)];assert row["source"]==REGISTRY
        packages.append({"name":name,"version":version,"checksum":row["checksum"]})
    sha2,deps=prepare_sha2(work,Path(rustc),host,dep_fixture,
                          {"original_cargo_lock":lock_row,"sha2_packages":packages},report,
                          original_lock_sha256=ORIGINAL_LOCK_SHA256)
    libraries=[]
    for filename,symbol in (("control_collect_snapshot.so","f0"),
                            ("libcodex_hia_control_collect_snapshot.so","codex_hia_control_collect_snapshot")):
        libraries.append(dict(track(report,native/filename),symbol=symbol))
    track(report,HERE/"control_snapshot_ingress_preservation.py")
    report["qualification_inputs"]=contract["qualification_inputs"]
    return dict(rustc=rustc,env=env,oracle=oracle,deps=deps,sha2=sha2,
                libraries=libraries,native=native,toolchain_before=before,host=host,contract=contract)


def compile_originals(spec,work,report):
    output=work/"original-build";output.mkdir();binaries={}
    for name,opt,checks in (("checked","0","yes"),("optimized","2","no")):
        types=output/("libtypes-"+name+".rlib");binary=output/("oracle-"+name)
        common=[spec["rustc"],"--edition=2024","-C","opt-level="+opt,
                "-C","overflow-checks="+checks,"-L","dependency="+str(spec["deps"])]
        command(common+["--crate-name","codex_hepta_types","--crate-type","rlib",
                        spec["oracle"]/"types/lib.rs","--extern","sha2="+str(spec["sha2"]),"-o",types],
                work,"original-types-"+name,report,spec["env"],300)
        command(common+["--crate-name","control_collect_snapshot_original",spec["oracle"]/"main.rs",
                        "--extern","codex_hepta_types="+str(types),"-o",binary],
                work,"original-driver-"+name,report,spec["env"],300)
        binaries[name]=dict(binary=track(report,binary),types=track(report,types),
                            opt_level=opt,overflow_checks=checks)
    report["original_profiles"]=binaries
    return binaries

def callers(spec,work,report,expected):
    current=work/"actual-current-source";current.mkdir();copied=[]
    owner=ROOT/"codex-rs/hepta-control-plane/src"
    for path in sorted(set(owner.glob("planner*.rs"))|set(owner.glob("snapshot_native*.rs"))
                       |set(owner.glob("ndu_binding*.rs"))|set(owner.glob("finalize*.rs"))
                       |set(owner.glob("grant_requests_native*.rs"))|set(owner.glob("owner_set_digest_native*.rs"))):
        track(report,path);target=current/path.name;shutil.copyfile(path,target)
        assert target.read_bytes()==path.read_bytes();copied.append(track(report,target))
    for name in ("main.rs","wire.rs"):
        source=spec["oracle"]/name;target=current/name;shutil.copyfile(source,target)
        assert target.read_bytes()==source.read_bytes();copied.append(track(report,target))
    bridge_source=ROOT/"codex-rs/utils/hia-native/src/lib.rs"
    archive=spec["native"]/"libcodex_hia_control_collect_snapshot.a"
    for path in (bridge_source,archive,ROOT/"codex-rs/utils/hia-native/src/borrowed.rs",
                 ROOT/"codex-rs/utils/hia-native/src/control_collect_snapshot.rs",
                 ROOT/"codex-rs/utils/hia-native/src/control_prepare_plan.rs",
                 spec["native"]/"libcodex_hia_control_prepare_plan.a",
                 ROOT/"codex-rs/utils/hia-native/src/control_ndu_binding.rs",
                 ROOT/"codex-rs/utils/hia-native/src/control_finalize.rs",
                 spec["native"]/"libcodex_hia_control_ndu_binding.a",
                 spec["native"]/"libcodex_hia_control_finalize.a",
                 ROOT/"codex-rs/utils/hia-native/src/control_grant_requests.rs",
                 spec["native"]/"libcodex_hia_control_grant_requests.a",
                 ROOT/"codex-rs/utils/hia-native/src/control_owner_set_digest.rs",
                 spec["native"]/"libcodex_hia_control_owner_set_digest.a"):
        track(report,path)
    results={}
    for name,row in report["original_profiles"].items():
        verify(row["binary"]);verify(row["types"])
        bridge=work/("libcodex_utils_hia_native-"+name+".rlib");binary=work/("actual-caller-"+name)
        common=[spec["rustc"],"--edition=2024","-C","opt-level="+row["opt_level"],
                "-C","overflow-checks="+row["overflow_checks"],"-L","dependency="+str(spec["deps"])]
        command(common+["--crate-name","codex_utils_hia_native","--crate-type","rlib",
                        "--cfg",'feature="hia-native"',"--cfg",'feature="control-collect-snapshot"',
                        "--cfg",'feature="control-prepare-plan"',
                        "--cfg",'feature="control-ndu-binding"',"--cfg",'feature="control-finalize"',
                        "--cfg",'feature="control-grant-requests"',
                        "--cfg",'feature="control-owner-set-digest"',
                        bridge_source,"-L","native="+str(spec["native"]),
                        "-l","static=codex_hia_control_collect_snapshot",
                        "-l","static=codex_hia_control_prepare_plan",
                        "-l","static=codex_hia_control_ndu_binding",
                        "-l","static=codex_hia_control_finalize",
                        "-l","static=codex_hia_control_grant_requests",
                        "-l","static=codex_hia_control_owner_set_digest","-o",bridge],
                work,"actual-bridge-"+name,report,spec["env"],300)
        track(report,bridge)
        command(common+["--crate-name","control_collect_snapshot_actual_caller",
                        "--cfg",'feature="hia-native"',current/"main.rs",
                        "--extern","codex_hepta_types="+row["types"]["path"],
                        "--extern","codex_utils_hia_native="+str(bridge),
                        "-L","native="+str(spec["native"]),"-o",binary],
                work,"actual-caller-compile-"+name,report,spec["env"],300)
        track(report,binary)
        result=command([binary,"snapshots"],work,"actual-caller-run-"+name,report,
                       spec["env"],60,stdin=work/"snapshot-input.bin")
        assert result.read_bytes()==expected,"complete inner/public snapshot or original error differs"
        results[name]=dict(passed=True,binary=identity(binary),bridge=identity(bridge),
                           complete_stream_bytes=len(expected),
                           complete_stream_sha256=hashlib.sha256(expected).hexdigest())
    report["actual_current_source"]=copied
    report["actual_safe_caller_profiles"]=results
    report["actual_caller_native_modules"]=["control_prepare_plan","control_ndu_binding","control_finalize","control_collect_snapshot","control_grant_requests","control_owner_set_digest"]
    report["caller_scope"]=(
        "Complete current internal and public collect_snapshot through the actual safe FFI bridge; "
        "all six current Control native libraries are linked and two Rust profiles compare full sealed snapshots, "
        "all original owner fields, canonical digest bytes and exact errors. Four complete primitive type "
        "modules remain the frozen/default sources. Authentication, trusted-clock selection and publication "
        "remain unchanged in their actual owner. Full-feature owners and coordinated corruption tests "
        "are separate required gates; no Agentd invocation is claimed by this raw check.")


def run(args,execute):
    destination=args.report.resolve();work=destination.with_suffix(".originals")
    assert not destination.exists() and not work.exists()
    assert not destination.is_relative_to(ROOT) and not work.is_relative_to(ROOT)
    work.mkdir(parents=True)
    report=dict(schema="codex.hia.control-collect-snapshot-abi.v1",passed=False,inputs={},
                original_revision=REVISION,original_tree=TREE,whole_product_qualified=False,
                writer_qualification=False,runtime_agentd_call_claimed=False,
                machine_code_execution=False,per_buffer_capacity=1048576,skipped=0,retries=0,
                original_rust_execution_timeout_seconds=60)
    started=time.monotonic();failure=None
    try:
        spec=prepare(args,work,report)
        binaries=compile_originals(spec,work,report)
        expected=execute(spec,binaries,work,report)
        report["raw_abi_passed"]=True
        callers(spec,work,report,expected)
        report["passed"]=True
    except BaseException as error:
        failure=error;report.update(passed=False,error_type=type(error).__name__,
                                   error=str(error),traceback=traceback.format_exc())
    finally:
        if "original_toolchain" in report:
            try:
                before_row=report["original_toolchain"]["before"];verify(before_row)
                before=json.loads(Path(before_row["path"]).read_bytes())
                after=original_toolchain_snapshot(args.rustc.resolve(strict=True),
                                                  "x86_64-unknown-linux-gnu",report,record_inputs=False)
                path=work/"original-toolchain-after.json"
                path.write_text(json.dumps(after,indent=2)+"\n")
                report["original_toolchain"].update(after=track(report,path),unchanged=before==after)
                assert before==after,"original compiler or standard library changed"
            except BaseException as error:
                report["passed"]=False;failure=failure or error
                report["toolchain_recheck_failure"]=dict(error=str(error),traceback=traceback.format_exc())
        try:
            assert recheck_inputs(report) is True,"source or native input changed"
        except BaseException as error:
            report["input_recheck_failure"]=dict(error_type=type(error).__name__,error=str(error),
                                                 traceback=traceback.format_exc())
            report["passed"]=False;failure=failure or error
        calls=work/"native-calls.jsonl"
        report["machine_code_execution"]=calls.is_file() and calls.stat().st_size>0
        report["elapsed_seconds"]=time.monotonic()-started
        destination.parent.mkdir(parents=True,exist_ok=True)
        with destination.open("x") as stream:stream.write(json.dumps(report,indent=2,sort_keys=True)+"\n")
    if failure is not None:raise failure
    print(json.dumps({key:report[key] for key in
                     ("passed","typed_cases","native_call_total","verified_native_calls")},sort_keys=True))
