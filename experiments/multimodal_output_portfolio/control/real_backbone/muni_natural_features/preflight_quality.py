"""Static architecture, exact-cost and metric-edge preflight; no learned-model forward."""
import argparse
import ast
import builtins
import importlib.util
import json
from pathlib import Path
import symtable
import numpy as np
import quality_contract as C
from quality_metrics import evaluate

def unresolved(source):
    tree=symtable.symtable(source,"preflight","exec")
    defined=set(tree.get_identifiers())|set(dir(builtins))|{"__file__","__name__","__package__"}
    bad=set()
    def walk(t):
        for s in t.get_symbols():
            if s.is_global() and s.is_referenced() and s.get_name() not in defined:bad.add(s.get_name())
        for child in t.get_children():walk(child)
    walk(tree)
    return sorted(bad)

def main(a):
    root=Path(__file__).resolve().parent
    names=("quality_contract.py","quality_components.py","quality_metrics.py","run_quality.py","admit_quality.py")
    rows=[]
    for name in names:
        p=root/name;source=p.read_text();compile(source,str(p),"exec")
        bad=unresolved(source)
        if bad:raise AssertionError((name,bad))
        rows.append(C.descriptor(p))
    for name,digest in C.CLIP_SOURCES.items():C.checked(root/"upstream"/name,digest)
    C.checked(root/"prerequisite_summary.json",C.PREREQUISITE_SHA)
    declared=C.read_json(C.checked(root/"cost_plan.json",C.COST_PLAN_SHA))
    calculated=C.formula_cost()
    if calculated["neural_dense_mac"]!=declared["neural_dense_total"] or calculated["total_counted_dense_mac"]!=declared["neural_plus_gallery_dense_total"]:
        raise AssertionError("Independent full dense cost formula")
    # Independent parameter count from the frozen visual architecture.
    d=1024;blocks=24
    parameter_count=3*14*14*d+d+257*d+4*d+blocks*(12*d*d+13*d)+d*768
    if parameter_count!=303966208:raise AssertionError("CLIP parameter algebra")
    native_f32=1024+257*1024+4*1024+24*4*1024
    # Meaningful metric edge cases: exact copy, cyclic identity intervention, zero norm.
    fixture=np.zeros((8,768),np.float32);fixture[np.arange(8),np.arange(8)]=1
    mean=np.zeros((1,768),np.float32);std=np.ones_like(mean)
    copied=evaluate(fixture,fixture,fixture,mean,std)
    cyclic=evaluate(fixture[(np.arange(8)+1)%8],fixture,fixture,mean,std)
    missing=evaluate(np.zeros_like(fixture),fixture,fixture,mean,std)
    if not copied["recall_at_1"].all() or copied["standardized_mse"].max()!=0:
        raise AssertionError("Identity reconstruction ceiling")
    if cyclic["recall_at_1"].any() or not (cyclic["shifted_context_rank"]==1).all():
        raise AssertionError("Cyclic gallery intervention")
    if missing["target_defined"].any() or missing["recall_at_1"].any() or not (missing["target_rank"]==9).all():
        raise AssertionError("Undefined zero norm must not fake a match")
    counts={"clip_patch_calls":1,"clip_mlp_linear_calls":48,"clip_attention_calls":24,
            "clip_final_projection_calls":1,"muni_encoder_linear_calls":8,
            "conditional_flow_linear_calls":396*37,"unconditional_flow_linear_calls":396*35,
            "total_observed_dense_events_expected":74+8+396*(37+35)}
    report={"schema":"muni-natural-feature-static-preflight-v1","complete":True,
            "source":C.descriptor(__file__),"protocol":C.descriptor(root/"PROTOCOL.md"),
            "source_files":rows,"no_learned_model_loaded_or_forwarded":True,
            "sources_compile_and_global_references_checked":True,
            "metric_fixture_checks":["copy ceiling","cyclic context rank","undefined zero norm"],
            "clip_visual_parameters":parameter_count,
            "clip_cpu_parameter_bytes":4*parameter_count,
            "clip_canonical_native_parameter_bytes":2*(parameter_count-native_f32)+4*native_f32,
            "muni_selected_parameter_bytes":4*99200000,
            "memory_is_not_peak_guarantee":True,"calculated_dense_cost":calculated,
            "expected_call_counts":counts}
    C.save(a.output,report);print(json.dumps({"complete":True,"output":C.descriptor(a.output)}))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",required=True);main(p.parse_args())
