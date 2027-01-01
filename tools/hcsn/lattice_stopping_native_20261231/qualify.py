"""One bounded native cohort, with independently durable main/cold processes."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time
import traceback
import zipfile

from . import build, raw
from .records import canonical, identity, phase_records, Recorder, save, sync_directory
from ..lattice_stopping_20261231 import weights

INSTALLATION = dict(
    worker_sha256="a3745b9c1d5814fe0b4511d46a3390560c9a42a7e7fb98d1fcdd8d510240a7cc",
    backend_sha256="5446ab62b956d27670654321afffeedb9d973990ec44dc1453ab16be7b40728c",
    catalog_sha256="e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9")


def now():
    return datetime.now(timezone.utc).isoformat()


def read(path):
    return json.loads(Path(path).read_bytes())


def check_frozen(prepared):
    manifest = read(prepared/"FROZEN.json")
    for relative, expected in manifest.items():
        if identity((prepared/relative).read_bytes()) != expected:
            raise ValueError("frozen input changed: "+relative)
    protocol = read(prepared/"PROTOCOL.json")
    source_root = Path(__file__).resolve().parents[3]
    for relative, expected in manifest.items():
        if relative.startswith("source/"):
            path = source_root/relative.removeprefix("source/")
            if identity(path.read_bytes()) != expected:
                raise ValueError("actual qualifier/runtime source differs: "+relative)
    if protocol["source_id"] != raw.SOURCE_ID or build.source().encode() != Path(raw.__file__).with_name("lattice_stopping.hepta").read_bytes():
        raise ValueError("complete numerical source identity differs")
    return protocol, read(prepared/"CASES.json")


def environment(hepta, protocol):
    hepta = hepta.resolve(strict=True)
    head = subprocess.check_output(["git", "-C", str(hepta), "rev-parse", "HEAD"], text=True).strip()
    tree = subprocess.check_output(["git", "-C", str(hepta), "rev-parse", "HEAD^{tree}"], text=True).strip()
    dirty = subprocess.check_output(["git", "-C", str(hepta), "status", "--porcelain", "--untracked-files=no"], text=True)
    if head != protocol["hepta_pin"] or tree != protocol["hepta_tree"] or dirty:
        raise ValueError("clean exact compiler commit/tree required")
    machine = dict(machine=platform.machine(), system=platform.system(), byteorder=sys.byteorder,
                   python_prefix=platform.python_version())
    if machine != protocol["expected_platform"]:
        raise ValueError("new execution environment requires its own frozen admission")
    raw.hia_loader.load_hia(hepta)
    from hepta.hia_agent_contract import installation_manifest
    actual = installation_manifest()
    if actual != INSTALLATION:
        raise ValueError("actual compiler installation differs")
    return dict(hepta=str(hepta), head=head, tree=tree, tracked_status=dirty, installation=actual,
                environment=machine, python=sys.version, executable=sys.executable)


def preflight(prepared, hepta, output):
    protocol, _ = check_frozen(prepared)
    output.mkdir(parents=True, exist_ok=False)
    admitted = environment(hepta, protocol)
    save(output/"ENVIRONMENT.json", admitted)
    try:
        from hepta.hia_agent_assembly import assemble_program
        core = assemble_program(Path(raw.__file__).with_name("lattice_stopping.hepta").read_text())
        save(output/"CORE.json", core.as_dict())
        result = dict(status="passed", phase="assembly/Core admission only", native_calls=0,
                      source_id=raw.SOURCE_ID, core_identity=identity((output/"CORE.json").read_bytes()),
                      environment=admitted)
        save(output/"RESULT.json", result)
        return result
    except BaseException as error:
        save(output/"FAILURE.json", dict(type=type(error).__name__, error=str(error), traceback=traceback.format_exc(),
                                        native_calls=0))
        raise


def build_count(directory, receipt):
    measurements = read(directory/"measurements.json")
    total = 0
    for role in ("baseline", "candidate"):
        observed = measurements["native_runs"][role]["normal"]
        report = observed["report"]
        if (observed["started"] is not True or observed["termination_confirmed"] is not True
                or type(observed["returncode"]) is not int or observed["returncode"] != 0
                or report["complete"] is not True or type(report["measured_calls"]) is not int
                or report["measured_calls"] != 3 or report["completed_cases"] != 3
                or report["planned_cases"] != 3 or report["repetitions"] != 1 or report["warmup"] != 0
                or report["artifact_sha256"] != receipt["native_image"]["sha256"]
                or len(report["observations"]) != 3 or any(x["mismatch"] for x in report["observations"])
                or canonical([x["values"] for x in report["observations"]]) != canonical([[0], [10], [13]])):
            raise ValueError("actual build/admission ledger differs from the frozen six calls")
        total += report["measured_calls"]
    return total


def sync_tree(directory):
    for path in directory.rglob("*"):
        if path.is_file() and not path.is_symlink():
            with path.open("rb") as stream:
                os.fsync(stream.fileno())
    sync_directory(directory)


def phase(prepared, hepta, output, which):
    protocol, plans = check_frozen(prepared)
    if which not in ("main", "cold"):
        raise ValueError("explicit qualification phase required")
    output.mkdir(parents=True, exist_ok=True)
    target = output/which
    target.mkdir(exist_ok=False)
    admitted = environment(hepta, protocol)
    if shutil.disk_usage(target).free < 64*1024*1024:
        raise RuntimeError("persistent disk reserve too small before starting")
    save(target/"ENVIRONMENT.json", admitted)
    save(target/"PHASE_INTENT.json", dict(phase=which, created_utc=now(), max_attempts=1,
        automatic_replay_permitted=False, protocol=identity((prepared/"PROTOCOL.json").read_bytes()),
        frozen_manifest=identity((prepared/"FROZEN.json").read_bytes())))
    actor, failure = None, None
    cases = plans["main"] if which == "main" else [plans["cold"]]
    start = time.monotonic()
    try:
        actor = raw.NativeStopping(hepta, target/"native")
        if actor.receipt["installation"] != admitted["installation"]:
            raise ValueError("actual built installation differs from environment admission")
        save(target/"RUNTIME.json", dict(id=actor.runtime_id, manifest=actor.runtime_manifest))
        admission_calls = build_count(target/"native", actor.receipt)
        if which == "cold":
            previous = read(output/"main"/"RESULT.json")
            if (previous["runtime_id"] != actor.runtime_id
                    or canonical(previous["image"]) != canonical(actor.receipt["native_image"])
                    or previous["owned"]["complete"] != protocol["main_owned_calls"]):
                raise ValueError("cold image/runtime differs from the completed main instance")
        recorder = Recorder(actor, target/"calls", which, cases)
        for index, case in enumerate(cases, 1):
            head = weights.load_head((prepared/"HEAD-27-2564.json").read_bytes()) if which == "cold" else None
            item = recorder.invoke(case, typed_head=head)
            if item["code"] == 0:
                raw.decode_output(bytes.fromhex(item["after_hex"]))
            if index % 16 == 0 or index == len(cases):
                counts, _ = phase_records(target/"calls", cases, actor.receipt, actor.runtime_id)
                save(target/("PREFIX-"+format(index, "04d")+".json"), dict(counts=counts, created_utc=now(),
                    elapsed_seconds=time.monotonic()-start))
                print(json.dumps(dict(phase=which, owned_completed=index, expected=len(cases))), flush=True)
        save(target/"CALLS.json", actor.calls)
    except BaseException as error:
        failure = error
        try:
            save(target/"FAILURE.json", dict(type=type(error).__name__, error=str(error),
                traceback=traceback.format_exc(), created_utc=now(), automatic_replay_permitted=False))
        except BaseException:
            pass
    finally:
        if actor is not None:
            try:
                actor.close()
            except BaseException as error:
                try:
                    save(target/"CLOSE_FAILURE.json", dict(type=type(error).__name__, error=str(error)))
                except BaseException:
                    pass
                if failure is None:
                    failure = error
    if failure is not None:
        raise failure
    closed = read(target/"native"/"closed.json")
    if closed.get("closed") is not True or closed.get("active") or closed.get("blocked"):
        raise RuntimeError("native owner did not close")
    counts, rows = phase_records(target/"calls", cases, actor.receipt, actor.runtime_id)
    if (counts["complete"] != len(cases) or counts["intents"] != len(cases)
            or counts["unresolved"] or counts["invalid"] or counts["unexpected_intents"]):
        raise RuntimeError("phase has unresolved, invalid or incomplete owned records")
    payloads = {}
    for row in rows:
        payloads.update(row["payloads"])
    save(target/"PAYLOADS.json", payloads)
    statuses = {str(code): sum(row["code"] == code for row in rows) for code in (0, 10, 11, 12, 13)}
    result = dict(schema="hepta.lattice-stopping-native-phase.v1", phase=which, status="passed",
                  owned=counts, actual_native_admission_calls=admission_calls, status_counts=statuses,
                  runtime_id=actor.runtime_id, image=actor.receipt["native_image"],
                  source=actor.receipt["source"], source_id=raw.SOURCE_ID, environment=admitted,
                  elapsed_seconds=time.monotonic()-start, all_actual_buffers_match_frozen_expected=True,
                  owner_closed=True, new_scientific_samples=0, external_actions=0, gpu_calls=0)
    save(target/"RESULT.json", result)
    sync_tree(target)
    return result


def finalize(prepared, output, archive):
    protocol, plans = check_frozen(prepared)
    results = {}
    for name, cases in (("main", plans["main"]), ("cold", [plans["cold"]])):
        result = read(output/name/"RESULT.json")
        receipt = read(output/name/"native"/"build_receipt.json")
        counts, _ = phase_records(output/name/"calls", cases, receipt, result["runtime_id"])
        if canonical(counts) != canonical(result["owned"]) or counts["complete"] != len(cases):
            raise ValueError("retained phase differs from its result")
        if build_count(output/name/"native", receipt) != result["actual_native_admission_calls"]:
            raise ValueError("retained native admission differs")
        closed = read(output/name/"native"/"closed.json")
        if closed.get("closed") is not True or closed.get("active") or closed.get("blocked"):
            raise ValueError("phase owner closure differs")
        results[name] = result
    total = sum(x["owned"]["complete"] for x in results.values())
    admissions = sum(x["actual_native_admission_calls"] for x in results.values())
    if (total != protocol["planned_owned_calls"] or admissions != protocol["planned_native_admission_calls"]
            or results["main"]["runtime_id"] != results["cold"]["runtime_id"]):
        raise ValueError("frozen whole-cohort accounting differs")
    result = dict(schema="hepta.lattice-stopping-native-complete.v1", status="passed",
        actual_owned_native_calls=total, actual_native_admission_calls=admissions,
        actual_total_native_calls=total+admissions, phases=results, source_id=raw.SOURCE_ID,
        runtime_id=results["main"]["runtime_id"], image=results["main"]["image"],
        exact_complete_raw_buffers=True, rejected_output_unchanged=True,
        new_scientific_samples=0, gpu_calls=0, gradient_steps=0, production_adoption=False,
        finite_scope="nine symbolic states and frozen ABI cases; no general machine refinement or task-value claim",
        remaining_scope="external state/event provenance and owner/device transaction not implemented")
    save(output/"RESULT.json", result)
    archive = Path(archive)
    archive.parent.mkdir(parents=True, exist_ok=True)
    paths = []
    for prefix, root in (("prepared", prepared), ("executed", output)):
        paths += [(prefix+"/"+str(p.relative_to(root)), p) for p in root.rglob("*")
                  if p.is_file() and not p.is_symlink() and "__pycache__" not in p.parts]
    manifest = {name: identity(path.read_bytes()) for name, path in sorted(paths)}
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for name, path in sorted(paths):
            bundle.writestr(name, path.read_bytes())
        bundle.writestr("MANIFEST.json", json.dumps(manifest, sort_keys=True, indent=2)+"\n")
    with archive.open("rb") as stream:
        os.fsync(stream.fileno())
    sync_directory(archive.parent)
    return dict(result=result, archive=str(archive), archive_identity=identity(archive.read_bytes()),
                manifest_files=len(manifest))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("preflight", "main", "cold", "finalize"))
    parser.add_argument("--prepared", type=Path, required=True)
    parser.add_argument("--hepta", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    if args.mode == "preflight":
        result = preflight(args.prepared, args.hepta, args.output)
    elif args.mode == "finalize":
        result = finalize(args.prepared, args.output, args.archive)
    else:
        result = phase(args.prepared, args.hepta, args.output, args.mode)
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()

