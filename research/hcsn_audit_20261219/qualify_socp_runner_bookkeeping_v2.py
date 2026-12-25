"""Static names and actual persistence only: no driver or solver execution."""
import argparse,ast,hashlib,json,sys,time
from pathlib import Path
import numpy as np

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--raw-root",type=Path,required=True)
    ap.add_argument("--runner-root",type=Path,required=True)
    args=ap.parse_args();raw=args.raw_root.resolve();root=args.runner_root.resolve()
    src=raw/"frozen_source"
    package=src/"research/hcsn_continuation_20261218/inverse_target_learning/exact_latent_socp"
    cases=raw/"original_environment_run_v2/qualification_v2"
    output=root/"qualification_v2";output.mkdir(exist_ok=False)
    start=time.perf_counter();checks=[]
    def check(name,passed,**details):
        checks.append({"check":name,"passed":bool(passed),**details})
    paths=[p for p in raw.rglob("*") if p.is_file()]
    before={str(p):digest(p) for p in paths}
    metadata=json.loads((root/"RUNNER_BOOKKEEPING_V2.json").read_text())
    old=(package/"run_qualification.py").read_text()
    new=(root/"run_qualification_v2.py").read_text()
    check("old_hash",digest(package/"run_qualification.py")==metadata["old_runner_sha256"])
    check("new_hash",digest(root/"run_qualification_v2.py")==metadata["new_runner_sha256"])
    needle='checks_store.write(specification["id"], checked, arrays)'
    replacement='checks_store.write(specification["id"].lower(), checked, arrays)'
    check("only_one_filename_expression_changed",old.count(needle)==1 and new==old.replace(needle,replacement))
    compile(new,"run_qualification_v2.py","exec",dont_inherit=True)
    check("compiles",True)
    check("reverted_AST_identical",ast.dump(ast.parse(old))==ast.dump(ast.parse(new.replace(replacement,needle))))
    protocol=json.loads((package/"protocol_v1.json").read_text())
    ids=[x["id"] for x in protocol["cases"]];names=[x.lower() for x in ids]
    check("twelve_case_ids",len(ids)==12)
    check("all_stems_allowed",all(n and set(n)<=set("abcdefghijklmnopqrstuvwxyz0123456789_") for n in names))
    check("no_lowercase_collision",len(set(names))==len(names))
    check("collision_negative_control",len({x.lower() for x in ["Case","case"]})==1)
    sys.path.insert(0,str(src))
    from research.hcsn_continuation_20261218.inverse_target_learning.physical_target_v3.persistence import CaseStore
    from research.hcsn_continuation_20261218.inverse_target_learning.support import Ledger
    rows=[]
    for spec,name in zip(protocol["cases"],names):
        case_id=spec["id"];path=cases/"qualification_checks"/(case_id+".npz")
        result=json.loads((cases/case_id/"summary.json").read_text())
        if path.exists():
            with np.load(path,allow_pickle=False) as data:
                record=json.loads(str(data["record_json"].item()))
            check("original_check_"+case_id,record["case_id"]==case_id and record["passed"])
            rows.append({"case_id":case_id,"future_artifact_stem":name,"origin":"original_immutable_check_shard",
                         "original_sha256":digest(path),"record":record})
            continue
        check("only_expected_missing_check",case_id=="nonorthogonal_Q")
        with np.load(cases/case_id/"input.npz",allow_pickle=False) as data: Q=data["Q"].copy()
        gram_error=float(np.max(abs(Q.T@Q-np.eye(Q.shape[1]))))
        conditions={"expected_status":result["status"]==spec["expected"]["status"],
                    "expected_reason":result["reason"]==spec["expected"]["reason"],
                    "no_solver":result["solver_executed"] is False,
                    "independent_Q_not_orthonormal":gram_error>1e-8}
        record={"case_id":case_id,"status":"passed" if all(conditions.values()) else "failed",
                "passed":all(conditions.values()),"checks":conditions,
                "origin":"independent_recovery_from_saved_input_and_case_summary",
                "original_check_shard_existed":False,"original_driver_exit_code":1,
                "original_case_ledger_after_manifest":None,
                "missing_ledger_note":"Not saved; not fabricated from the before-manifest snapshot."}
        check("missing_case_independently_supported",record["passed"],Q_gram_error=gram_error)

        fixture=output/"serialization_fixture";fixture.mkdir()
        store=CaseStore(fixture,Ledger())
        try:
            store.write(case_id,record,{"Q":Q});check("old_uppercase_rejected",False)
        except ValueError: check("old_uppercase_rejected",True)
        entry=store.write(name,record,{"Q":Q})
        with np.load(fixture/entry["file"],allow_pickle=False) as data:
            replay=json.loads(str(data["record_json"].item()));same_Q=np.array_equal(data["Q"],Q)
        check("new_name_retains_semantic_case_ID",replay==record and replay["case_id"]==case_id and same_Q)
        first_hash=digest(fixture/entry["file"])
        try:
            store.write(name,record,{"Q":Q});check("duplicate_rejected",False)
        except FileExistsError: check("duplicate_rejected",True)
        check("duplicate_attempt_preserves_first",digest(fixture/entry["file"])==first_hash)
        store.finish({"status":"bookkeeping_fixture_qualification","case_id":case_id})
        rows.append({"case_id":case_id,"future_artifact_stem":name,
            "origin":"independent_recovered_check_not_an_original_shard",
            "input_sha256":digest(cases/case_id/"input.npz"),
            "case_summary_sha256":digest(cases/case_id/"summary.json"),
            "record":record,"serialization_fixture_sha256":first_hash})
    recovery={"schema":"hcsn.exact-latent-socp.bookkeeping-recovery.v2","case_count":len(rows),
        "cases":rows,"original_driver_exit_code":1,"original_operational_completion_gate_passed":False,
        "original_global_driver_ledger_reconstructed":False,"original_cases_rerun":False,"solver_calls":0}
    (output/"BOOKKEEPING_RECOVERY.json").write_text(json.dumps(recovery,indent=2,allow_nan=False)+"\n")
    check("all_original_files_unchanged",before=={str(p):digest(p) for p in paths})
    report={"schema":"hcsn.exact-latent-socp.runner-bookkeeping-qualification.v2",
        "passed":all(x["passed"] for x in checks),"checks":checks,"checks_total":len(checks),
        "checks_failed":sum(not x["passed"] for x in checks),"name_mapping":dict(zip(ids,names)),
        "original_files_unchanged":len(before),"original_driver_reexecuted":False,
        "solver_calls":0,"training_runs":0,"source_metadata":metadata,"reviewer_sha256":digest(Path(__file__)),
        "recovery_sha256":digest(output/"BOOKKEEPING_RECOVERY.json"),
        "wall_before_report_seconds":time.perf_counter()-start}
    (output/"QUALIFICATION.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(json.dumps({key:report[key] for key in ("passed","checks_total","checks_failed",
        "original_files_unchanged","solver_calls","wall_before_report_seconds")}))
    return 0 if report["passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())

