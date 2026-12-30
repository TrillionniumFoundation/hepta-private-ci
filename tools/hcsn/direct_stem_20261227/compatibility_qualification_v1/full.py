"""Fixed six-forward qualification, no optimization or old-checkpoint relabeling."""
from copy import deepcopy
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback

import numpy as np
import torch

from ...foundation_20261227.artifacts import read_manifest, write_checkpoint
from ..consumer import inspect_direct_stem_manifest, verify_direct_stem_archive
from ..program import build, tensor_specs
from ..session_state_v1 import save_snapshot
from ..source_profiles import LEGACY_PROFILE
from .evidence import EXPECTED, bounded, canonical, digest
from .model_checks import (Meter, call, compare, inputs_and_state, load_bound, make_binding,
                           need, parameter_digest)
from .rejections import run_rejections
from .source_admission import run as check_import_admission


def child_resume(args, evidence, request):
    pin = evidence.json("private/resume_request.json", request)
    out = evidence.root / "resume_child"
    entry = Path(__file__).with_name("qualify.py")
    argv = [sys.executable, "-B", str(entry), "--mode", "resume", "--repo", args.repo,
            "--output", str(out), "--source-freeze", args.source_freeze,
            "--freeze-sha", args.freeze_sha, "--request", str(evidence.root/pin["path"]),
            "--request-sha", pin["sha256"]]
    stdout = stderr = process = None
    code = None
    primary = None
    secondary = []

    def attempt(label, function):
        try:
            return function()
        except BaseException as error:
            secondary.append((label, error))
            return None

    def error_record(error):
        return dict(type=type(error).__name__, message=str(error),
                    traceback="".join(traceback.format_exception(
                        type(error), error, error.__traceback__)))

    try:
        stdout = (evidence.root/"child.stdout.log").open("xb")
        stderr = (evidence.root/"child.stderr.log").open("xb")
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr)
        evidence.event("resume_child_launch", dict(pid=process.pid, argv=argv))
        code = process.wait(timeout=min(60., evidence.remaining()))
    except BaseException as error:
        primary = error
    finally:
        if primary is not None and process is not None:
            # Popen.kill is a no-op for an already reaped child. A kill failure
            # must not prevent the one original five-second cleanup wait.
            attempt("child.kill", process.kill)
            attempt("child.wait_cleanup", lambda: process.wait(timeout=5.))
        for label, stream in (("stdout", stdout), ("stderr", stderr)):
            if stream is not None:
                attempt(label+".flush", stream.flush)
                attempt(label+".fsync", lambda stream=stream: os.fsync(stream.fileno()))
                attempt(label+".close", stream.close)
        evidence.live["resume_child_lifecycle"] = dict(
            pid=None if process is None else process.pid,
            direct_child_returncode=None if process is None else process.returncode,
            primary=None if primary is None else error_record(primary),
            secondary_errors=[dict(operation=label, error=error_record(error))
                              for label, error in secondary],
            whole_tree_termination_confirmed_by_this_function=False)
    if primary is not None:
        raise primary
    if secondary:
        raise secondary[0][1]
    data = bounded(out/"QUALIFICATION.json")
    child = json.loads(data)
    evidence.event("resume_child_result", dict(exit_code=code, bytes=len(data), sha256=digest(data)))
    need(code == 0 and child["passed"], "fresh child qualification")
    need(child["result"]["pid"] == process.pid, "observed child PID")
    records = {r["path"]: r for r in child["evidence"]["artifacts"]}
    pin = records["private/resumed_suffix.npz"]
    raw = bounded(out/"private/resumed_suffix.npz")
    need(len(raw) == pin["bytes"] and digest(raw) == pin["sha256"], "child output identity")
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        values = {name: archive[name].copy() for name in archive.files}
    return child, values


def legacy_manifest(args, evidence):
    if args.legacy_manifest is None:
        return dict(available=False, status="not_supplied", payload_verified=False,
                    execution_admitted=False)
    data = bounded(args.legacy_manifest)
    need(digest(data) == args.legacy_manifest_sha, "historical manifest input identity")
    directory = evidence.root/"private/legacy_manifest_only"
    evidence.put("private/legacy_manifest_only/manifest.json", data)
    report = inspect_direct_stem_manifest(directory)
    need(report["source_profile_id"] == LEGACY_PROFILE, "real legacy profile required")
    evidence.event("historical_manifest_only", report)
    return dict(available=True, source_path=args.legacy_manifest, source_sha256=digest(data),
                report=report, payload_verified=False, execution_admitted=False)


def run(args, evidence):
    rng = torch.random.get_rng_state().clone()
    historical = legacy_manifest(args, evidence)
    meter = Meter()
    evidence.live["meter"] = meter.totals
    checkpoint = evidence.root/"private/current_checkpoint"
    evidence.remaining()
    evidence.event("build_enter", dict(preset="smoke", chunk_mib=1))
    manifest = build("smoke", checkpoint, chunk_mib=1)
    evidence.event("build_complete", dict(counts=manifest["counts"],
                   manifest_sha256=digest(bounded(checkpoint/"manifest.json"))))
    manifest_check = inspect_direct_stem_manifest(checkpoint)
    archive_check = verify_direct_stem_archive(checkpoint)
    model, loaded, inventory = load_bound(checkpoint, "initial_loader", meter, evidence)
    import_admission = check_import_admission(model, meter, evidence, args.repo)
    parameter_before = parameter_digest(model)
    inputs, initial = inputs_and_state()
    initial_sha = digest(np.stack([[b.numpy(), a.numpy()] for b, a in initial]).tobytes())
    inputs_sha = digest(inputs.tobytes())
    evidence.arrays("full_inputs_and_initial_state.npz", dict(
        inputs=inputs, initial=np.stack([[b.numpy(), a.numpy()] for b, a in initial])))
    sequential, _ = call(model, inputs, initial, meter, evidence, "full_sequential")
    parallel, _ = call(model, inputs, initial, meter, evidence, "full_parallel", "parallel")
    comparison_parallel = compare(parallel, sequential)
    evidence.event("parallel_comparison", comparison_parallel)
    need(comparison_parallel["passed"], "parallel versus sequential")
    prefix, state = call(model, inputs[:, :2].copy(), initial, meter, evidence, "prefix")
    binding = make_binding(model, loaded)
    snapshot = evidence.root/"private/state_after_2.npz"
    b, ready = prefix["state"][:, 0].copy(), prefix["state"][:, 1].copy()
    snapshot_receipt = save_snapshot(snapshot, b, ready, next_event_index=2, binding=binding)
    evidence.event("state_export", snapshot_receipt)
    suffix_pin = evidence.arrays("suffix_input.npz", dict(values=inputs[:, 2:].copy()))
    request = dict(parent_pid=os.getpid(), checkpoint=str(checkpoint),
                   snapshot=dict(path=str(snapshot), sha256=snapshot_receipt["snapshot_sha256"]),
                   suffix=dict(path=str(evidence.root/suffix_pin["path"]), sha256=suffix_pin["sha256"]),
                   binding=binding, state_sha256=dict(b=digest(b.tobytes()), ready=digest(ready.tobytes())))
    child, suffix = child_resume(args, evidence, request)
    combined = {key: np.concatenate((prefix[key], suffix[key]), axis=1)
                for key in sequential if key != "state"}
    combined["state"] = suffix["state"]
    evidence.arrays("combined_prefix_and_fresh_suffix.npz", combined)
    comparison_resume = compare(combined, sequential)
    evidence.event("resume_comparison", comparison_resume)
    need(comparison_resume["passed"], "fresh state continuation")

    cold, cold_receipt, cold_inventory = load_bound(checkpoint, "cold_original_loader", meter, evidence)
    cold_result, _ = call(cold, inputs, initial, meter, evidence, "cold_original")
    comparison_cold = compare(cold_result, sequential, exact=True)
    evidence.event("cold_comparison", comparison_cold)
    need(comparison_cold["passed"], "cold original equality")

    export = evidence.root/"private/exported_checkpoint"
    parameters = dict(model.named_parameters())
    def fill(spec, offset, count):
        evidence.remaining()
        return parameters[spec.name].detach().cpu().numpy().reshape(-1)[offset:offset+count].copy()
    evidence.event("parameter_export_enter", dict(source="actual loaded CPU parameters"))
    exported_manifest = write_checkpoint(export, tensor_specs(model.config), fill,
                                        metadata=deepcopy(manifest["metadata"]),
                                        max_chunk_bytes=manifest["max_chunk_bytes"])
    original_payloads = {r["name"]: r["payload_sha256"] for r in manifest["tensors"]}
    exported_payloads = {r["name"]: r["payload_sha256"] for r in exported_manifest["tensors"]}
    evidence.event("parameter_export_complete", dict(
        original_payloads=original_payloads, exported_payloads=exported_payloads,
        payloads_equal=original_payloads == exported_payloads,
        predecessor_manifest_sha256=loaded["manifest_sha256"]))
    need(original_payloads == exported_payloads, "actual parameter export")
    exported_archive = verify_direct_stem_archive(export)
    exported, export_receipt, export_inventory = load_bound(export, "export_loader", meter, evidence)
    export_result, _ = call(exported, inputs, initial, meter, evidence, "cold_export")
    comparison_export = compare(export_result, sequential, exact=True)
    evidence.event("export_comparison", comparison_export)
    need(comparison_export["passed"], "cold exported equality")
    negatives = run_rejections(model, meter, evidence, checkpoint, inputs, initial, snapshot, binding)
    parameter_after = parameter_digest(model)
    need(digest(inputs.tobytes()) == inputs_sha, "input bytes unchanged")
    need(digest(np.stack([[b.numpy(), a.numpy()] for b, a in initial]).tobytes()) == initial_sha,
         "caller initial state unchanged")
    need(parameter_before == parameter_after, "original parameters unchanged")
    need(torch.equal(rng, torch.random.get_rng_state()), "parent RNG unchanged")
    total = {key: meter.totals[key] + child["result"]["meter"]["totals"][key] for key in EXPECTED}
    need(total == EXPECTED, "six-forward actual work contract")
    meter.detach()
    loader_count = sum(row["name"] == "loader_complete" for row in evidence.rows)
    loader_count += child["evidence"]["event_counts"]["loader_complete"]
    assigned = sum(r["assigned_scalars"] for r in [loaded, cold_receipt, export_receipt,
                                                   child["result"]["loader"]])
    need(loader_count == 4 and assigned == 4*37212, "actual loader and assignment count")
    report = dict(schema="hepta.direct-stem.compatibility.smoke.v1", passed=True,
                  qualification_scope="current V2 load/state/export; historical manifest coverage separate",
                  parent_pid=os.getpid(), child_pid=child["result"]["pid"],
                  historical_manifest=historical, historical_payload_qualified=False,
                  current_manifest_check=manifest_check, current_archive_check=archive_check,
                  exported_archive_check=exported_archive, inventory=inventory,
                  load_receipts=[loaded, cold_receipt, export_receipt],
                  extra_inventories=[cold_inventory, export_inventory],
                  original_parameters_before=parameter_before, original_parameters_after=parameter_after,
                  comparisons=dict(parallel=comparison_parallel, resumed=comparison_resume,
                                   cold_original=comparison_cold, cold_export=comparison_export),
                  state_export=snapshot_receipt, child=child, rejections=negatives,
                  import_admission=import_admission, total_rejection_cases=25,
                  parent_meter=meter.snapshot(), combined_meter=total,
                  expected_meter=EXPECTED, actual_loader_calls=loader_count, assigned_scalars=assigned,
                  input_sha256=inputs_sha, initial_state_sha256=initial_sha,
                  input_and_initial_state_unchanged=True,
                  model_parameter_export_calls=1, analytic_build_calls=1,
                  cpu_rng_unchanged=True, optimizer_steps=0, backward_calls=0,
                  native_calls=0, quality_claim=False, cross_profile_equivalence_claim=False,
                  cost_scope="Dense linear MAC and cell-coordinate counts exclude nonlinear ops, imports, IO and hashing.")
    return report
