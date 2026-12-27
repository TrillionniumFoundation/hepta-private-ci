"""Independent analyzer synthetic checks; no frozen data or optimization."""
import hashlib
import importlib.util
import json
import math
from pathlib import Path

def main():
    root=Path(__file__).parent
    spec=importlib.util.spec_from_file_location("prepared_independent_analysis",root/"analyze.py")
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    cells=[{"id":i,"q_hex":1.0.hex(),"s_hex":0.0.hex()} for i in range(33)]
    coefficients=[{"id":i,"a_hex":0.1.hex(),"loss_hex":0.0.hex()} for i in range(33)]
    alpha=33*math.log1p(math.exp(-0.1))
    lam=.1*(1+math.exp(.1))
    result=module.summarize(cells,coefficients,lam,alpha)
    assert abs(result["energy"]-33/200)<1e-15
    assert abs(result["loss"]-alpha)<1e-14
    assert result["stationarity_max"]<1e-15
    assert abs(result["primal_dual_gap"])<1e-14
    forged=module.summarize(cells,coefficients,lam,1.0)
    assert forged["loss"]>1.0
    duplicate=[dict(c) for c in coefficients]
    duplicate[-1]["id"]=0
    rejected=False
    try:module.summarize(cells,duplicate,lam,alpha)
    except ValueError:rejected=True
    assert rejected
    receipt={"schema":"pft.local-field.dual-analyzer-preparation.v1","all_checks_passed":True,
        "groups":["analytic_original_energy_loss_KKT","claimed_zero_losses_do_not_replace_global_recompute","duplicate_cell_rejected"],
        "source_sha256":hashlib.sha256((root/"analyze.py").read_bytes()).hexdigest(),
        "synthetic_energy":result["energy"],"synthetic_stationarity":result["stationarity_max"],
        "synthetic_gap":result["primal_dual_gap"],
        "frozen_input_files_read":0,"frozen_problem_solves":0,"physical_owner_jobs":0,
        "model_calls":0,"third_panel_reads":0}
    out=root/"ANALYZER_PREPARATION_CHECKS.json"
    with out.open("x") as stream:json.dump(receipt,stream,indent=2);stream.write("\n")
    print(json.dumps({"all_checks_passed":True,"receipt_sha256":hashlib.sha256(out.read_bytes()).hexdigest()}))
if __name__=="__main__":main()
