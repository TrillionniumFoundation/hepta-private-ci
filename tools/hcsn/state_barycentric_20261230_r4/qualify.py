"""Run the frozen positive-barycentric panel only after independent source review."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import uuid
import zipfile

for _thread_variable in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[_thread_variable] = "1"

import numpy as np
import mpmath as mp
from .primitive import Budget, Gaussian, MU_VALUES
from .model import GridModel, GRIDS
from .arith import BoundTables, References, run_chain

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]


def file_sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        while True:
            chunk = handle.read(1 << 20)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path, value):
    with Path(path).open("w",encoding="utf-8") as handle:
        json.dump(value,handle,ensure_ascii=False,indent=2,allow_nan=False)
        handle.write("\n")


def verify_sources():
    manifest = json.loads((HERE/"SOURCE_MANIFEST.json").read_text())
    actual = {}
    for entry in manifest["files"]:
        relative = Path(entry["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Invalid frozen source path")
        path = REPO/relative
        actual[entry["path"]] = file_sha(path)
        if actual[entry["path"]] != entry["sha256"]:
            raise ValueError("Frozen source mismatch: "+entry["path"])
    actual[str((HERE/"SOURCE_MANIFEST.json").relative_to(REPO))] = file_sha(HERE/"SOURCE_MANIFEST.json")
    return actual


def mark_unfinished(value, message):
    if isinstance(value,dict):
        if value.get("status") in ("started","running","initialized","building_matrix","building_reference","building_backward","building_curvature"):
            value.update(status="failed",failure_context=message)
        for child in value.values():
            mark_unfinished(child,message)
    elif isinstance(value,list):
        for child in value:
            mark_unfinished(child,message)


def main(output_directory, source_commit):
    if len(source_commit)!=40 or any(c not in "0123456789abcdef" for c in source_commit):
        raise ValueError("Full frozen source commit required")
    started = time.perf_counter()
    output = Path(output_directory)
    output.mkdir(parents=True,exist_ok=False)
    budget = Budget()
    result = {"schema":"hepta.hcsn.positive-barycentric-panel.v1",
        "execution_id":str(uuid.uuid4()),"utc":datetime.now(timezone.utc).isoformat(),
        "source_commit":source_commit,"provider":os.environ.get("HCSN_EXECUTION_PROVIDER","unspecified CPU"),
        "versions":{"python":platform.python_version(),"numpy":np.__version__,"mpmath":mp.__version__},
        "status":"started","acceptance":False,"source_sha256":{},
        "acceptance_scope":"Scientific checks; final acceptance also requires EXECUTION_RECEIPT total and memory limits",
        "scope":"Fixed intrinsic parameters, exact anchored initial laws, split-only barycentric cumulative-count bounds",
        "financial_calls":0,"old_refractory_calls":0,"monte_carlo_paths":0,"new_optimization_calls":0,
        "models":{},"bound_tables":{},"references":{"status":"started"},"cases":{},"checks":{},
        "total_nodal_defect_fallback_allowed":False,"full_nodal_reference_table":False}
    models, tables, holders = {}, {}, {}
    gaussian = None
    references = None
    failure = None

    def progress():
        result["budget"] = budget.receipt()
        write_json(output/"PROGRESS.json",result)

    progress()
    try:
        result["source_sha256"] = verify_sources()
        gaussian = Gaussian(budget)
        references = References(gaussian,budget,result["references"])
        for mu in MU_VALUES:
            references.build_mu(mu)
            progress()
        references.finish()
        for mu_index, mu in enumerate(MU_VALUES):
            for grid in ("coarse","fine"):
                key = "mu"+str(mu_index)+"_"+grid
                record = {"status":"started"}
                result["models"][key] = record
                progress()
                model = GridModel(mu,grid,gaussian,budget,record)
                models[key] = model
                model.build()
                bound_record = {"status":"started"}
                result["bound_tables"][key] = bound_record
                bounds = BoundTables(model,references,budget,bound_record)
                tables[key] = bounds
                bounds.build()
                progress()
                for initial in ("fresh","mixed"):
                    case_key = key+"_"+initial
                    case, holder = {"status":"started"}, {}
                    result["cases"][case_key], holders[case_key] = case, holder
                    progress()
                    run_chain(model,bounds,initial,budget,case,holder)
                    bound_record["integer_dot_terms"] = bounds.products
                    progress()
        result["source_sha256_after"] = verify_sources()
        elapsed = time.perf_counter()-budget.started
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        rss_bytes = int(rss*1024) if sys.platform.startswith("linux") else None
        result["peak_rss_bytes"] = rss_bytes
        affinity = sorted(os.sched_getaffinity(0)) if hasattr(os,"sched_getaffinity") else None
        address_limit = resource.getrlimit(resource.RLIMIT_AS)
        result["resource_contract"] = {"affinity":affinity,"rlimit_as":list(address_limit)}
        result["checks"] = {
            "six_shared_models":len(models)==6 and all(x["status"]=="completed" for x in result["models"].values()),
            "twelve_cases_completed":len(result["cases"])==12 and all(x["status"]=="completed" for x in result["cases"].values()),
            "all_fixed_error_gates":all(x["accepted"] for x in result["cases"].values()),
            "exactly_thirty_six_checkpoints":sum(len(x.get("checkpoints",[])) for x in result["cases"].values())==36,
            "only_split_gate_used":all(not p["total_nodal_defect_used"]
                for x in result["cases"].values() for p in x.get("checkpoints",[])),
            "exactly_thirty_nine_value_requests":budget.counts.get("count_value",0)==39,
            "range_request_cap":budget.range_requests<=400000,
            "gaussian_request_cap":budget.counts.get("gaussian",0)<=400000 and budget.blocked==0,
            "source_identity_unchanged":result["source_sha256"]==result["source_sha256_after"],
            "single_cpu_affinity":affinity is not None and len(affinity)==1,
            "one_gib_address_limit":address_limit==(1<<30,1<<30),
            "science_180_seconds":elapsed<=180.,
            "linux_peak_rss_one_gib":rss_bytes is not None and rss_bytes<=1<<30}
        result.update(status="completed",acceptance=all(result["checks"].values()),
                      science_seconds=elapsed)
    except Exception as error:
        failure = type(error).__name__+": "+str(error)
        mark_unfinished(result,failure)
        result.update(status="failed",acceptance=False,error=failure,
                      science_seconds=time.perf_counter()-budget.started)
    finally:
        result["budget"] = budget.receipt()
        if gaussian is not None:
            result["gaussian"] = gaussian.receipt()
        result["request_status_counts"] = {
            state:sum(e["status"]==state for e in budget.events)
            for state in ("started","completed","failed","rejected_before_work")}
        result["archive_status"] = "requires_external_receipt"
        archive = output/"BARYCENTRIC_RESULTS.zip"
        archive_error = None
        try:
            write_json(output/"RESULTS.json",result)
            arrays = {}
            for key,model in models.items():
                arrays.update({key+"__"+name:value for name,value in model.saved_arrays().items()})
            for key,table in tables.items():
                arrays.update({key+"__bounds__"+name:value for name,value in table.saved_arrays().items()})
            for key,holder in holders.items():
                arrays.update({key+"__"+name:value for name,value in holder.items()
                               if isinstance(value,np.ndarray)})
            with (output/"TABLES_AND_TRAJECTORIES.npz").open("xb") as handle:
                np.savez(handle,**arrays)
            chains = {}
            for key,holder in holders.items():
                chains[key] = [{"numerators":[str(x) for x in q],"denominator":str(den),
                                "count":str(count)} for q,den,count in holder.get("exact_history",[])]
            write_json(output/"EXACT_CHAINS.json",chains)
            with (output/"REQUESTS.jsonl").open("w") as handle:
                for event in budget.events:
                    handle.write(json.dumps(event,separators=(",",":"),allow_nan=False)+"\n")
            for filename in ("PROTOCOL_ZH.md","SOURCE_MANIFEST.json"):
                (output/filename).write_bytes((HERE/filename).read_bytes())
            result["array_payload_bytes"] = sum(int(a.nbytes) for a in arrays.values())
            result["wrapper_seconds_before_archive"] = time.perf_counter()-started
            write_json(output/"RESULTS.json",result)
            paths = sorted(p for p in output.iterdir() if p.is_file())
            write_json(output/"ARTIFACT_MANIFEST.json",
                       {p.name:{"sha256":file_sha(p),"bytes":p.stat().st_size} for p in paths})
            archive = output/"BARYCENTRIC_RESULTS.zip"
            with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
                for path in sorted(output.iterdir()):
                    if path.is_file() and path != archive:
                        z.write(path,path.name)
            result["archive_status"] = "completed"
        except Exception as error:
            archive_error = type(error).__name__+": "+str(error)
            result.update(archive_status="failed",archive_error=archive_error)
            try:
                write_json(output/"ARCHIVE_FAILURE.json",result)
            except Exception as write_error:
                print("Partial results could not be saved: "+str(write_error),file=sys.stderr,flush=True)
        receipt = {"archive_sha256":file_sha(archive) if archive_error is None else None,
            "archive_bytes":archive.stat().st_size if archive_error is None else None,"archive_error":archive_error,
            "total_seconds":time.perf_counter()-started,"total_240_seconds":time.perf_counter()-started<=240.,
            "science_acceptance":result["acceptance"],"science_status":result["status"],
            "source_commit":source_commit,"execution_id":result["execution_id"]}
        final_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        receipt["peak_rss_bytes"] = int(final_rss*1024) if sys.platform.startswith("linux") else None
        receipt["acceptance"] = (result["acceptance"] and archive_error is None and receipt["total_240_seconds"]
            and receipt["peak_rss_bytes"] is not None and receipt["peak_rss_bytes"]<=1<<30)
        try:
            write_json(output/"EXECUTION_RECEIPT.json",receipt)
        except Exception as error:
            receipt.update(acceptance=False,receipt_save_error=type(error).__name__+": "+str(error))
        print(json.dumps(receipt),flush=True)
    return 0 if failure is None and archive_error is None else 2


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-directory",required=True)
    parser.add_argument("--source-commit",required=True)
    args = parser.parse_args()
    raise SystemExit(main(args.output_directory,args.source_commit))
