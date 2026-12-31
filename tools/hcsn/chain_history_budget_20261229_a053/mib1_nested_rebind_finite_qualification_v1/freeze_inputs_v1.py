"""Metadata-only fixed fixture and call-ledger authoring; no candidate imports."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
Q, M, G = 65536, 1073741824, (1 << 64) - 1
KEYS = (
    "history_constructor", "history_validator", "snapshot_constructor",
    "snapshot_validator", "premises_constructor", "premises_validator",
    "proposal_constructor", "rebind_entry", "mib1_loads", "mib1_constructor",
    "mib1_post_init", "mib1_dumps", "mib1_initial", "mib1_step",
    "ratio_bounds", "decision", "choose_or_keep", "rejection_constructor")

def vector(**values):
    assert set(values) <= set(KEYS)
    return {key: values.get(key, 0) for key in KEYS}

V = {}
V["accepted"] = vector(history_constructor=1, history_validator=5,
    snapshot_constructor=2, snapshot_validator=4, premises_constructor=1,
    premises_validator=2, proposal_constructor=1, rebind_entry=1,
    mib1_loads=4, mib1_constructor=5, mib1_post_init=5, mib1_dumps=1)
V["chain"] = vector(history_validator=3, snapshot_constructor=1,
    snapshot_validator=3, premises_validator=1, proposal_constructor=1,
    rebind_entry=1, mib1_loads=3, mib1_constructor=4, mib1_post_init=4, mib1_dumps=1)
V["entry_reject"] = vector(history_constructor=1, history_validator=4,
    snapshot_constructor=1, snapshot_validator=3, premises_constructor=1,
    premises_validator=2, rebind_entry=1, mib1_loads=3, mib1_constructor=3, mib1_post_init=3)
V["stale_same_history"] = vector(history_constructor=1, history_validator=5,
    snapshot_constructor=2, snapshot_validator=4, premises_constructor=1,
    premises_validator=1, rebind_entry=1, mib1_loads=4, mib1_constructor=4, mib1_post_init=4)
V["stale_new_history"] = dict(V["stale_same_history"],
    history_constructor=2, history_validator=6)
V["cursor_reject"] = vector(history_constructor=1, history_validator=2,
    snapshot_constructor=1, snapshot_validator=1, mib1_loads=1,
    mib1_constructor=1, mib1_post_init=1)
V["history_reject"] = vector(history_constructor=1, history_validator=1)
V["raw_reject"] = vector(history_constructor=1, history_validator=2,
    snapshot_constructor=1, snapshot_validator=1, mib1_loads=1)
V["generation_reject"] = vector(history_constructor=1, history_validator=2,
    snapshot_constructor=1, snapshot_validator=1)
V["premises_type_reject"] = vector(history_constructor=1, history_validator=4,
    snapshot_constructor=1, snapshot_validator=3, premises_validator=1,
    rebind_entry=1, mib1_loads=3, mib1_constructor=3, mib1_post_init=3)
V["premises_constructor_reject"] = vector(history_constructor=1, history_validator=2,
    snapshot_constructor=1, snapshot_validator=1, premises_constructor=1,
    premises_validator=1, mib1_loads=1, mib1_constructor=1, mib1_post_init=1)
V["chain_stale"] = vector(history_validator=2, snapshot_validator=2,
    rebind_entry=1, mib1_loads=2, mib1_constructor=2, mib1_post_init=2)
V["continuation"] = vector(mib1_constructor=2, mib1_post_init=2, mib1_dumps=2,
    mib1_step=2, ratio_bounds=4, decision=3, choose_or_keep=2)
V["continuation_first"] = dict(V["continuation"], mib1_loads=2,
    mib1_constructor=4, mib1_post_init=4)

for _kind in ("entry_reject", "stale_same_history", "stale_new_history",
              "cursor_reject", "history_reject", "raw_reject", "generation_reject",
              "premises_type_reject", "premises_constructor_reject", "chain_stale"):
    V[_kind]["rejection_constructor"] = 1

DEFAULT_HISTORY = {
    "stream_ref": "authored-stream-v1", "initial_instance_ref": "authored-uniform-X0-v1",
    "model_contract": "binary-symmetric-fixed-p-h;transition-then-emission:v1",
    "initial_law": "uniform-hidden-sign-at-X0:v1",
    "conditioning_basis": "ordered-Y-prefix-only;fixed-theta:v1"}
DEFAULT_PREMISES = {
    "old_all_models_inclusion_ref": "declared:all-old-models-not-authenticated",
    "authentic_labels_and_sampling_ref": "declared:external-labels-not-acquired",
    "independent_calibration_data_ref": "declared:independent-D-not-acquired",
    "simultaneous_new_box_coverage_ref": "declared:coverage-not-authenticated",
    "inclusion_scope": "every-fixed-model-in-the-entire-old-box",
    "calibration_role": "authentic-external-X;predictable-sampling",
    "independence_scope": "D-independent-of-entire-prediction-X-Y-given-fixed-theta"}

def ordinary(ident, old, prefix, cursor, interval, new, generation, basis):
    return {
        "id": ident, "kind": "independent", "purpose": basis,
        "current": {"box": old, "prefix": prefix, "cursor": cursor,
            "interval": interval, "generation": str(generation),
            "history_fields": {}, "raw_kind": "bytes"},
        "expected_current": "same_object",
        "new_box": {"kind": "tuple", "items": new},
        "premises": {"kind": "typed", "overrides": {}},
        "basis": basis, "expect": {"ok": True, "phase": "entry", "code": None},
        "call_vector": "accepted"}

def main():
    fixtures = {"fixtures/P08_MAX_HISTORY.bin": b"+-" * 32768,
                "fixtures/R21_TOO_LONG_HISTORY.bin": b"+" * 65537}
    for name, raw in fixtures.items():
        path = ROOT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
    p = []
    def add(*args):
        p.append(ordinary(*args))
    add("P00", [1,65535,0,65536], {"ascii":""}, 0, [M//2,M//2],
        [49152,57344,4096,8192], 0, "uniform-initial")
    add("P01", [16384,57344,0,65536], {"ascii":"+"}, 1, [M//4,7*M//8],
        [49152,57344,4096,8192], 7, "one-positive-observation")
    add("P02", [16384,57344,0,65536], {"ascii":"+"}, 1, [M//4,7*M//8],
        [16384,57344,0,65536], 7, "same-box-one-positive")
    add("P03", [8192,57344,0,65536], {"ascii":"+-+"}, 3, [0,M],
        [16384,49152,16384,49152], 2, "full-support")
    add("P04", [16384,57344,0,65536], {"ascii":"+"}, 1, [M//4,7*M//8],
        [49152,49152,4096,4096], 7, "one-positive-point-new-box")
    add("P05", [16384,57344,4096,61440], {"ascii":""}, 0, [M//2,M//2],
        [32768,49152,24576,40960], 12, "uniform-initial-nonfull-h")
    add("P06", [1,65535,0,65536], {"ascii":"+-+-+-"}, 6, [0,M],
        [1,65535,1,65535], G-1, "full-support-final-generation")
    add("P07", [32768,32768,0,65536], {"ascii":"++--"}, 4, [M//2,M//2],
        [32768,32768,32768,32768], 5, "half-likelihood-analytic")
    add("P08", [32768,32768,0,65536], {"file":"fixtures/P08_MAX_HISTORY.bin"},
        65536, [M//2,M//2], [32768,32768,32768,32768], 9,
        "half-likelihood-65536-byte-boundary-analytic-no-replay")
    chain = {"id":"K00", "kind":"chain", "current_from":"P01",
        "expected_from":"P01", "premises_from":"P01",
        "new_box":{"kind":"tuple","items":[50000,55000,6000,7000]},
        "basis":"same-history-second-nested-rebind",
        "expect":{"ok":True,"phase":"entry","code":None},"call_vector":"chain"}
    semantic = ordinary("S00", [49152,49152,0,0], {"ascii":"+"}, 1, [0,0],
        [49152,49152,0,0], 0, "false-all-model-inclusion-declaration-not-authenticated")
    semantic["semantic_witness"] = True
    r = []
    codes = (["BOX_FORMAT"]*3 + ["BOX_DOMAIN"]*6 + ["BOX_NOT_NESTED"]*4
        + ["STALE_OR_DIFFERENT_SNAPSHOT"]*6
        + ["CURSOR_HISTORY_MISMATCH","HISTORY_ENCODING","HISTORY_BOUND",
           "MODEL_CONTRACT","INITIAL_LAW","CONDITIONING_BASIS",
           "MIB1_FORMAT","MIB1_FORMAT","MIB1_FORMAT","GENERATION_RANGE",
           "GENERATION_EXHAUSTED","PREMISES_TYPE","INCLUSION_SCOPE",
           "CALIBRATION_ROLE","CALIBRATION_ROLE","INDEPENDENCE_SCOPE",
           "REFERENCE_FORMAT","REFERENCE_FORMAT","REFERENCE_FORMAT","REFERENCE_FORMAT","MIB1_FORMAT"])
    assert len(codes) == 40
    for i, code in enumerate(codes):
        row = deepcopy(p[5] if i in (11,12) else p[1])
        row.update(id="R%02d"%i, purpose="fixed-rejection", basis="not-a-coverage-positive")
        phase, vec = "entry", "entry_reject"
        if 13 <= i <= 18:
            vec = "stale_new_history" if i in (15,16,17) else "stale_same_history"
        elif i == 19:
            phase,vec = "construct_current","cursor_reject"
        elif 20 <= i <= 24:
            phase,vec = "construct_history","history_reject"
        elif 25 <= i <= 27:
            phase,vec = "construct_current","raw_reject"
        elif i == 28:
            phase,vec = "construct_current","generation_reject"
        elif i == 30:
            vec = "premises_type_reject"
        elif 31 <= i <= 38:
            phase,vec = "construct_premises","premises_constructor_reject"
        elif i == 39:
            phase,vec = "construct_current","cursor_reject"
        row["expect"]={"ok":False,"phase":phase,"code":code}
        row["call_vector"]=vec
        r.append(row)
    r[0]["new_box"]["kind"]="list"
    r[1]["new_box"]["items"][0]=True
    r[2]["new_box"]["items"]=[49152,57344,4096]
    for i, items in {
        3:[0,57344,4096,8192],4:[49152,Q,4096,8192],
        5:[57344,49152,4096,8192],6:[49152,57344,-1,8192],
        7:[49152,57344,4096,Q+1],8:[49152,57344,8192,4096],
        9:[8192,57344,4096,8192],10:[49152,60000,4096,8192],
        11:[32768,49152,0,40960],12:[32768,49152,24576,62000]}.items():
        r[i]["new_box"]["items"]=items
    r[13]["expected_current"]={"box":[8192,57344,0,65536]}
    r[14]["expected_current"]={"interval":[M//4-1,7*M//8]}
    r[15]["expected_current"]={"prefix":{"ascii":"-"}}
    r[16]["expected_current"]={"history_fields":{"stream_ref":"other-stream"}}
    r[17]["expected_current"]={"history_fields":{"initial_instance_ref":"other-initial-instance"}}
    r[18]["expected_current"]={"generation":"8"}
    r[19]["current"]["cursor"]=2
    r[20]["current"]["prefix"]={"ascii":"+?"}
    r[21]["current"].update(prefix={"file":"fixtures/R21_TOO_LONG_HISTORY.bin"},cursor=65537)
    for i,key in ((22,"model_contract"),(23,"initial_law"),(24,"conditioning_basis")):
        r[i]["current"]["history_fields"][key]="wrong-declared-contract"
    for i,kind in ((25,"bytearray"),(26,"short31"),(27,"bad_magic")):
        r[i]["current"]["raw_kind"]=kind
    r[28]["current"]["generation"]=True
    r[29]["current"]["generation"]=str(G)
    r[30]["premises"]={"kind":"dict","value":{"n":"100","successes":"90"}}
    for i,key,value in (
        (31,"inclusion_scope","one-unknown-true-parameter-only"),
        (32,"calibration_role","labels-of-this-prediction-trajectory"),
        (33,"calibration_role","unlabeled-Y-as-an-anchor"),
        (34,"independence_scope","independent-only-of-observed-Y"),
        (35,"old_all_models_inclusion_ref",""),
        (36,"old_all_models_inclusion_ref","   "),
        (37,"old_all_models_inclusion_ref","x"*513),
        (38,"old_all_models_inclusion_ref","non-ASCII-\u03b8")):
        r[i]["premises"]["overrides"][key]=value
    r[39]["current"].update(prefix={"ascii":""},cursor=0,interval=[0,0])
    stale = {"id":"R40","kind":"chain","current_from":"K00",
        "expected_from":"P01","premises_from":"P01",
        "new_box":{"kind":"tuple","items":[50000,55000,6000,7000]},
        "basis":"reject-earlier-generation-after-accepted-chain",
        "expect":{"ok":False,"phase":"entry","code":"STALE_OR_DIFFERENT_SNAPSHOT"},
        "call_vector":"chain_stale"}
    cases = p+[chain,semantic]+r+[stale]
    tracks = [
        {"id":"C00","from":"P00","suffix":"+-++","true_p":[4,5],"true_h":[1,10]},
        {"id":"C01","from":"P01","suffix":"--++","true_p":[4,5],"true_h":[1,10]},
        {"id":"C02","from":"P03","suffix":"+-+-","true_p":[2,5],"true_h":[3,5]},
        {"id":"C03","from":"P05","suffix":"++--","true_p":[2,3],"true_h":[3,5]}]
    ids = [x["id"] for x in cases]+[t["id"]+"_%02d"%j for t in tracks for j in range(1,5)]
    totals = vector()
    ledger=[]
    for row in cases:
        v=V[row["call_vector"]]
        ledger.append({"id":row["id"],"phase":row["expect"]["phase"],"calls":v})
        for key in KEYS:
            totals[key]+=v[key]
    for track in tracks:
        for j in range(1,5):
            v=V["continuation_first" if j==1 else "continuation"]
            ledger.append({"id":track["id"]+"_%02d"%j,"phase":"continuation","calls":v})
            for key in KEYS:
                totals[key]+=v[key]
    expected={"value_records":52,"all_model_basis_positive_records":9,
        "accepted_chain_records":1,"semantic_noncoverage_records":1,
        "expected_rejections":41,"constructor_rejections":19,"entry_rejections":22,
        "accepted_proposals":11,"continuation_records":16,"candidate_records":68,
        "reference_records":68,"reference_weight_updates":21,
        "long_history_filter_updates":0,"risk_differences":32,
        "candidate_profile":totals}
    assert len(cases)==52 and len(ids)==68 and len(set(ids))==68
    assert totals["rebind_entry"]==33 and totals["mib1_step"]==32 and totals["ratio_bounds"]==64
    document={"schema":"a053.mib1-rebind.fixed-inputs.v1","status":"SOURCE_ONLY",
        "defaults":{"history":DEFAULT_HISTORY,"premises":DEFAULT_PREMISES},
        "fixtures":{name:{"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
                    for name,raw in fixtures.items()},
        "cases":cases,"continuations":tracks,"record_ids":ids,"call_vectors":V,
        "expected":expected,"authentic_labels":None,"external_calibration_data":None,
        "author_constructed_only":True,"consumer_calls":0,"old_panel_reruns":0}
    for name,value in (("QUALIFICATION_INPUTS_V1.json",document),
                       ("EXACT_CALL_LEDGER_V1.json",{"records":ledger,"totals":totals,
                         "basis":"static call-graph accounting; not actual execution"})):
        with (ROOT/name).open("x",encoding="utf-8") as stream:
            json.dump(value,stream,ensure_ascii=True,sort_keys=True,indent=2)
            stream.write("\n")
    print(json.dumps({"metadata_only":True,"expected":expected,"candidate_calls":0}))

if __name__=="__main__":
    main()

