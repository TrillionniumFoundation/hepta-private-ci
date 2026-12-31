"""Exact frozen report methods and real typed HIA callers; no substitute oracle."""
import ast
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

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FIXTURE = HERE / "fixtures/compact_loss_accounting"
REVISION = "d99006684d656cd27ba9f11fb75c70ef6703fe34"
TREE = "2a90955939009e008fe7df199582675a3c8e2ab7"
MODULE = "compact_loss_accounting"
MANIFEST_SHA256 = "2af534fe2bb4f1a1f6d92ee146e0c35693910c71104c232c243ce70f06f99763"
ORIGINAL_LOCK_SHA256 = "fdd8a153087ebb0ee3d8f6d8d4a9e7d4a27148c5a94cf4ba314e56823a6443e9"
CUSTODY_ENV = "HIA_PROMPT_LOCAL_SHADOW_SHA2_CUSTODY"
WRAPPERS = {"driver_main.rs.txt": "main.rs", "driver_types.rs.txt": "types/lib.rs"}
OWNER_PATHS = {
    "legacy": "codex-rs/hepta-compact-engine/src/qualified.rs",
    "durable": "codex-rs/hepta-compact-engine/src/durable_v2/qualified.rs",
}
IMPORTS = (b"use std::error::Error as StdError;\nuse std::fmt;\n"
           b"use codex_hepta_types::{AuthorityPosture, Digest32};\n"
           b"use crate::lane_c::LaneCContractError;\n")

def git(kind, spelling):
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1"}
    result = subprocess.run(["git", "-C", str(ROOT), "cat-file", kind, spelling],
                            capture_output=True, timeout=60, env=env)
    assert result.returncode == 0, (kind, spelling, result.stderr.decode(errors="replace"))
    return result.stdout

def frozen_row(row, report):
    path = FIXTURE / row["fixture"]
    track(report, path)
    raw = path.read_bytes()
    assert len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"]
    if "git_blob" in row:
        assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == row["git_blob"]
    return raw

def current_report(label, original, blocks, report):
    path = ROOT / OWNER_PATHS[label]
    track(report, path)
    raw = path.read_bytes()
    start = raw.index(b"#[derive(Clone, Debug, Eq, PartialEq)]\npub struct CompactionLossReportV2 {")
    end = raw.index(b"#[derive(Clone, Debug, Eq, PartialEq)]\npub struct QualifiedCompactionCandidateV2 {", start)
    region = raw[start:end]
    native_at = region.index(b'    #[cfg(feature = "hia-native")]\n    pub fn validate')
    compute_at = region.index(b"    #[must_use]\n    pub fn compute_digest", native_at)
    restored = region[:native_at] + region[compute_at:]
    guard = b'    #[cfg(not(feature = "hia-native"))]\n'
    assert restored.count(guard) == 1
    assert restored.replace(guard, b"", 1) == original, "original complete report/default method/digest changed"
    authority = b"        if self.authority.grants_any() {"
    original_tail = original[original.index(authority):original.index(b"    #[must_use]")]
    native_method = region[native_at:compute_at]
    assert native_method[native_method.index(authority):] == original_tail
    for name in ("errors", "domain", "push_u64"):
        assert raw.count(blocks[label + "_" + name]) == 1, (label, name)
    return region

def write_materialized(directory, sources, report):
    rows = []
    for name, raw in sources.items():
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        assert path.read_bytes() == raw
        rows.append(track(report, path))
    return rows

def frozen_sources(work, report):
    path = FIXTURE / "manifest.json"
    track(report, path)
    raw_manifest = path.read_bytes()
    assert hashlib.sha256(raw_manifest).hexdigest() == MANIFEST_SHA256
    manifest = json.loads(raw_manifest)
    assert manifest["schema"] == "hia.compact-loss-original-freeze.v1"
    assert (manifest["source_commit"], manifest["source_tree"]) == (REVISION, TREE)
    assert manifest["historical_qualification_transferred"] is False
    assert manifest["qualification_executed"] is False
    assert len(manifest["files"]) == 24 and len(manifest["slices"]) == 9
    commit = frozen_row(manifest["commit_record"], report)
    assert commit == git("commit", REVISION)
    assert hashlib.sha1(b"commit " + str(len(commit)).encode() + b"\0" + commit).hexdigest() == REVISION
    assert commit.splitlines()[0] == ("tree " + TREE).encode()
    files = {}
    for row in manifest["files"]:
        assert row["mode"] == "100644"
        raw = frozen_row(row, report)
        assert git("-t", REVISION + ":" + row["source_path"]) == b"blob\n"
        assert raw == git("blob", REVISION + ":" + row["source_path"])
        assert row["source_path"] not in files
        files[row["source_path"]] = raw
    blocks = {}
    for row in manifest["slices"]:
        raw = frozen_row(row, report)
        assert raw == files[row["source_path"]][row["byte_start"]:row["byte_end"]]
        assert row["name"] not in blocks
        blocks[row["name"]] = raw
    for name in ("bounded", "identity", "fixed", "digest"):
        path = "codex-rs/hepta-types/src/" + name + ".rs"
        track(report, ROOT / path)
        assert (ROOT / path).read_bytes() == files[path], "primitive source changed"
    current_blocks = {label: current_report(label, blocks[label + "_loss_report"], blocks, report)
                      for label in OWNER_PATHS}
    directory = work / "original-source"
    directory.mkdir()
    materialized = {"types/" + name + ".rs": files["codex-rs/hepta-types/src/" + name + ".rs"]
                    for name in ("bounded", "identity", "fixed", "digest")}
    materialized["lane_c.rs"] = (b"use std::fmt;\nuse std::error::Error as StdError;\n"
                                 + blocks["lane_c_errors"])
    for label in OWNER_PATHS:
        materialized[label + ".rs"] = (IMPORTS + blocks[label + "_domain"]
            + blocks[label + "_loss_report"] + blocks[label + "_errors"] + blocks[label + "_push_u64"])
    for name, target in WRAPPERS.items():
        wrapper = FIXTURE / name
        track(report, wrapper)
        materialized[target] = wrapper.read_bytes()
    rows = write_materialized(directory, materialized, report)
    track(report, FIXTURE / "driver_admission.rs.txt")
    report["original_source_authority"] = manifest
    report["original_materialization"] = {
        "files": rows, "exact_original_complete_report_structs_and_impls": True,
        "exact_original_error_enums_and_helpers": True, "real_primitive_sources": True,
        "unchanged_default_validate_authority_tail_and_digest_verified": True,
        "digest_computations": "Unmodified original Digest32 and complete real sha2 implementation",
        "scope": "Both whole report types and their full original validation Results. Full owners are separate gates.",
        "authority_boundary": "Only actual sealed DENY_ALL can be constructed.",
    }
    return directory, files["codex-rs/Cargo.lock"], blocks, current_blocks

def python_closure(starts):
    pending = list(starts)
    seen = set()
    while pending:
        path = pending.pop().resolve(strict=True)
        if path in seen:
            continue
        seen.add(path)
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [item.name for item in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for name in names:
                local = HERE / (name.replace(".", "/") + ".py")
                if local.is_file() and local not in seen:
                    pending.append(local)
    return seen

def prepare(args, work, report):
    native = args.library_dir.resolve(strict=True)
    native_inputs(native / "network_host.so", ROOT / "hia/network_host.hepta", args.build_profile, report)
    build = json.loads((native / "build.json").read_bytes())
    assert MODULE in build["modules"]
    contract_path = ROOT / "hia/compact_loss_accounting.buffer_contract.json"
    track(report, contract_path)
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.compact-loss-accounting-buffer-contract.v1"
    assert contract["module"] == MODULE and contract["borrowed_buffer_capacity"] == 1048576
    assert (contract["reference"]["revision"], contract["reference"]["tree"]) == (REVISION, TREE)
    assert hashlib.sha256((FIXTURE / "manifest.json").read_bytes()).hexdigest() == contract["reference"]["manifest_sha256"]
    kernel = track(report, ROOT / "hia/compact_loss_accounting.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    assert (contract["request"]["bytes"], contract["reply"]["bytes"], contract["workspace_bytes"]) == (128, 160, 0)
    seen = set()
    for row in contract["qualification_inputs"]:
        assert set(row) == {"path", "bytes", "sha256", "git_blob"}
        assert row["path"] not in seen
        seen.add(row["path"])
        raw = checked_row(ROOT, row, report).read_bytes()
        assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == row["git_blob"]
    required = {
        "hia/tests/compact_loss_accounting_repo.py", "hia/tests/test_compact_loss_accounting_abi.py",
        "hia/tests/compact_loss_accounting_cases.py", "hia/tests/compact_loss_accounting_protocol.py",
        "hia/tests/compact_loss_accounting_reply_mutations.py", "hia/tests/borrowed_over_capacity_probe.py",
        "codex-rs/hepta-compact-engine/src/loss_accounting_native.rs",
        "codex-rs/hepta-compact-engine/src/loss_accounting_native_tests.rs",
        "codex-rs/hepta-compact-engine/src/lib.rs", "codex-rs/hepta-compact-engine/Cargo.toml",
        "codex-rs/utils/hia-native/src/compact_loss_accounting.rs",
        "codex-rs/utils/hia-native/src/lib.rs", "codex-rs/utils/hia-native/src/borrowed.rs",
        "codex-rs/utils/hia-native/build.rs",
        "codex-rs/utils/hia-native/Cargo.toml", *OWNER_PATHS.values(),
        *{"hia/tests/fixtures/compact_loss_accounting/" + name for name in
          (*WRAPPERS, "driver_admission.rs.txt", "manifest.json", "source_commit.txt")},
    }
    assert required <= seen, sorted(required - seen)
    for path in python_closure([Path(__file__), HERE / "test_compact_loss_accounting_abi.py"]):
        assert str(path.relative_to(ROOT)) in seen, path
        track(report, path)
    rustc, env = compiler(args.rustc, work, report)
    host = "x86_64-unknown-linux-gnu"
    before = original_toolchain_snapshot(Path(rustc), host, report, record_inputs=True)
    before_path = work / "original-toolchain-before.json"
    before_path.write_text(json.dumps(before, indent=2) + "\n")
    report["original_toolchain"] = {"before": track(report, before_path), "unchanged": False}
    oracle, lock, blocks, current_blocks = frozen_sources(work, report)
    dep_fixture = work / "dependency-authority"
    dep_fixture.mkdir()
    lock_path = dep_fixture / "original_Cargo.lock"
    lock_path.write_bytes(lock)
    lock_row = track(report, lock_path)
    assert lock_row["sha256"] == ORIGINAL_LOCK_SHA256
    locked = {(row["name"], row["version"]): row for row in tomllib.loads(lock.decode())["package"]}
    packages = []
    for name, version in ORIGINAL_PACKAGES.items():
        row = locked[(name, version)]
        assert row["source"] == REGISTRY
        packages.append({"name": name, "version": version, "checksum": row["checksum"]})
    if args.require_sha2_custody:
        assert os.environ.get(CUSTODY_ENV), "explicit locked sha2 custody required; no Cargo fallback"
    report["dependency_mode"] = {
        "explicit_original_custody": bool(os.environ.get(CUSTODY_ENV)),
        "require_custody": args.require_sha2_custody, "original_lock_sha256": ORIGINAL_LOCK_SHA256,
        "original_packages_checked_against_this_lock": packages,
        "no_native_qualification_transferred": True,
    }
    sha2, deps = prepare_sha2(work, Path(rustc), host, dep_fixture,
        {"original_cargo_lock": lock_row, "sha2_packages": packages}, report,
        original_lock_sha256=ORIGINAL_LOCK_SHA256)
    libraries = []
    for filename, symbol in (("compact_loss_accounting.so", "f0"),
                             ("libcodex_hia_compact_loss_accounting.so", "codex_hia_compact_loss_accounting")):
        libraries.append(dict(track(report, native / filename), symbol=symbol))
    report["qualification_inputs"] = contract["qualification_inputs"]
    return dict(rustc=rustc, env=env, oracle=oracle, deps=deps, sha2=sha2,
                libraries=libraries, native=native, toolchain_before=before,
                host=host, contract=contract, blocks=blocks, current_blocks=current_blocks)

def compile_originals(spec,work,report):
    output=work/"original-build";output.mkdir();binaries={}
    for name,opt,checks in (("checked","0","yes"),("optimized","2","no")):
        types=output/("libtypes-"+name+".rlib");binary=output/("oracle-"+name)
        common=[spec["rustc"],"--edition=2024","-C","opt-level="+opt,
                "-C","overflow-checks="+checks,"-L","dependency="+str(spec["deps"])]
        command(common+["--crate-name","codex_hepta_types","--crate-type","rlib",
                        spec["oracle"]/"types/lib.rs","--extern","sha2="+str(spec["sha2"]),"-o",types],
                work,"original-types-"+name,report,spec["env"],300)
        command(common+["--crate-name","compact_loss_accounting_original",spec["oracle"]/"main.rs",
                        "--extern","codex_hepta_types="+str(types),"-o",binary],
                work,"original-driver-"+name,report,spec["env"],300)
        binaries[name]=dict(binary=track(report,binary),types=track(report,types),
                            opt_level=opt,overflow_checks=checks)
    report["original_profiles"]=binaries
    return binaries


def callers(spec, work, report, expected):
    current = work / "actual-current-source"
    current.mkdir()
    blocks = spec["blocks"]
    materialized = {}
    for label, region in spec["current_blocks"].items():
        materialized[label + ".rs"] = (IMPORTS + blocks[label + "_domain"] + region
            + blocks[label + "_errors"] + blocks[label + "_push_u64"])
    for name in ("main.rs", "lane_c.rs"):
        materialized[name] = (spec["oracle"] / name).read_bytes()
    native_source = ROOT / "codex-rs/hepta-compact-engine/src/loss_accounting_native.rs"
    source_row = track(report, native_source)
    production = native_source.read_bytes()
    appendix = (FIXTURE / "driver_admission.rs.txt").read_bytes()
    materialized["loss_accounting_native.rs"] = production + b"\n" + appendix
    assert materialized["loss_accounting_native.rs"][:len(production)] == production
    copied = write_materialized(current, materialized, report)
    bridge_source = ROOT / "codex-rs/utils/hia-native/src/lib.rs"
    for path in (
        bridge_source, spec["native"] / "libcodex_hia_compact_loss_accounting.a",
        ROOT / "codex-rs/utils/hia-native/src/borrowed.rs",
        ROOT / "codex-rs/utils/hia-native/src/compact_loss_accounting.rs",
    ):
        track(report, path)
    results = {}
    from compact_loss_accounting_protocol import split_records
    for name, row in report["original_profiles"].items():
        verify(row["binary"])
        verify(row["types"])
        bridge = work / ("libcodex_utils_hia_native-" + name + ".rlib")
        binary = work / ("actual-caller-" + name)
        common = [spec["rustc"], "--edition=2024", "-C", "opt-level=" + row["opt_level"],
                  "-C", "overflow-checks=" + row["overflow_checks"],
                  "-L", "dependency=" + str(spec["deps"])]
        command(common + ["--crate-name", "codex_utils_hia_native", "--crate-type", "rlib",
            "--cfg", 'feature="hia-native"', "--cfg", 'feature="compact-loss-accounting"',
            bridge_source, "-L", "native=" + str(spec["native"]),
            "-l", "static=codex_hia_compact_loss_accounting", "-o", bridge],
            work, "actual-bridge-" + name, report, spec["env"], 300)
        track(report, bridge)
        command(common + ["--crate-name", "compact_loss_accounting_actual_caller",
            "--cfg", 'feature="hia-native"', current / "main.rs",
            "--extern", "codex_hepta_types=" + row["types"]["path"],
            "--extern", "codex_utils_hia_native=" + str(bridge),
            "-L", "native=" + str(spec["native"]), "-o", binary],
            work, "actual-caller-compile-" + name, report, spec["env"], 300)
        track(report, binary)
        result = command([binary, "whole"], work, "actual-caller-run-" + name, report,
                         spec["env"], 60, stdin=work / "whole-object-input.bin")
        assert result.read_bytes() == expected, "complete report, digest or original Result differs"
        admission = command([binary, "admission"], work, "actual-admission-run-" + name, report,
                            spec["env"], 60, stdin=work / "typed-admission-input.bin")
        admission_rows = split_records(admission.read_bytes())
        assert len(admission_rows) == report["typed_admission"]["cases"]
        results[name] = dict(passed=True, binary=identity(binary), bridge=identity(bridge),
            complete_stream_bytes=len(expected), complete_stream_sha256=hashlib.sha256(expected).hexdigest(),
            coordinated_admission_cases=len(admission_rows), admission_output=identity(admission))
    report["actual_current_source"] = copied
    report["actual_native_admission_source"] = dict(original=source_row,
        appended_test_bytes=1 + len(appendix), production_prefix_byte_identical=True,
        appended_test_sha256=hashlib.sha256(b"\n" + appendix).hexdigest())
    report["actual_safe_caller_profiles"] = results
    report["caller_scope"] = (
        "Exact current whole legacy/durable report structs and methods, complete original errors, "
        "authority tail and SHA2 digest through the actual safe bridge and new native adapter. "
        "Both checked and optimized profiles compare every report field and full Result. "
        "The native decoder is unmodified with an appended test-only admission probe. "
        "Actual owner crate tests and product execution are separate gates; no such result is inferred.")

def run(args,execute):
    destination=args.report.resolve();work=destination.with_suffix(".originals")
    assert not destination.exists() and not work.exists()
    assert not destination.is_relative_to(ROOT) and not work.is_relative_to(ROOT)
    work.mkdir(parents=True)
    report=dict(schema="codex.hia.compact-loss-accounting-abi.v1",passed=False,inputs={},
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
