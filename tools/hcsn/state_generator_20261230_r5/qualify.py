"""One frozen CTMC reference panel. No model imports before resource preflight."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction as F
import ctypes
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import struct
import sys
import time
import traceback
import uuid
import zipfile
import zlib

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
REQUEST_ID = "hcsn-state-generator-r5-20261230-v1"
REFERENCE_SHA = "4fcebf11262eaf2780d280599e41061c494be31b0fc8843c4d81fab556f0cb28"
REFERENCE_EXECUTION = "e6475acb-cef9-4c54-8ea8-dd6218b12ff5"
REFERENCE_COMMIT = "9ce173ce79e0dc88171858e138f1937c68f43a9e"


def require(condition,message):
    if not condition:
        raise ValueError(message)


def wire(value):
    if isinstance(value,F):
        return str(value)
    if isinstance(value,dict):
        return {str(k):wire(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)):
        return [wire(v) for v in value]
    return value


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda:handle.read(65536),b""):
            h.update(block)
    return h.hexdigest()


def save(path,value):
    temporary = path.with_name(path.name+".tmp")
    with temporary.open("w",encoding="utf-8") as handle:
        json.dump(wire(value),handle,ensure_ascii=False,indent=2,allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary,path)


def snapshot():
    manifest_path = HERE/"SOURCE_MANIFEST.json"
    manifest = json.loads(manifest_path.read_text())
    actual = {}
    for row in manifest["files"]:
        relative = Path(row["path"])
        require(not relative.is_absolute() and ".." not in relative.parts
                and row["path"] not in actual,"Safe unique source path")
        path = REPO/relative
        require(path.is_file() and not path.is_symlink()
                and path.resolve().is_relative_to(REPO),"Owned fixed source")
        actual[row["path"]] = digest(path)
        require(actual[row["path"]] == row["sha256"]
                and path.stat().st_size == row["bytes"],"Frozen source identity")
    actual[str(manifest_path.relative_to(REPO))] = digest(manifest_path)
    return actual


class Journal:
    def __init__(self,path):
        self.raw = path.open("xb")
        self.stream = gzip.GzipFile(filename="",mode="wb",fileobj=self.raw,
                                    compresslevel=6,mtime=0)
        self.events = 0

    def append(self,kind,record):
        row = dict(sequence=self.events,kind=kind,record=wire(record))
        self.stream.write((json.dumps(row,separators=(",",":"),allow_nan=False)+"\n").encode())
        self.stream.flush(zlib.Z_SYNC_FLUSH)
        self.raw.flush()
        os.fsync(self.raw.fileno())
        self.events += 1

    def close(self):
        self.stream.close()
        self.raw.flush()
        os.fsync(self.raw.fileno())
        self.raw.close()


def reference_inputs():
    data = json.loads((HERE/"REFERENCE_INPUTS.json").read_text())
    require(data["source_commit"] == REFERENCE_COMMIT
            and data["source_sha256"] == REFERENCE_SHA
            and data["source_execution_id"] == REFERENCE_EXECUTION
            and data["source_acceptance"] is False
            and data["original_reference_requests"] == 39
            and data["new_reference_evaluations"] == 0,"Saved reference provenance")
    refs = data["references"]
    require(refs["status"] == "completed" and refs["top_level_value_requests"] == 39
            and refs["full_nodal_reference_table"] is False
            and set(refs["drifts"]) == {"-1/5","0","1/5"},"Complete saved panel")
    count = 0
    for mu,row in refs["drifts"].items():
        require(row["status"] == "completed" and len(row["components"]) == 12,
                "Saved reference drift")
        expected = [(x,t if x != "17/20" else str(F(t)-F(1,10)))
                    for t in ("1/5","3/5","6/5")
                    for x in ("9/20","1/4","5/4","17/20")]
        for item,(distance,duration) in zip(row["components"],expected):
            require(item["status"] == "completed" and item["distance"] == distance
                    and F(item["time"]) == F(duration),"Saved reference coordinate")
            lo,hi = map(F,row_value := item["enclosure"])
            require(len(row_value) == 2 and 0 <= lo <= hi <= 6,"Saved reference interval")
            count += 1
        tail = row["tail"]
        require(tail["status"] == "completed" and F(tail["distance"]) == 4
                and F(tail["time"]) == F(6,5),"Saved Brownian upper-tail value")
        require(0 <= F(tail["enclosure"][0]) <= F(tail["enclosure"][1]) <= 6,
                "Saved Brownian tail enclosure")
        count += 1
        require(set(row["targets"]) == {kind+"@"+t for kind in ("fresh","mixed")
                                      for t in ("1/5","3/5","6/5")},"Saved target keys")
        for interval in row["targets"].values():
            require(len(interval) == 2 and 0 <= F(interval[0]) <= F(interval[1]) <= 6,
                    "Saved target enclosure")
    require(count == 39,"Exactly 39 existing reference rows, no evaluation")
    return data


def mark_unfinished(value,message):
    if isinstance(value,dict):
        if value.get("status") in ("started","initialized","building_generator","building_powers"):
            value.update(status="failed",failure_context=message)
        for child in value.values():
            mark_unfinished(child,message)
    elif isinstance(value,(list,tuple)):
        for child in value:
            mark_unfinished(child,message)


def execute(output_directory,source_commit):
    started = time.perf_counter()
    output = Path(output_directory).resolve()
    require(not output.exists(),"New scientific output directory")
    output.mkdir(parents=True)
    result = dict(schema="hepta.hcsn.ctmc-six-hit-panel.v1",request_id=REQUEST_ID,
        execution_id=str(uuid.uuid4()),source_commit=source_commit,
        utc=datetime.now(timezone.utc).isoformat(),
        provider=os.environ.get("HCSN_EXECUTION_PROVIDER","unspecified CPU"),
        status="preflight",acceptance=False,checks={},models={},weights={},cases={},
        new_financial_evaluations=0,new_gaussian_evaluations=0,new_reference_evaluations=0,
        new_stochastic_paths=0,new_lp_solves=0,new_optimizations=0,
        observed_reference_points=36,full_spatial_weak_bound_available=False,
        timing_scope="Budget scopes nest; do not sum their durations as wall time",
        scope="Numerical CTMC enclosure plus 36 predeclared saved-reference point comparisons")
    models,tables = {},{}
    budget,journal,npmod = None,None,None
    failure,archive_error = None,None
    def persist():
        if budget is not None:
            result["budget"] = budget.receipt()
        save(output/"PROGRESS.json",result)
    def terminated(signum,frame):
        raise TimeoutError("Owned worker termination signal "+str(signum))
    for name in ("SIGTERM","SIGXCPU","SIGXFSZ"):
        if hasattr(signal,name):
            signal.signal(getattr(signal,name),terminated)
    persist()
    try:
        require(len(source_commit) == 40 and all(c in "0123456789abcdef" for c in source_commit),
                "Full fixed source commit")
        require(sys.platform == "linux" and sys.implementation.name == "cpython"
                and sys.version_info[:2] in ((3,12),(3,13),(3,14)) and not sys.flags.optimize,
                "Fixed CPython/Linux environment")
        require(sys.float_info.radix == 2 and sys.float_info.mant_dig == 53
                and sys.float_info.max_exp == 1024,"IEEE binary64")
        affinity = sorted(os.sched_getaffinity(0))
        limits = resource.getrlimit(resource.RLIMIT_AS)
        require(len(affinity) == 1 and limits == (1<<30,1<<30),
                "Actual affinity/1-GiB address limit must precede NumPy import")
        libc = ctypes.CDLL(None)
        libc.fegetround.restype = ctypes.c_int
        require(libc.fegetround() == 0,"FE_TONEAREST required")
        for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
            require(os.environ.get(name) == "1","Single-thread environment before NumPy")
        result["source_sha256_before"] = snapshot()
        result["resource_preflight"] = dict(affinity=affinity,rlimit_as=list(limits),
            rounding_mode=0,before_numpy_import=True)
        import numpy as np
        from .arithmetic import (Budget,GRID_DATA,MU_VALUES,TIMES,DISTANCES,
            NUMERIC_GATE,LIMITS,dyadic,poisson_table)
        from .model import Cascade
        npmod = np
        require(np.__version__ == "2.3.5","Frozen NumPy 2.3.5")
        normal = float.fromhex("0x1p-1022")
        least = struct.unpack("<d",bytes.fromhex("0100000000000000"))[0]
        abi = {
            "python_gradual":struct.pack("<d",normal*.5).hex() == "0000000000000800",
            "python_subnormal_input":struct.pack("<d",least*1.).hex() == "0100000000000000",
            "numpy_gradual":struct.pack("<d",float(np.multiply(normal,.5))).hex()
                == "0000000000000800",
            "numpy_subnormal_input":struct.pack("<d",float(np.multiply(least,1.))).hex()
                == "0100000000000000",
        }
        result["gradual_underflow_abi"] = abi
        require(all(abi.values()),"Gradual underflow and subnormal input ABI required")
        result["environment"] = dict(python=sys.version,numpy=np.__version__,
                                    platform=platform.platform())
        journal = Journal(output/"REQUESTS.jsonl.gz")
        budget = Budget(hook=journal.append)
        result["preflight_seconds"] = time.perf_counter()-started
        refs = reference_inputs()
        result["reference_input_sha256"] = digest(HERE/"REFERENCE_INPUTS.json")
        result["reference_provenance"] = {key:refs[key] for key in
            ("source_commit","source_science_commit","source_execution_id","source_sha256",
             "source_bytes","source_acceptance","original_reference_requests",
             "new_reference_evaluations")}
        result["reference_rows_read"] = 39
        result["saved_tail_values_not_used_as_ctmc_tail_bound"] = True
        result["status"] = "started"
        persist()
        for grid in ("coarse","fine"):
            for k in range(1,13):
                duration = F(k,10)
                key = grid+"@"+str(duration)
                record = dict(status="started")
                result["weights"][key] = record
                persist()
                tables[(grid,duration)] = poisson_table(grid,duration,budget,record)
                persist()
        for mu_index,mu in enumerate(MU_VALUES):
            for grid in ("coarse","fine"):
                key = "mu"+str(mu_index)+"_"+grid
                record = dict(status="started")
                result["models"][key] = record
                for kind in ("fresh","mixed"):
                    result["cases"][key+"_"+kind] = dict(status="started",mu=mu,grid=grid,
                        initial=kind,checkpoints=[],tolerance=GRID_DATA[grid]["tolerance"])
                persist()
                model = Cascade(mu,grid,budget,record)
                models[key] = model
                model.build()
                persist()
                for duration in TIMES:
                    components = [model.cumulative(distance,
                        duration-F(1,10) if distance == F(17,20) else duration,tables)
                        for distance in DISTANCES]
                    fresh = components[0]
                    mixed_value = .5*components[1][0]+.25*components[2][0]
                    mixed_value = mixed_value+.25*components[3][0]
                    exact_mix = (dyadic(components[1][0])/2+dyadic(components[2][0])/4
                                 +dyadic(components[3][0])/4)
                    mixed_round = abs(dyadic(mixed_value)-exact_mix)
                    mixed_error = (components[1][1]/2+components[2][1]/4
                                   +components[3][1]/4+mixed_round)
                    for kind,value,error,assembly in (
                        ("fresh",fresh[0],fresh[1],F(0)),
                        ("mixed",mixed_value,mixed_error,mixed_round)):
                        case = result["cases"][key+"_"+kind]
                        point = dict(status="started",time=duration)
                        case["checkpoints"].append(point)
                        with budget.scope("checkpoint",grid=grid,mu=str(mu),
                                          initial=kind,time=str(duration)):
                            interval = refs["references"]["drifts"][str(mu)]["targets"][
                                kind+"@"+str(duration)]
                            low,high = map(F,interval)
                            actual = dyadic(value)
                            observed_upper = max(abs(actual-low),abs(actual-high))
                            observed_lower = max(F(0),low-actual,actual-high)
                            true_upper = observed_upper+error
                            true_lower = max(F(0),observed_lower-error)
                            tolerance = GRID_DATA[grid]["tolerance"]
                            point.update(status="completed",value=value,value_hex=value.hex(),
                                numerical_error_upper=error,numerical_gate=error <= NUMERIC_GATE,
                                reference_interval=(low,high),
                                observed_binary64_reference_error_upper=observed_upper,
                                observed_binary64_reference_error_lower=observed_lower,
                                finite_ctmc_reference_error_upper=true_upper,
                                finite_ctmc_reference_error_lower=true_lower,
                                point_tolerance=tolerance,point_gate=true_upper <= tolerance,
                                initial_mixture_arithmetic=assembly,
                                numerical_ctmc_interval=(max(F(0),actual-error),actual+error),
                                global_spatial_error_bound=False,
                                acceptance_scope="This saved reference point only")
                        persist()
                for kind in ("fresh","mixed"):
                    case = result["cases"][key+"_"+kind]
                    case.update(status="completed",accepted=all(
                        p["point_gate"] and p["numerical_gate"] for p in case["checkpoints"]))
                persist()
        result["source_sha256_after"] = snapshot()
        result["rounding_mode_after"] = libc.fegetround()
        result["resource_after"] = dict(affinity=sorted(os.sched_getaffinity(0)),
                                       rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)))
        all_points = [p for case in result["cases"].values() for p in case["checkpoints"]]
        all_queries = [q for model in result["models"].values() for q in model["cdf_queries"]]
        result["checks"] = dict(
            six_shared_generators=len(models) == 6 and all(m["status"] == "completed"
                                                       for m in result["models"].values()),
            twenty_four_shared_weight_tables=len(tables) == 24 and all(
                w["status"] == "completed" for w in result["weights"].values()),
            twelve_cases_completed=len(result["cases"]) == 12 and all(
                c["status"] == "completed" for c in result["cases"].values()),
            exactly_thirty_six_points=len(all_points) == 36,
            all_reference_point_gates=all(p["point_gate"] for p in all_points),
            all_numerical_ctmc_gates=all(p["numerical_gate"] for p in all_points)
                and len(all_queries) == 240 and all(q["numeric_gate"] for q in all_queries),
            exact_frozen_operation_counts=budget.counts == LIMITS and not budget.blocked,
            saved_reference_rows_only=result["reference_rows_read"] == 39,
            unchanged_sources=result["source_sha256_before"] == result["source_sha256_after"],
            single_cpu_after=result["resource_after"]["affinity"] == affinity,
            one_gib_after=result["resource_after"]["rlimit_as"] == [1<<30,1<<30],
            rounding_mode_unchanged=result["rounding_mode_after"] == 0,
            no_global_spatial_bound_claim=result["full_spatial_weak_bound_available"] is False)
        result["science_seconds"] = time.perf_counter()-budget.started
        result["checks"]["science_180_seconds"] = result["science_seconds"] <= 180.
        result["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        result["checks"]["peak_rss_one_gib"] = result["peak_rss_bytes"] <= 1<<30
        result.update(status="completed",acceptance=all(result["checks"].values()))
    except BaseException as error:
        failure = dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
        mark_unfinished(result,failure["message"])
        result.update(status="failed",acceptance=False,failure=failure)
        if budget is not None:
            result["science_seconds"] = time.perf_counter()-budget.started
    finally:
        if budget is not None:
            result["budget"] = budget.receipt()
        if journal is not None:
            try:
                journal.close()
                result["journal"] = dict(closed=True,events=journal.events,
                    sha256=digest(output/"REQUESTS.jsonl.gz"),
                    bytes=(output/"REQUESTS.jsonl.gz").stat().st_size)
            except BaseException as error:
                result["journal"] = dict(closed=False,events=journal.events,
                    error=type(error).__name__+": "+str(error))
                result.update(status="failed",acceptance=False)
        result["source_prefix_scope"] = (
            "Model arrays live in RAM until normal/finally archive. Journal phases are flushed/fsynced. "
            "OS hard kill may leave unknown unarchived array prefixes; never infer full retention.")
        archive = output/"CTMC_RESULTS.zip"
        try:
            save(output/"RESULTS.json",result)
            arrays = {key+"__"+name:value for key,model in models.items()
                      for name,value in model.saved_arrays().items()}
            if npmod is not None:
                with (output/"POWERS_AND_GENERATORS.npz").open("xb") as handle:
                    npmod.savez(handle,**arrays)
            result["saved_array_payload_bytes"] = sum(int(v.nbytes) for v in arrays.values())
            for name in ("SOURCE_MANIFEST.json","EXECUTION_PROTOCOL_ZH.md","REFERENCE_INPUTS.json"):
                (output/name).write_bytes((HERE/name).read_bytes())
            result["wrapper_seconds_before_archive"] = time.perf_counter()-started
            save(output/"RESULTS.json",result)
            paths = sorted(p for p in output.iterdir() if p.is_file() and not p.name.endswith(".tmp"))
            save(output/"ARTIFACT_MANIFEST.json",{p.name:dict(bytes=p.stat().st_size,
                sha256=digest(p)) for p in paths})
            with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
                for path in sorted(output.iterdir()):
                    if path.is_file() and path != archive and not path.name.endswith(".tmp"):
                        z.write(path,path.name)
        except BaseException as error:
            archive_error = dict(type=type(error).__name__,message=str(error),
                                 traceback=traceback.format_exc())
            try:
                save(output/"ARCHIVE_FAILURE.json",dict(result=result,archive_error=archive_error))
            except BaseException as failure_to_save:
                print("Archive prefix could not be saved: "+str(failure_to_save),file=sys.stderr)
        elapsed = time.perf_counter()-started
        receipt = dict(request_id=REQUEST_ID,execution_id=result["execution_id"],
            source_commit=source_commit,science_acceptance=result["acceptance"],
            science_status=result["status"],total_seconds=elapsed,total_240_seconds=elapsed <= 240.,
            peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            archive_error=archive_error,
            archive_bytes=archive.stat().st_size if archive_error is None else None,
            archive_sha256=digest(archive) if archive_error is None else None)
        receipt["acceptance"] = (result["acceptance"] and archive_error is None
            and receipt["total_240_seconds"] and receipt["peak_rss_bytes"] <= 1<<30)
        save(output/"EXECUTION_RECEIPT.json",receipt)
        print(json.dumps(wire(receipt),allow_nan=False),flush=True)
    return 0 if failure is None and archive_error is None else 2


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-directory",required=True)
    parser.add_argument("--source-commit",required=True)
    args = parser.parse_args()
    return execute(args.output_directory,args.source_commit)


if __name__ == "__main__":
    raise SystemExit(main())
