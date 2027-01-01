"""Current-locked comparison against complete original LocalShadow modules.

This gate builds the frozen original and actual safe caller independently. It
does not build HIA or provide a host fallback for validation or selection.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import traceback

from prompt_portfolio_selection_compile_originals import identity, verify
from prompt_portfolio_selection_dependencies import dependencies
from prompt_portfolio_selection_repo import checked_row, command, compiler, track
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FIXTURE = HERE / "fixtures/prompt_local_shadow"
REVISION = "bf2a4dcaccf34248cd1da43606d7b14b2b3bf6d4"
TREE = "17bea794b8fe9e3c3551036877563f9312558910"
MODULE = "prompt_local_shadow"
ENCODING_MODULE = "prompt_local_shadow_encoding"
SHA2_CUSTODY = "HIA_PROMPT_LOCAL_SHADOW_SHA2_CUSTODY"


def git(kind, spelling):
    result = subprocess.run(["git", "-C", str(ROOT), "cat-file", kind, spelling],
                            capture_output=True, timeout=60)
    assert result.returncode == 0, (kind, spelling, result.stderr.decode(errors="replace"))
    return result.stdout


def frozen_sources(work, report):
    path = FIXTURE / "manifest.json"
    track(report, path)
    manifest = json.loads(path.read_bytes())
    assert manifest["schema"] == "codex.hia.prompt-local-shadow-original.v1"
    assert (manifest["revision"], manifest["tree"]) == (REVISION, TREE)
    assert manifest["original_usize_bits"] == 64
    raw_commit = checked_row(ROOT, manifest["original_commit"], report).read_bytes()
    assert git("-t", REVISION) == b"commit\n"
    assert raw_commit == git("commit", REVISION)
    assert hashlib.sha1(b"commit " + str(len(raw_commit)).encode() + b"\0" + raw_commit).hexdigest() == REVISION
    assert raw_commit.splitlines()[0] == ("tree " + TREE).encode()
    files = {}
    for name, row in manifest["files"].items():
        raw = checked_row(ROOT, row, report).read_bytes()
        assert git("-t", REVISION + ":" + row["source_path"]) == b"blob\n"
        assert git("blob", REVISION + ":" + row["source_path"]) == raw
        assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == row["source_git_blob"]
        files[name] = raw
    blocks = {}
    for name, row in manifest["blocks"].items():
        raw = checked_row(ROOT, row, report).read_bytes()
        assert raw == files[row["file"]][row["byte_start"]:row["byte_end"]]
        blocks[name] = raw
    assert set(blocks) == {"original_calculate", "original_helpers", "original_candidate"}
    oracle = work / "original-source"
    oracle.mkdir()
    mapping = {
        "local_shadow.rs": files["local_shadow"],
        "local_shadow_validation.rs": files["validation"],
        "local_shadow_digest.rs": files["digest"],
        "original_candidate.rs": blocks["original_candidate"],
        "types/bounded.rs": files["types_bounded"],
        "types/fixed.rs": files["types_fixed"],
        "types/identity.rs": files["types_identity"],
        "types/digest.rs": files["types_digest"],
    }
    for source, target in (("local_shadow_oracle_main.rs.txt", "main.rs"),
                           ("local_shadow_oracle_types.rs.txt", "types/lib.rs"),
                           ("local_shadow_oracle_wire.rs.txt", "wire.rs")):
        wrapper = FIXTURE / source
        track(report, wrapper)
        mapping[target] = wrapper.read_bytes()
    materialized = []
    for name, raw in mapping.items():
        target = oracle / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        assert target.read_bytes() == raw
        materialized.append(track(report, target))
    for name in ("tests", "caller_tests"):
        source = ROOT / manifest["files"][name]["source_path"]
        track(report, source)
        assert source.read_bytes() == files[name], "original consumer tests changed"
    for name in ("types_bounded", "types_fixed", "types_identity", "types_digest"):
        source = ROOT / manifest["files"][name]["source_path"]
        track(report, source)
        assert source.read_bytes() == files[name], "current complete type module differs from the frozen oracle"
    current_owner = ROOT / "codex-rs/hepta-prompt-optimizer/src/lib.rs"
    track(report, current_owner)
    assert current_owner.read_bytes().count(blocks["original_candidate"]) == 1
    report["original_source_authority"] = manifest
    report["original_materialized_inputs"] = materialized
    report["current_complete_type_modules_equal_frozen"] = True
    return oracle, files["lock"]


def standard_dependencies(work, rustc, env, original_lock, report):
    if SHA2_CUSTODY not in os.environ:
        # Preserve the existing current-candidate, offline source producer.
        return dependencies(work, rustc, env, original_lock, report,
                            track=track, command=command)
    if not os.environ[SHA2_CUSTODY]:
        raise ValueError("an explicitly selected dependency custody directory is empty")
    from intuition_request_admission_oracle import original_toolchain_snapshot
    from prompt_local_shadow_encoding_dependency_custody import admit_sha2_custody
    from prompt_local_shadow_encoding_oracle import FIXTURE as encoding_fixture, admit_originals

    for name in (
        "intuition_request_admission_cases.py", "intuition_request_admission_dependencies.py",
        "intuition_request_admission_oracle.py", "prompt_local_shadow_encoding_cases.py",
        "prompt_local_shadow_encoding_dependencies.py",
        "prompt_local_shadow_encoding_dependency_custody.py", "prompt_local_shadow_encoding_oracle.py",
    ):
        track(report, HERE / name)
    manifest = admit_originals(report)
    if (encoding_fixture / "original_Cargo.lock").read_bytes() != original_lock:
        raise ValueError("encoding and selection original dependency locks differ")
    host = "x86_64-unknown-linux-gnu"
    before = original_toolchain_snapshot(rustc, host, report, record_inputs=True)
    before_path = work / "original-toolchain-before.json"
    before_path.write_text(json.dumps(before, indent=2, sort_keys=True) + "\n")
    report["original_toolchain"] = {"before": track(report, before_path), "unchanged": False}
    # An explicit rejected custody input cannot enter the source-build branch.
    sha2, directory = admit_sha2_custody(
        Path(os.environ[SHA2_CUSTODY]), work, rustc, host, encoding_fixture, manifest, report,
    )
    rows = [track(report, path) for path in sorted(directory.iterdir())]
    report["original_dependency_inputs"] = rows
    return directory, sha2, rows


def recheck_standard_toolchain(work, report):
    if "original_toolchain" not in report:
        return
    from intuition_request_admission_oracle import original_toolchain_snapshot

    before_row = report["original_toolchain"]["before"]
    before = json.loads(Path(before_row["path"]).read_bytes())
    after = original_toolchain_snapshot(
        Path(before["compiler"]["path"]), before["host"], report, record_inputs=False,
    )
    after_path = work / "original-toolchain-after.json"
    after_path.write_text(json.dumps(after, indent=2, sort_keys=True) + "\n")
    report["original_toolchain"].update(
        after=track(report, after_path), unchanged=before == after,
    )
    if before != after:
        raise ValueError("the original compiler or complete standard library changed")


def prepare(args, work, report):
    native = args.library_dir.resolve(strict=True)
    native_inputs(native / "network_host.so", ROOT / "hia/network_host.hepta",
                  args.build_profile, report)
    build = json.loads((native / "build.json").read_bytes())
    assert {MODULE, ENCODING_MODULE} <= set(build["modules"])
    contract_path = ROOT / "hia/prompt_local_shadow.buffer_contract.json"
    track(report, contract_path)
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.prompt-local-shadow-buffer-contract.v1"
    assert contract["module"] == MODULE and contract["borrowed_buffer_capacity"] == 1_048_576
    assert contract["reference"]["revision"] == REVISION and contract["reference"]["tree"] == TREE
    kernel = track(report, ROOT / "hia/prompt_local_shadow.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    seen = set()
    for row in contract["qualification_inputs"]:
        assert row["path"] not in seen
        seen.add(row["path"])
        checked_row(ROOT, row, report)
    assert seen
    for name in (
        "prompt_local_shadow_repo.py", "test_prompt_local_shadow_abi.py",
        "prompt_local_shadow_cases.py", "prompt_local_shadow_protocol.py",
        "prompt_portfolio_selection_repo.py", "prompt_portfolio_selection_dependencies.py",
        "prompt_portfolio_selection_compile_originals.py", "test_prompt_portfolio_selection_abi.py",
        "test_network_host_abi.py",
    ):
        track(report, HERE / name)
    rustc, env = compiler(args.rustc, work, report)
    oracle, original_lock = frozen_sources(work, report)
    deps, sha2, dependency_inputs = standard_dependencies(work, rustc, env, original_lock, report)
    libraries = []
    for filename, symbol in (("prompt_local_shadow.so", "f0"),
                             ("libcodex_hia_prompt_local_shadow.so", "codex_hia_prompt_local_shadow")):
        libraries.append(dict(track(report, native / filename), symbol=symbol))
    report["qualification_inputs"] = contract["qualification_inputs"]
    report["library_dir"] = str(native)
    return dict(rustc=rustc, env=env, oracle=oracle, deps=deps, sha2=sha2,
                dependency_inputs=dependency_inputs, libraries=libraries, native=native)


def compile_originals(spec, work, report):
    output = work / "original-build"
    output.mkdir()
    binaries = {}
    for name, opt, checks in (("checked", "0", "yes"), ("optimized", "2", "no")):
        types = output / ("libtypes-" + name + ".rlib")
        binary = output / ("oracle-" + name)
        common = [spec["rustc"], "--edition=2024", "-C", "opt-level=" + opt,
                  "-C", "overflow-checks=" + checks, "-L", "dependency=" + str(spec["deps"])]
        command(common + ["--crate-name", "codex_hepta_types", "--crate-type", "rlib",
                          spec["oracle"] / "types/lib.rs", "--extern", "sha2=" + str(spec["sha2"]),
                          "-o", types], work, "original-types-" + name, report, spec["env"], 300)
        command(common + ["--crate-name", "prompt_local_shadow_original", spec["oracle"] / "main.rs",
                          "--extern", "codex_hepta_types=" + str(types), "-o", binary],
                work, "original-driver-" + name, report, spec["env"], 300)
        binaries[name] = dict(binary=track(report, binary), types=track(report, types),
                              opt_level=opt, overflow_checks=checks)
    report["original_profiles"] = binaries
    return binaries


def callers(spec, work, report, expected):
    current = work / "actual-current-source"
    current.mkdir()
    source_dir = ROOT / "codex-rs/hepta-prompt-optimizer/src"
    copied = []
    for path in sorted(source_dir.glob("local_shadow*.rs")):
        track(report, path)
        destination = current / path.name
        shutil.copyfile(path, destination)
        assert destination.read_bytes() == path.read_bytes()
        copied.append(track(report, destination))
    for path in (spec["oracle"] / "main.rs", spec["oracle"] / "wire.rs",
                 spec["oracle"] / "original_candidate.rs"):
        destination = current / path.name
        shutil.copyfile(path, destination)
        assert destination.read_bytes() == path.read_bytes()
        copied.append(track(report, destination))
    bridge_source = ROOT / "codex-rs/utils/hia-native/src/lib.rs"
    archive = spec["native"] / "libcodex_hia_prompt_local_shadow.a"
    encoding_archive = spec["native"] / "libcodex_hia_prompt_local_shadow_encoding.a"
    for path in (bridge_source, archive, ROOT / "codex-rs/utils/hia-native/src/borrowed.rs",
                 ROOT / "codex-rs/utils/hia-native/src/prompt_local_shadow.rs", encoding_archive,
                 ROOT / "codex-rs/utils/hia-native/src/prompt_local_shadow_encoding.rs"):
        track(report, path)
    results = {}
    for name, row in report["original_profiles"].items():
        verify(row["binary"])
        verify(row["types"])
        bridge = work / ("libcodex_utils_hia_native-" + name + ".rlib")
        binary = work / ("actual-caller-" + name)
        common = [spec["rustc"], "--edition=2024", "-C", "opt-level=" + row["opt_level"],
                  "-C", "overflow-checks=" + row["overflow_checks"],
                  "-L", "dependency=" + str(spec["deps"])]
        command(common + ["--crate-name", "codex_utils_hia_native", "--crate-type", "rlib",
                          "--cfg", 'feature="hia-native"', "--cfg", 'feature="prompt-local-shadow"',
                          "--cfg", 'feature="prompt-local-shadow-encoding"',
                          bridge_source, "-L", "native=" + str(spec["native"]),
                          "-l", "static=codex_hia_prompt_local_shadow",
                          "-l", "static=codex_hia_prompt_local_shadow_encoding", "-o", bridge],
                work, "actual-bridge-" + name, report, spec["env"], 300)
        track(report, bridge)
        command(common + ["--crate-name", "prompt_local_shadow_actual_caller",
                          "--cfg", 'feature="hia-native"', current / "main.rs",
                          "--extern", "codex_hepta_types=" + row["types"]["path"],
                          "--extern", "codex_utils_hia_native=" + str(bridge),
                          "-L", "native=" + str(spec["native"]), "-o", binary],
                work, "actual-caller-compile-" + name, report, spec["env"], 300)
        track(report, binary)
        result = command([binary], work, "actual-caller-run-" + name, report,
                         spec["env"], 60, stdin=work / "original-input.bin")
        assert result.read_bytes() == expected, "complete actual caller proposal/error stream differs"
        results[name] = dict(passed=True, binary=identity(binary), bridge=identity(bridge),
                             complete_stream_bytes=len(expected),
                             complete_stream_sha256=hashlib.sha256(expected).hexdigest())
    report["actual_current_source"] = copied
    report["actual_safe_caller_native_modules"] = [MODULE, ENCODING_MODULE]
    report["actual_safe_caller_profiles"] = results
    report["caller_scope"] = (
        "Complete current LocalShadow public entry and native adapter through the actual safe FFI bridge; "
        "the selection and canonical-encoding features and their real static archives are both linked. "
        "two Rust profiles compare every full proposal including four original digests, authority and exact errors. "
        "Existing crate suites and added coordinated-reply corruption tests remain separate required owner gates.")


def run(args, execute):
    destination = args.report.resolve()
    work = destination.with_suffix(".originals")
    assert not destination.exists() and not work.exists()
    assert not destination.is_relative_to(ROOT) and not work.is_relative_to(ROOT)
    work.mkdir(parents=True)
    report = dict(schema="codex.hia.prompt-local-shadow-abi.v1", passed=False, inputs={},
                  original_revision=REVISION, original_tree=TREE,
                  whole_product_qualified=False, writer_qualification=False,
                  runtime_agentd_call_claimed=False, machine_code_execution=False,
                  per_buffer_capacity=1_048_576, skipped=0, retries=0,
                  original_rust_execution_timeout_seconds=60)
    started = time.monotonic()
    failure = None
    try:
        spec = prepare(args, work, report)
        binaries = compile_originals(spec, work, report)
        expected = execute(spec, binaries, work, report)
        report["raw_abi_passed"] = True
        callers(spec, work, report, expected)
        report["passed"] = True
    except BaseException as error:
        failure = error
        report.update(passed=False, error_type=type(error).__name__, error=str(error),
                      traceback=traceback.format_exc())
    finally:
        try:
            recheck_standard_toolchain(work, report)
            assert recheck_inputs(report) is True, "source or native input changed"
        except BaseException as error:
            report["input_recheck_failure"] = dict(error_type=type(error).__name__, error=str(error),
                                                    traceback=traceback.format_exc())
            report["passed"] = False
            failure = failure or error
        calls = work / "native-calls.jsonl"
        report["machine_code_execution"] = calls.is_file() and calls.stat().st_size > 0
        report["elapsed_seconds"] = time.monotonic() - started
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("x") as stream:
            stream.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
    if failure is not None:
        raise failure
    print(json.dumps({key: report[key] for key in
                      ("passed", "typed_cases", "native_call_total", "verified_native_calls")}, sort_keys=True))
