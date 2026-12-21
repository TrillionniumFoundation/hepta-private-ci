"""Synthetic preparation only; never solve frozen 33-cell data."""
import ast
import hashlib
import importlib.util
import json
import math
from pathlib import Path

def main():
    root=Path(__file__).parent
    sources={}
    for name in ("shared_dual.py","prepare_inputs.py","analyze.py"):
        raw=(root/name).read_bytes()
        ast.parse(raw,filename=name)
        sources[name]=hashlib.sha256(raw).hexdigest()
    spec=importlib.util.spec_from_file_location("prepared_scalar_math",root/"shared_dual.py")
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    a,g,width=module.local_root(2.0,-1.0,0.0)
    assert (a,g,width)==(0.0,0.0,0.0)
    a,g,width=module.local_root(2.0,-1.0,.5)
    independent_gradient=a/2.0-.5/(1+math.exp(1.0+a))
    assert 0<a<1.0 and abs(independent_gradient)<1e-14 and width<1e-14
    rejected=False
    try:module.cells_from_packet({"cells":[{"id":0,"q_hex":"0x1.0p+0","s_hex":"0x0.0p+0"}]},0)
    except ValueError:rejected=True
    assert rejected
    result={"schema":"pft.local-field.dual-python-preparation.v1","all_checks_passed":True,
        "groups":["source_ast_and_import","analytic_zero_and_independent_stationarity","incomplete_owner_rejected"],
        "synthetic_stationarity_abs":abs(independent_gradient),"source_sha256":sources,
        "frozen_input_files_read":0,"frozen_33_cell_solves":0,"physical_owner_jobs":0,
        "model_calls":0,"third_panel_reads":0}
    output=root/"PREPARATION_CHECKS.json"
    with output.open("x") as stream:json.dump(result,stream,indent=2);stream.write("\n")
    print(json.dumps({"all_checks_passed":True,"receipt_sha256":hashlib.sha256(output.read_bytes()).hexdigest()}))
if __name__=="__main__":main()
