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

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
FIXTURE=HERE/"fixtures/control_grant_requests"
REVISION="9829ec362bfd3e8f516b38d6c04aaed19451a453"
TREE="b8ce02b8f73e1648aea158b14583bb494d4186ae"
MODULE="control_grant_requests"
MANIFEST_SHA256="19385fbedfa1d025cb66b820d048216e96b627bd5809eac7f1b44e76cc1f9b9b"
ORIGINAL_LOCK_SHA256="fdd8a153087ebb0ee3d8f6d8d4a9e7d4a27148c5a94cf4ba314e56823a6443e9"
CUSTODY_ENV="HIA_PROMPT_LOCAL_SHADOW_SHA2_CUSTODY"
WRAPPERS={
    "driver_main.rs.txt":"main.rs","driver_wire.rs.txt":"wire.rs",
    "driver_oracle.rs.txt":"raw_grant_requests_oracle.rs","driver_types.rs.txt":"types/lib.rs",
    "driver_admission.rs.txt":"raw_reply_probe.rs",
}
ORIGINAL_FUNCTIONS={
    "request_execution_grants","validate_snapshot_for_planning",
    "digest_grant_requests","digest_snapshot","digest_candidates","digest_prepared_plan",
    "digest_plan_receipt","public_request_execution_grants","validate_clock",
    "runtime_finalize_selected_plan","digest_owner_set","push_axis_values","push_ids",
    "push_optional_id","push_optional_digest","push_id","push_digest","push_u64","push_len",
}
HASH_FUNCTIONS={
    "digest_grant_requests","digest_snapshot","digest_candidates","digest_prepared_plan",
    "digest_plan_receipt","digest_owner_set","push_axis_values","push_ids",
    "push_optional_id","push_optional_digest","push_id","push_digest","push_u64","push_len",
}
CALLER_MODULES=(
    "control_prepare_plan",
    "control_ndu_binding",
    "control_finalize",
    "control_collect_snapshot",
    "control_grant_requests",
    "control_owner_set_digest",
    "control_grant_request_digest",
    "control_prepared_plan_digest",
    "control_ndu_evaluation_digest",
    "control_snapshot_digest",
    "control_plan_receipt_digest",
    "control_candidate_digest",
)


def git(kind,spelling):
    env={**os.environ,"GIT_OPTIONAL_LOCKS":"0","GIT_NO_LAZY_FETCH":"1"}
    result=subprocess.run(["git","-C",str(ROOT),"cat-file",kind,spelling],
                          capture_output=True,timeout=60,env=env)
    assert result.returncode==0,(kind,spelling,result.stderr.decode(errors="replace"))
    return result.stdout


def frozen_row(row,report):
    path=FIXTURE/row["fixture"];track(report,path);raw=path.read_bytes()
    assert len(raw)==row["bytes"] and hashlib.sha256(raw).hexdigest()==row["sha256"]
    if "git_blob" in row:
        assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==row["git_blob"]
    return raw

def frozen_sources(work,report):
    path=FIXTURE/"manifest.json";track(report,path);raw_manifest=path.read_bytes()
    assert hashlib.sha256(raw_manifest).hexdigest()==MANIFEST_SHA256
    manifest=json.loads(raw_manifest)
    assert manifest["schema"]=="codex.hia.control-grant-requests-originals.v1"
    assert (manifest["source_commit"],manifest["source_tree"])==(REVISION,TREE)
    assert manifest["historical_qualification_transferred"] is False
    assert manifest["qualification_executed"] is False
    assert len(manifest["files"])==21 and len(manifest["slices"])==19
    assert {row["name"] for row in manifest["slices"]}==ORIGINAL_FUNCTIONS
    commit=frozen_row(manifest["source_commit_record"],report)
    assert commit==git("commit",REVISION)
    assert hashlib.sha1(b"commit "+str(len(commit)).encode()+b"\0"+commit).hexdigest()==REVISION
    assert commit.splitlines()[0]==("tree "+TREE).encode()
    files={}
    for row in manifest["files"]:
        assert row["mode"]=="100644"
        raw=frozen_row(row,report)
        assert git("-t",REVISION+":"+row["source_path"])==b"blob\n"
        assert raw==git("blob",REVISION+":"+row["source_path"])
        assert row["source_path"] not in files;files[row["source_path"]]=raw
    blocks={}
    for row in manifest["slices"]:
        raw=frozen_row(row,report)
        assert raw==files[row["source_path"]][row["byte_start"]:row["byte_end"]]
        blocks[row["name"]]=raw
    current=ROOT/"codex-rs/hepta-control-plane/src/planner.rs";track(report,current)
    planner=current.read_bytes()
    assert planner.count(blocks["request_execution_grants"])==1,"complete original default grant function changed"
    assert planner.count(blocks["validate_snapshot_for_planning"])==1,"original snapshot validation changed"
    for name in HASH_FUNCTIONS:
        assert planner.count(blocks[name])==1,"original host hash helper changed: "+name
    ingress="codex-rs/hepta-control-plane/src/planner_ingress.rs"
    track(report,ROOT/ingress)
    assert (ROOT/ingress).read_bytes()==files[ingress],"public clock ingress changed"
    for name in ("bounded","identity","fixed","digest"):
        path=f"codex-rs/hepta-types/src/{name}.rs";track(report,ROOT/path)
        assert (ROOT/path).read_bytes()==files[path],"primitive type source changed"
    directory=work/"original-source";directory.mkdir()
    materialized={
        "planner.rs":files["codex-rs/hepta-control-plane/src/planner.rs"]+
            b'\n#[path="raw_grant_requests_oracle.rs"]\npub mod raw_grant_requests_oracle;\n',
        "planner_ingress.rs":files[ingress],
        **{"types/"+name+".rs":files["codex-rs/hepta-types/src/"+name+".rs"]
           for name in ("bounded","identity","fixed","digest")},
    }
    for name,target in WRAPPERS.items():
        wrapper=FIXTURE/name;track(report,wrapper);materialized[target]=wrapper.read_bytes()
    for name,raw in materialized.items():
        path=directory/name;path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(raw);assert path.read_bytes()==raw;track(report,path)
    report["original_source_authority"]=manifest
    report["original_materialization"]={
        "complete_original_planner_unchanged":True,"appended_module":"raw_grant_requests_oracle",
        "complete_original_public_ingress_unchanged":True,
        "whole_objects_and_whole_inner_public_results":True,
        "digest_computations":"Unmodified original digest_* functions and complete real sha2 implementation",
        "witnesses":"Additional projection only; every result comes from the full original request_execution_grants function",
        "authority_boundary":"Only actual DENY_ALL can be constructed; nonzero wire slots are transport-invalid",
    }
    return directory,files["codex-rs/Cargo.lock"]

def prepare(args,work,report):
    native=args.library_dir.resolve(strict=True)
    native_inputs(native/"network_host.so",ROOT/"hia/network_host.hepta",args.build_profile,report)
    build=json.loads((native/"build.json").read_bytes());assert MODULE in build["modules"]
    contract_path=ROOT/"hia/control_grant_requests.buffer_contract.json";track(report,contract_path)
    contract=json.loads(contract_path.read_bytes())
    assert contract["schema"]=="codex.hia.control-grant-requests-buffer-contract.v1"
    assert contract["module"]==MODULE and contract["borrowed_buffer_capacity"]==1048576
    assert (contract["reference"]["revision"],contract["reference"]["tree"])==(REVISION,TREE)
    assert hashlib.sha256((FIXTURE/"manifest.json").read_bytes()).hexdigest()==contract["reference"]["manifest_sha256"]
    kernel=track(report,ROOT/"hia/control_grant_requests.hepta")
    assert (kernel["bytes"],kernel["sha256"])==(contract["source_bytes"],contract["source_sha256"])
    seen=set()
    for row in contract["qualification_inputs"]:
        assert set(row)=={"path","bytes","sha256","git_blob"}
        assert row["path"] not in seen;seen.add(row["path"])
        raw=checked_row(ROOT,row,report).read_bytes()
        assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==row["git_blob"]
    assert {"hia/tests/control_grant_requests_repo.py","hia/tests/test_control_grant_requests_abi.py",
            "hia/tests/control_grant_requests_cases.py","hia/tests/control_grant_requests_protocol.py",
            "hia/tests/borrowed_over_capacity_probe.py",
            *{"codex-rs/hepta-control-plane/src/"+name for name in (
                "grant_requests_native.rs","grant_requests_native_codec.rs",
                "grant_requests_native_admission.rs","grant_requests_native_tests.rs")},
            *{"codex-rs/utils/hia-native/src/"+module+".rs" for module in CALLER_MODULES},
            "hia/tests/control_grant_requests_reply_mutations.py",
            *{"hia/tests/fixtures/control_grant_requests/"+name for name in WRAPPERS}}<=seen
    for name in ("control_grant_requests_repo.py","control_grant_requests_cases.py",
                 "control_grant_requests_protocol.py","test_control_grant_requests_abi.py",
                 "prompt_portfolio_selection_repo.py","prompt_portfolio_selection_compile_originals.py",
                 "test_prompt_portfolio_selection_abi.py","test_network_host_abi.py",
                 "borrowed_over_capacity_probe.py",
                 "prompt_local_shadow_encoding_dependencies.py",
                 "prompt_local_shadow_encoding_dependency_custody.py",
                 "intuition_request_admission_dependencies.py","intuition_request_admission_oracle.py",
                 "control_grant_requests_reply_mutations.py"):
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
    assert lock_row["sha256"]==ORIGINAL_LOCK_SHA256
    locked={(row["name"],row["version"]):row for row in tomllib.loads(lock.decode())["package"]}
    packages=[]
    for name,version in ORIGINAL_PACKAGES.items():
        row=locked[(name,version)];assert row["source"]==REGISTRY
        packages.append({"name":name,"version":version,"checksum":row["checksum"]})
    if args.require_sha2_custody:
        assert os.environ.get(CUSTODY_ENV),"explicit locked sha2 custody required; no Cargo fallback"
    report["dependency_mode"]={
        "explicit_original_custody":bool(os.environ.get(CUSTODY_ENV)),
        "require_custody":args.require_sha2_custody,
        "original_lock_sha256":hashlib.sha256(lock).hexdigest(),
        "original_packages_checked_against_this_lock":packages,
        "no_native_qualification_transferred":True,
    }
    sha2,deps=prepare_sha2(work,Path(rustc),host,dep_fixture,
                          {"original_cargo_lock":lock_row,"sha2_packages":packages},report,
                          original_lock_sha256=ORIGINAL_LOCK_SHA256)
    libraries=[]
    for filename,symbol in (("control_grant_requests.so","f0"),
                            ("libcodex_hia_control_grant_requests.so","codex_hia_control_grant_requests")):
        libraries.append(dict(track(report,native/filename),symbol=symbol))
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
        command(common+["--crate-name","control_grant_requests_original",spec["oracle"]/"main.rs",
                        "--extern","codex_hepta_types="+str(types),"-o",binary],
                work,"original-driver-"+name,report,spec["env"],300)
        binaries[name]=dict(binary=track(report,binary),types=track(report,types),
                            opt_level=opt,overflow_checks=checks)
    report["original_profiles"]=binaries
    return binaries

def callers(spec,work,report,expected):
    current=work/"actual-current-source";current.mkdir();copied=[]
    owner=ROOT/"codex-rs/hepta-control-plane/src"
    probe_append=(spec["oracle"]/"raw_reply_probe.rs").read_bytes()
    for path in sorted(set(owner.glob("planner*.rs"))|set(owner.glob("snapshot_native*.rs"))|
                       set(owner.glob("ndu_binding*.rs"))|set(owner.glob("finalize*.rs"))|
                       set(owner.glob("grant_requests_native*.rs"))|set(owner.glob("owner_set_digest_native*.rs"))|set(owner.glob("grant_request_digest_native*.rs"))
                       |set(owner.glob("prepared_plan_digest_native*.rs"))|set(owner.glob("ndu_evaluation_digest_native*.rs"))
                       |set(owner.glob("snapshot_digest_native*.rs"))|set(owner.glob("plan_receipt_digest_native*.rs"))|set(owner.glob("candidate_digest_native*.rs"))):
        original=track(report,path);raw=path.read_bytes();append=b""
        if path.name=="planner.rs":
            assert b'#[path = "grant_requests_native.rs"]\nmod grant_requests_native;' in raw
            append=b'\n#[path="raw_grant_requests_oracle.rs"]\npub mod raw_grant_requests_oracle;\n'
        elif path.name=="grant_requests_native.rs":
            append=probe_append
        target=current/path.name;target.write_bytes(raw+append)
        assert target.read_bytes()[:len(raw)]==raw
        copied.append(dict(original=original,copy=track(report,target),
                           production_prefix_byte_identical=True,appended_test_bytes=len(append),
                           appended_test_sha256=hashlib.sha256(append).hexdigest()))
    for name in ("main.rs","wire.rs","raw_grant_requests_oracle.rs"):
        source=spec["oracle"]/name;target=current/name;shutil.copyfile(source,target)
        assert target.read_bytes()==source.read_bytes();copied.append(track(report,target))
    bridge_source=ROOT/"codex-rs/utils/hia-native/src/lib.rs"
    for path in (bridge_source,ROOT/"codex-rs/utils/hia-native/src/borrowed.rs"):
        track(report,path)
    for module in CALLER_MODULES:
        assert module in json.loads((spec["native"]/"build.json").read_bytes())["modules"]
        track(report,spec["native"]/("libcodex_hia_"+module+".a"))
        track(report,ROOT/("codex-rs/utils/hia-native/src/"+module+".rs"))
    features=[item for module in CALLER_MODULES for item in
              ("--cfg",'feature="'+module.replace("_","-")+'"')]
    archives=[item for module in CALLER_MODULES for item in
              ("-l","static=codex_hia_"+module)]
    results={}
    for name,row in report["original_profiles"].items():
        verify(row["binary"]);verify(row["types"])
        bridge=work/("libcodex_utils_hia_native-"+name+".rlib");binary=work/("actual-caller-"+name)
        common=[spec["rustc"],"--edition=2024","-C","opt-level="+row["opt_level"],
                "-C","overflow-checks="+row["overflow_checks"],"-L","dependency="+str(spec["deps"])]
        command(common+["--crate-name","codex_utils_hia_native","--crate-type","rlib",
                        "--cfg",'feature="hia-native"']+features+[
                        bridge_source,"-L","native="+str(spec["native"])]+archives+["-o",bridge],
                work,"actual-bridge-"+name,report,spec["env"],300)
        track(report,bridge)
        command(common+["--crate-name","control_grant_requests_actual_caller",
                        "--cfg",'feature="hia-native"',current/"main.rs",
                        "--extern","codex_hepta_types="+row["types"]["path"],
                        "--extern","codex_utils_hia_native="+str(bridge),
                        "-L","native="+str(spec["native"]),"-o",binary],
                work,"actual-caller-compile-"+name,report,spec["env"],300)
        track(report,binary)
        result=command([binary,"whole"],work,"actual-caller-run-"+name,report,
                       spec["env"],60,stdin=work/"whole-object-input.bin")
        assert result.read_bytes()==expected,"complete inner/public grant object, Result or request set differs"
        admission=command([binary,"admission"],work,"actual-admission-run-"+name,report,
                          spec["env"],60,stdin=work/"typed-admission-input.bin")
        from control_grant_requests_protocol import split_records
        admission_rows=split_records(admission.read_bytes())
        assert len(admission_rows)==report["typed_admission"]["cases"]
        results[name]=dict(passed=True,binary=identity(binary),bridge=identity(bridge),
                           complete_stream_bytes=len(expected),
                           complete_stream_sha256=hashlib.sha256(expected).hexdigest(),
                           coordinated_admission_cases=len(admission_rows),
                           admission_output=identity(admission))
    report["actual_current_source"]=copied
    report["actual_safe_caller_profiles"]=results
    report["actual_caller_native_modules"]=list(CALLER_MODULES)
    report["caller_scope"]=(
        "Complete current request_execution_grants and unchanged public ingress through the actual "
        "safe FFI bridge; the constructor chain executes the real Prepare and Snapshot modules too. "
        "Two real Rust profiles compare identical complete object inputs, whole original errors and "
        "every request field and set field, original SHA2 request digest bytes, rejection order, "
        "Some(ZERO), first matching candidate and DENY_ALL. "
        "The admission probe is appended below the unchanged copied production native module and uses "
        "the real private decoder; correct replies are accepted and coordinated mutations rejected. "
        "All twelve Control native libraries are linked for the complete current planner module closure; "
        "linkage alone does not claim execution coverage for all other operators. "
        "Four complete primitive type modules remain frozen/default sources. "
        "Full-feature owners and Agentd are separate gates; no such execution is inferred.")


def run(args,execute):
    destination=args.report.resolve();work=destination.with_suffix(".originals")
    assert not destination.exists() and not work.exists()
    assert not destination.is_relative_to(ROOT) and not work.is_relative_to(ROOT)
    work.mkdir(parents=True)
    report=dict(schema="codex.hia.control-grant-requests-abi.v1",passed=False,inputs={},
                original_revision=REVISION,original_tree=TREE,whole_product_qualified=False,whole_owner_migrated=False,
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
                     ("passed","whole_object_cases","native_call_total","verified_native_calls")},sort_keys=True))
