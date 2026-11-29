"""Same-process owned-CPU entry; real execution requires the final profile seal."""
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
FILE_CAP = 32 << 20


def raw_pin(path, expected):
    with Path(path).open("rb") as stream:
        raw = stream.read(FILE_CAP + 1)
    if len(raw) > FILE_CAP or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("entry source/protocol pin differs")
    return raw


def write(path, value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()+b"\n"
    if len(raw) > FILE_CAP:
        raise ValueError("bounded record overflow")
    with Path(path).open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return dict(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))


def main(config, origin, protocol_sha256):
    """Bootstrap records origin BEFORE download and calls this in the SAME process.

    The unique executor authenticates the original owned h launch/terminal and
    retrieves complete prior artifacts under that same identity before job2.
    """
    protocol_raw = raw_pin(ROOT/"DRIVER_PROTOCOL.json", protocol_sha256)
    protocol = json.loads(protocol_raw)
    if (protocol["status"] != "FROZEN_FOR_ONE_STUDY" or protocol["transport"] is None
            or protocol.get("execution_profile") is None):
        raise ValueError("driver/transport not frozen; no real execution")
    # Authenticate all local code before importing even the authority helper.
    for spec in protocol["local_sources"].values():
        relative=Path(spec["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("flat local authenticated source path required")
        raw_pin(ROOT/relative, spec["sha256"])
    sys.path.insert(0, str(ROOT))
    if "cell_authority" in sys.modules:
        raise ValueError("fresh curated scientific process required before authority import")
    spec=importlib.util.find_spec("cell_authority")
    if spec is None or Path(spec.origin).resolve()!=ROOT/"cell_authority.py":
        raise ValueError("authority pre-import path differs")
    authority = importlib.import_module("cell_authority")
    if Path(authority.__file__).resolve() != ROOT/"cell_authority.py":
        raise ValueError("entry authority module identity differs")
    authority.verify_origin(origin)
    output = Path(config["output"])
    output.mkdir(mode=0o700, exist_ok=False)
    identity = output.stat(); owned = identity.st_dev, identity.st_ino
    job_index = config["job_index"]
    study = hashlib.sha256(b"hepta-fixed-b-cell-study-v1\0"+bytes.fromhex(protocol_sha256)).hexdigest()
    fits = [11,23,37,53,71]
    ledger = dict(study_identity=study, job_index=job_index, parents=[
        dict(fit=fit, state="NOT_RUN", reason="PREFLIGHT_NOT_COMPLETE", attempt_started=False)
        for fit in fits])
    work, preflight, sources, capsules, parents = {}, [], {}, {}, {}
    modules, prior_binding, preflight_qualified = {}, None, False
    stage, completion, error = "SOURCE_AND_PROFILE_QUALIFICATION", "FAILED_OR_UNKNOWN", None
    started_wall = origin["monotonic"]
    write(output/"OWNED_ATTEMPT.json", dict(study_identity=study,job_index=job_index,
        protocol_sha256=protocol_sha256, origin=origin, no_automatic_retry=True))
    journal = output/"JOB_WORK.jsonl"
    with journal.open("xb") as stream:
        stream.flush(); os.fsync(stream.fileno())
    last_cpu = [authority.process_cpu()]
    mode_check = lambda: None

    def costs():
        return dict(cpu_seconds=authority.process_cpu(),
            wall_seconds=time.monotonic()-started_wall,
            cpu_before_download=origin["cpu_before_download"],
            cpu_scope="Cumulative self plus waited children since this scientific process began")

    def budget():
        mode_check()
        now = costs()
        if modules and now["cpu_seconds"]-last_cpu[0] >= 1:
            modules["cell_process"].append(journal,dict(stage=stage,work=work,cost=now))
            last_cpu[0] = now["cpu_seconds"]
        if now["cpu_seconds"] > 480 or now["wall_seconds"] > 540:
            raise TimeoutError("fixed complete-job CPU/wall budget")

    try:
        locations = authority.authenticate(ROOT, Path(config["pinned"]), protocol)
        modules = authority.import_verified(locations)
        admission, io = modules["cell_admission"], modules["cell_io"]
        if type(job_index) is not int or job_index not in (1,2):
            raise ValueError("fixed integer job index")
        if job_index==1 and config.get("previous") is not None:
            raise ValueError("job1 must not carry prior receipt input")
        if protocol["fits"] != fits:
            raise ValueError("fixed all-parent order")
        soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
        if soft != FILE_CAP or hard != FILE_CAP:
            raise ValueError("formal profile must impose32MiB on every scientific file")
        memory = 2 << 30
        current = resource.getrlimit(resource.RLIMIT_AS)
        if any(v != resource.RLIM_INFINITY and v < memory for v in current):
            raise ValueError("inherited address-space profile below frozen2GiB")
        resource.setrlimit(resource.RLIMIT_AS,(memory,memory))
        capsule, mode_check = authority.numeric_profile(modules,Path(config["data"])/"numeric/mxcsr.so",
            protocol["mxcsr_sha256"])
        capsules["before_preflight"] = capsule
        sources["execution_profile"] = modules["cell_profile"].verify(protocol["execution_profile"],
            Path(config["profile_receipt"]),capsule,authority.same_runtime)
        budget()
        staging_pin=config["staging_receipt"]
        staging_raw=authority.read_pin(staging_pin["path"],staging_pin["sha256"],staging_pin["bytes"])
        staging=admission.checked_json(staging_raw,staging_pin["sha256"])
        if (staging["origin"]!=origin or staging["work"]["object_reads"]!=6
                or staging["work"]["member_writes"]!=178):
            raise ValueError("original same-process complete staging receipt differs")
        with (output/"STAGING_RECEIPT.json").open("xb") as stream:
            stream.write(staging_raw);stream.flush();os.fsync(stream.fileno())
        io.sync(output/"STAGING_RECEIPT.json")
        sources["staging_receipt"]={k:staging_pin[k] for k in ("bytes","sha256")}
        sources["transport_objects"] = authority.verify_input_objects(
            Path(config["objects"]), protocol["transport"])
        manifest = json.loads(raw_pin(ROOT/"INPUT_MEMBERS.json",protocol["input_members_sha256"]))
        dataset = Path(config["data"])
        expected = {row["path"] for row in manifest["files"]}
        present = {p.relative_to(dataset).as_posix() for p in dataset.rglob("*") if p.is_file()}
        if len(manifest["files"])!=178 or len(expected)!=178 or expected != present:
            raise ValueError("normalized data directory must contain exactly178 original files")
        for spec in manifest["files"]:
            budget()
            if (dataset/spec["path"]).is_symlink():
                raise ValueError("original input must be a regular owned file")
            path = authority.inside(dataset,spec["path"])
            authority.read_pin(path,spec["sha256"],spec["bytes"])
            work["input_members_verified"] = work.get("input_members_verified",0)+1
            work["input_bytes_verified"] = work.get("input_bytes_verified",0)+spec["bytes"]
        original = modules["data_contract"].read(dataset/"ORIGINAL_PROTOCOL.json")
        bank = modules["data_contract"].read(dataset/"bank/RESULT.json")
        if original["fit_ids"] != fits:
            raise ValueError("original protocol parent identities differ")
        previous = None
        if job_index == 2:
            prior = config["previous"]
            def read_prior(name):
                return authority.read_pin(prior[name]["path"],prior[name]["sha256"])
            previous = dict(receipt_bytes=read_prior("receipt"),
                receipt_sha256=prior["receipt"]["sha256"],ledger_bytes=read_prior("ledger"),
                ledger_sha256=prior["ledger"]["sha256"])
            expected=modules["cell_owned_prior"].expected_launch(protocol,protocol_sha256,
                sources["execution_profile"],prior["original_request_sha256"])
            prior_binding = modules["cell_owned_prior"].bind_owned(read_prior("launch"),
                prior["launch"]["sha256"],read_prior("status"),prior["status"]["sha256"],
                read_prior("archive"),read_prior("summary"),expected,previous)
        eligible = admission.initial_or_continued(job_index,study,previous)
        loaded = {}
        for fit in fits:
            stage = "ALL_PARENT_PREFLIGHT_"+str(fit)
            base,worlds,record = modules["cell_data"].preflight_parent(fit,dataset/"inputs",
                original,bank,dataset/"envelope",protocol,
                (modules["study_io"],modules["value_graph"],modules["data_contract"]),work,budget)
            loaded[fit] = base,worlds
            preflight.append(record)
            write(output/("PREFLIGHT_"+str(fit)+".json"),record)
        admission.require_all_preflight(preflight,work)
        after,mode_check = authority.numeric_profile(modules,dataset/"numeric/mxcsr.so",
            protocol["mxcsr_sha256"])
        if not authority.same_runtime(capsule,after):
            raise ValueError("numerical capsule changed across complete preflight")
        capsules["after_preflight"] = after
        budget()
        preflight_pin = write(output/"PREFLIGHT_SEAL.json",dict(records=preflight,work=work,
            numerical_capsules=capsules,all160_passed=True,source_protocol_sha256=protocol_sha256))
        preflight_qualified=True
        stage = "PARENT_PHASES_AFTER_COMPLETE160_BARRIER"
        stopped_for_budget = False
        for row in ledger["parents"]:
            fit = row["fit"]
            if fit not in eligible:
                row.update(state="PRIOR_NOT_ELIGIBLE",reason="ORIGINAL_PRIOR_ATTEMPT_NOT_REPLAYED")
                continue
            now = costs()
            if stopped_for_budget or not admission.may_start_parent(now["cpu_seconds"],now["wall_seconds"]):
                stopped_for_budget = True
                row.update(reason="BUDGET_BEFORE_START")
                continue
            stage="PARENT_PHASE_"+str(fit)
            row.update(state="STARTED",attempt_started=True,reason=None,attempt_job=job_index)
            modules["cell_process"].append(journal,dict(stage="PARENT_CLAIM_BEFORE_FORK",
                fit=fit,attempt_started=True,cost=costs()))
            base,worlds = loaded[fit]
            task = lambda w,b,s: modules["cell_parent"].run_parent(fit,base,worlds,original,
                output/str(fit),(modules["value_graph"],modules["data_contract"],
                modules["exact_dag_certificate"]),w,b,s,protocol_sha256)
            process = modules["cell_process"].launch_owned(output/str(fit),task,
                modules["value_graph"].WORK,mode_check)
            row.update(process)
            if not row["child_reaped"] or not row["cleanup_certain"]:
                raise RuntimeError("uncertain owned child cleanup; stop entire job and continuation")
            result_path = output/str(fit)/"RESULT.json"
            if result_path.exists():
                raw = result_path.read_bytes()
                if len(raw)>FILE_CAP:raise ValueError("parent raw result cap")
                parents[str(fit)] = dict(process=process,raw_result=json.loads(raw),
                    raw_result_sha256=hashlib.sha256(raw).hexdigest(),
                    phase_qualified=process["scientific_result_qualified"])
            else:
                parents[str(fit)] = dict(process=process,raw_result=None,phase_qualified=False)
            budget()
        stage = "FINAL_SOURCE_AND_NUMERIC_RECHECK"
        authority.authenticate(ROOT,Path(config["pinned"]),protocol)
        final,mode_check = authority.numeric_profile(modules,dataset/"numeric/mxcsr.so",protocol["mxcsr_sha256"])
        if not authority.same_runtime(capsule,final):
            raise ValueError("numerical capsule changed across job")
        capsules["after_phases"] = final
        budget()
        if modules["value_graph"].WORK.get("hidden_forward_calls",0)!=0:
            raise ValueError("unexpected hidden computation in cached-head-only protocol")
        completion = "NORMAL_COMPLETION"
    except BaseException:
        error = traceback.format_exc()
        for row in ledger["parents"]:
            if row["state"] == "STARTED":
                row.update(state="UNKNOWN",child_reaped=False,cleanup_certain=False,
                    reason="STARTED_PHASE_DID_NOT_RETURN_CONFIRMED_PROCESS_RECEIPT")
            elif row["state"]=="NOT_RUN" and row["reason"]!="BUDGET_BEFORE_START":
                row["reason"]="NOT_REACHED_AFTER_JOB_FAILURE"
    current = output.stat()
    if (current.st_dev,current.st_ino)!=owned:
        raise RuntimeError("owned whole-job output identity changed")
    ledger_pin = write(output/"ATTEMPT_LEDGER.json",ledger)
    receipt = dict(schema="hepta-fixed-b-cell-job-v1",study_identity=study,job_index=job_index,
        completion=completion,stage=stage,preflight_qualified=preflight_qualified,
        full_six_score_bit_parity_passes=work.get("full_six_score_bit_parity_passes",0),
        fixed_b_exact_DPs_completed=work.get("fixed_b_exact_DPs_completed",0),
        attempt_ledger_sha256=ledger_pin["sha256"],protocol_sha256=protocol_sha256,
        work=work,parents=parents,numeric_capsules=capsules,sources=sources,
        original_work_parent_process=dict(modules["value_graph"].WORK) if "value_graph" in modules else None,
        previous_launcher_binding=prior_binding,error=error,cost_before_final_packaging=costs(),
        expected_hidden_forwards=0,
        hidden_forward_observation=modules["cell_profile"].work_observation(
            dict(modules["value_graph"].WORK),parents,ledger,completion)
            if "cell_profile" in modules and "value_graph" in modules else
            dict(expected_hidden_forwards=0,recorded_hidden_forward_calls=None,
                 exact_complete_job_count_claimed=False,reason="SOURCE_CLOSURE_NOT_ESTABLISHED"),
        neural_gradients=0,new_worlds=0,production_promotions=0)
    receipt_pin = write(output/"JOB_RECEIPT.json",receipt)
    return dict(output=str(output),output_identity=list(owned),completion=completion,receipt=receipt_pin,
        ledger=ledger_pin,study_identity=study,job_index=job_index,
        whole_job_origin=origin,packaging_and_owned_terminal_still_required=True,
        _verified_archive=modules.get("cell_archive"),_verified_cpu_total=authority.process_cpu)


def execute(config, origin, protocol_sha256):
    result=main(config,origin,protocol_sha256)
    # Reuse only the actual module object from the completed authenticated closure.
    archive=result.pop("_verified_archive")
    cpu_total=result.pop("_verified_cpu_total")
    if archive is None:
        write(Path(config["artifacts"])/"SUMMARY.json",dict(
            scientific_completion=result["completion"],source_closure_qualified=False,
            archive_imported_after_failure=False,job_receipt=result["receipt"],
            attempt_ledger=result["ledger"],production_promotions=0))
        raise RuntimeError("source closure incomplete; no diagnostic research-module import")
    return archive.package(result,Path(config["artifacts"]),origin,cpu_total)


if __name__=="__main__":
    raise SystemExit("Use the frozen same-process owned bootstrap; no uncounted pre-staged CLI run.")
