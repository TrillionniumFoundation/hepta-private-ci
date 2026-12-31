"""Nine malformed result fixtures use one already-run group; never start another process."""
import copy
from pathlib import Path
from shared_capture_conditional_selector_v1.conditional_law import EmpiricalCellEstimator
from shared_capture_conditional_selector_v1.conditional_values import parse_group
from shared_capture_copy_catalog_v1.copy_factory import strict_bank,CONTRACT_SHA
from shared_capture_three_setup_compute_v1.value_state import query_from_mapping
from shared_capture_three_setup_compute_v1.three_contract import catalog
from shared_capture_three_setup_compute_v1.three_graph import encode_group
from .tq_contract import DATA_SOURCE_SHA
from .tq_io import read,write,decoded,identity
from .tq_evidence import Evidence

def run(output,seal,inputs,observe,deadline):
    output=Path(output);where=output/"native_result_rejections"
    evidence=Evidence(where,deadline)
    f=next(r for r in seal["faults"] if r["kind"]=="post_w_persistence")
    actual=output/f["directory"];metadata=decoded(read(actual/"FAULT_QUERY.json"))
    query=query_from_mapping(metadata["query"])
    estimator=EmpiricalCellEstimator(strict_bank(inputs.load("train_bank.json")),query.model_family_generation,
        DATA_SOURCE_SHA,DATA_SOURCE_SHA,CONTRACT_SHA)
    law=estimator.condition(query.capture_id,query.features)
    group=encode_group(query,law,[p for p in catalog(query) if p["image_mode"]=="copy"])
    prefix=str((actual/"native"/"00").relative_to(output))
    raw=read(actual/"native"/"00"/"INPUT.tsv",seal["files"][prefix+"/INPUT.tsv"])
    good=read(actual/"native"/"00"/"OUTPUT.tsv",seal["files"][prefix+"/OUTPUT.tsv"])
    if group.raw!=raw:raise ValueError("same actual paid group; this reconstruction is only offline qualification")
    parse_group(good,group)
    rows=[line.split("\t") for line in good.decode("ascii").splitlines()]
    def mutate(tag,column,value):
        changed=copy.deepcopy(rows);target=next(r for r in changed if r[0]==tag)
        target[column]=value
        return ("\n".join("\t".join(r) for r in changed)+"\n").encode("ascii")
    bad_order=copy.deepcopy(rows);action=next(r for r in bad_order if r[0]=="ACTION")
    action[3]="0.00000000000000000e+00";action[4]="-1.00000000000000000e+00"
    mutations=(
        ("schema",mutate("HEPTA_STOCHASTIC_FINITE_NDU_RESULT_V1",0,"WRONG_RESULT")),
        ("authority",mutate("AUTHORITY",1,"ALLOW")),
        ("binding",mutate("BIND",1,"0"*64)),
        ("input",mutate("INPUT",1,"0"*64)),
        ("profile",mutate("PROFILE",4,"0000000000000000")),
        ("counts",mutate("COUNTS",2,str(len(group.layers)+1))),
        ("work",mutate("ROOT",7,"10000001")),
        ("nonfinite-word",mutate("ACTION",3,"nan")),
        ("reversed-endpoints",("\n".join("\t".join(r) for r in bad_order)+"\n").encode("ascii")),
    )
    for i,(name,raw) in enumerate(mutations):
        write(where/(str(i).zfill(2)+"_"+name+".tsv"),raw,raw=True)
        evidence.reject("native-result-reject:"+name,lambda raw=raw:parse_group(raw,group),(ValueError,),observe)
    result=evidence.summary();result.update(native_calls_added=0,model_calls_added=0,
        original_input=identity(group.raw),original_output=identity(good),
        group_reconstruction_scope="offline after complete selection seal; never a paid production decision")
    write(where/"SUMMARY.json",result);return result
