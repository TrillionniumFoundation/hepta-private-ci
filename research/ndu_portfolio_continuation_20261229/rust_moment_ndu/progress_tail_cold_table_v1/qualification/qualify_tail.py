"""Run the fixed native cases once; seal outputs before independent references."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import subprocess
import time
import traceback

from case_graphs import finish, reduce_holding, small_cases
from portfolio_declarations import canonical, full_capacity_graph
from prior_checks import compare_prior, identity, load_priors, malformed
from tail_codec import decode, encode


def write_json(path, value):
    with path.open("x") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False); handle.write("\n")


def source_identity(root):
    candidate = json.loads((root/"SOURCE_CANDIDATE_V1.json").read_text())
    checked = {}
    for item in candidate["files"]:
        actual = identity((root/item["path"]).read_bytes())
        if actual != {k:item[k] for k in ("bytes","sha256")}:
            raise ValueError("scientific source changed: "+item["path"])
        checked[item["path"]] = actual
    return checked


def invoke(binary, path, raw):
    path.mkdir()
    (path/"input.tsv").write_bytes(raw)
    began, timed_out, process, failure = time.perf_counter(), False, None, None
    with (path/"input.tsv").open("rb") as inp, (path/"stdout.tsv").open("xb") as out, (path/"stderr.log").open("xb") as err:
        try:
            # The qualified Rust probe creates no child processes. Inherit the
            # outer qualification process group so its whole-tree cap also applies.
            process = subprocess.Popen([str(binary)], stdin=inp, stdout=out, stderr=err)
            try:
                process.wait(timeout=45)
            except subprocess.TimeoutExpired:
                timed_out = True; process.kill(); process.wait()
        except Exception as error:
            failure = dict(error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
        finally:
            if process is not None and process.poll() is None:
                process.kill(); process.wait()
    receipt = dict(returncode=process.returncode if process else None, timed_out=timed_out,
        wall_seconds=time.perf_counter()-began, launch_attempts=1, process_started=process is not None,
        failure=failure, argv_has_options=False,
        external_seconds=45, native_process_group_inherited=True)
    for name in ("input.tsv","stdout.tsv","stderr.log"):
        receipt[name] = identity((path/name).read_bytes())
    write_json(path/"RECEIPT.json",receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary",required=True)
    parser.add_argument("--prior-root",required=True)
    parser.add_argument("--output",required=True)
    args = parser.parse_args()
    binary, prior_root, out = Path(args.binary).resolve(), Path(args.prior_root).resolve(), Path(args.output).resolve()
    out.mkdir(parents=True,exist_ok=False)
    source = Path(__file__).resolve().parent
    began = time.perf_counter()
    report = dict(schema="hepta.progress-tail-native.qualification.v1",passed=False,
                  records=[],rejections=[],old_native_reruns=0,model_runs=0,training_steps=0)
    try:
        cpu = min(os.sched_getaffinity(0)); os.sched_setaffinity(0,{cpu})
        resource.setrlimit(resource.RLIMIT_AS,(536_870_912,536_870_912))
        actual_limits = dict(affinity=sorted(os.sched_getaffinity(0)),
                            rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)))
        if len(actual_limits["affinity"]) != 1 or actual_limits["rlimit_as"] != [536_870_912]*2:
            raise ValueError("qualification resource gate")
        report["actual_limits"] = actual_limits
        before = source_identity(source); binary_id = identity(binary.read_bytes())
        declaration, priors = load_priors(prior_root,source/"PRIOR_HOLDING_IDENTITIES.json")
        cases = small_cases()
        cases += [reduce_holding(g,b,h) for b,(g,h) in priors.items()]
        cases.append(full_capacity_graph()); cases = [finish(c) for c in cases]
        if len(cases) != 39 or len({c["name"] for c in cases}) != 39:
            raise ValueError("fixed valid case count")
        cap = cases[-1]["counts"]
        if (cap["states"],cap["edges"],max(cap["layer_states"]),cap["padding_states"]) != (2478,10259,81,0):
            raise ValueError("four-modal structural identity")
        by_name = {c["name"]:c for c in cases}
        bad = malformed(by_name["branches_0_lambda0"],by_name["exact_boundary_lambda0"])
        preflight = json.loads((source/"STRUCTURAL_PREFLIGHT.json").read_text())
        generated = {c["name"]:identity(encode(c)) for c in cases}
        generated.update({name:identity(raw) for name,raw in bad})
        if generated != preflight["input_identities"]:
            raise ValueError("predeclared input byte identities differ")
        write_json(out/"CASE_DECLARATIONS.json",cases)
        runs, sealed = {}, {}
        with (out/"EXECUTIONS.partial.jsonl").open("x",buffering=1) as journal:
            for name,raw,valid in [(c["name"],encode(c),True) for c in cases]+[(n,r,False) for n,r in bad]:
                path = out/name
                receipt = invoke(binary,path,raw)
                runs[name] = receipt
                journal.write(json.dumps(dict(name=name,valid=valid,receipt=receipt),sort_keys=True)+"\n")
                for f in path.iterdir():
                    sealed[str(f.relative_to(out))] = identity(f.read_bytes())
        if identity(binary.read_bytes()) != binary_id or source_identity(source) != before:
            raise ValueError("source/binary changed before seal")
        write_json(out/"NATIVE_OUTPUT_SEAL.json",dict(binary=binary_id,sources=before,
            valid_cases=39,malformed_cases=24,raw_artifacts=sealed,
            independent_reference_imported=False,old_numeric_output_parsed=False))
        from tail_reference import reference
        for case in cases:
            name = case["name"]; path = out/name; record = dict(name=name,passed=False,counts=case["counts"])
            try:
                receipt = runs[name]
                if receipt["returncode"] != 0 or receipt["timed_out"]:
                    raise ValueError("valid native case failed its fixed resource/compute gate")
                result = decode((path/"stdout.tsv").read_bytes(),case,(path/"input.tsv").read_bytes())
                write_json(path/"NATIVE_PARSED.json",result)
                with (path/"REFERENCE_ROOTS.jsonl").open("x",buffering=1) as ledger, (path/"ENUMERATED_POLICIES.jsonl").open("x",buffering=1) as policies:
                    ref = reference(case,result,ledger,policies)
                write_json(path/"REFERENCE.json",ref)
                if case["prior_budget"] is not None:
                    record["prior_comparison"] = compare_prior(prior_root,case,result,receipt)
                record.update(passed=result["precision"],precision=result["precision"],
                    root_optimal=result["optimal"],root_policy=result["policy"],root_gap=result["gap"],
                    work=result["work"],numeric_stats=result["stats"],exact=ref["exact"],
                    enumerated_policies=ref["policy_enumeration_count"],containment_checks=ref["containment_checks"],
                    scalar_reference_calls=ref["scalar_roots"],max_newton_residual=ref["max_newton_residual"])
            except Exception as error:
                record.update(error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
            report["records"].append(record)
            with (out/"COMPARISONS.partial.jsonl").open("a",buffering=1) as partial:
                partial.write(json.dumps(record,sort_keys=True,allow_nan=False)+"\n")
        for name,_ in bad:
            receipt = runs[name]; path = out/name
            error_text = (path/"stderr.log").read_text()
            ticks = re.search(r"completed_operations: ([0-9]+)",error_text)
            passed = receipt["returncode"] not in (None,0) and not receipt["timed_out"] and receipt["stdout.tsv"]["bytes"] == 0 and ticks is not None
            report["rejections"].append(dict(name=name,passed=passed,
                attempted_ticks_including_final_rejected_tick=int(ticks.group(1)) if ticks else None))
        exact_policies = sum(x.get("enumerated_policies") or 0 for x in report["records"] if x.get("exact"))
        decimal_policies = sum(x.get("enumerated_policies") or 0 for x in report["records"] if x.get("exact") is False)
        stable = source_identity(source) == before and identity(binary.read_bytes()) == binary_id
        load_priors(prior_root,source/"PRIOR_HOLDING_IDENTITIES.json")
        raw_stable = all(identity((out/n).read_bytes()) == h for n,h in sealed.items())
        report.update(source_and_binary_unchanged=stable,sealed_raw_unchanged=raw_stable,
            exact_policies=exact_policies,decimal_policies=decimal_policies,
            valid_cases=len(report["records"]),malformed_cases=len(report["rejections"]))
        report["passed"] = (stable and raw_stable and exact_policies == 85 and decimal_policies == 87
            and all(x["passed"] for x in report["records"]) and all(x["passed"] for x in report["rejections"]))
    except Exception as error:
        report.update(error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
    finally:
        report["wall_seconds"] = time.perf_counter()-began
        report["peak_self_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        write_json(out/"QUALIFICATION.json",report)
    print(json.dumps({k:report.get(k) for k in ("passed","valid_cases","malformed_cases","exact_policies","decimal_policies","wall_seconds","error")}))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
