"""Independent whole mutation reconstruction and exact code/path checks."""
from fractions import Fraction as F
import jp_contract as J
import jp_registry as Registry
import q4_read_exact as R
import q4_read_graph as RG
import dcr_control as C
import jpr_main as Main


def reconstruct(base,path,operation):
    parents=[];old=base
    for key in path:
        parents.append((old,key));old=old[key]
    if operation=="old_gamma":child={"q":["4","5"]}
    elif operation=="zero":child={"q":["0","1"]}
    elif operation=="quarter":child={"q":["1","4"]}
    elif operation=="refund":child=8
    elif operation=="unregistered":child="not_registered"
    elif operation=="bad_sha":child="not_a_sha"
    elif operation=="zero_law":child=[{"q":["0","1"]}]*4
    elif operation=="drop_last":child=list(old[:len(old)-1])
    elif operation=="toggle":
        R.need(type(old) is bool,"NEGATIVE_BOOLEAN","negative")
        child=False if old else True
    elif operation in ("shift_q","shift_box"):
        def shifted(q):
            R.fields(q,("q",),"negative.rational")
            value=R.E.rational(q["q"],"negative.rational")
            return {"q":R.E.wire(value+F(1,4096),"negative.shift")}
        child=shifted(old) if operation=="shift_q" else [shifted(old[0]),shifted(old[1])]
    else:raise R.E.Rejected("NEGATIVE_OPERATION","negative","Registered operations only")
    for parent,key in reversed(parents):
        copied=dict(parent) if type(parent) is dict else list(parent)
        copied[key]=child;child=copied
    return child


def verify(read_raw,pins,context,guard):
    cache={}
    def get(name):
        raw=read_raw(name);R.equal(J.pin(raw),pins[name],"negative.pin."+name)
        if name not in cache:
            wire=R.E.parse(raw,J.FILE_CAP)
            R.need(R.E.encode(wire)==raw,"COMPLETE_CANONICAL_ORIGINAL",name)
            cache[name]=(wire,R.unpack(wire))
        return raw,cache[name][0],cache[name][1]
    graph=get("P00.GRAPH.json")[2]
    optimal=get("P00.OPTIMAL.json")[2]
    own=get("P00.SELECTED_OWN.json")[2]
    indexraw=read_raw("NEGATIVE_INDEX.json")
    R.equal(J.pin(indexraw),pins["NEGATIVE_INDEX.json"],"negative.index_pin")
    index=R.E.parse(indexraw,J.FILE_CAP)
    R.fields(index,("schema","cases","count","status","actual"),"negative.index")
    R.equal(index["schema"],"ndu.q4.joint-negative-index.v1","negative.schema")
    R.equal(index["count"],16,"negative.count")
    R.equal(index["status"],"CREATED_NOT_VERIFIED","negative.created_only")
    R.equal(index["actual"],None,"negative.actual")
    R.need(type(index["cases"]) is list and len(index["cases"])==16,"COMPLETE_NEGATIVE_REGISTRY","negative")
    results=[]
    for spec,row in zip(Registry.NEGATIVE_SPECS,index["cases"]):
        guard()
        name,route,base,path,operation,code,expected_path=spec
        raw,wire,_unused=get(base)
        expected_raw=R.E.encode(reconstruct(wire,path,operation))
        changed=read_raw(name+".json")
        R.need(changed==expected_raw and changed!=raw,"WHOLE_NON_NOOP_NEGATIVE",name)
        R.equal(J.pin(changed),pins[name+".json"],name+".pin")
        expected={"id":name,"route":route,"base":base,"base_pin":J.pin(raw),"path":list(path),
            "operation":operation,"file":name+".json","pin":J.pin(changed),"full_original_mutation":True,
            "non_noop":True,"expected":{"code":code,"path":expected_path}}
        R.equal(row,expected,name+".complete_lineage")
        mutant=R.unpack(R.E.parse(changed,J.FILE_CAP));observed=None
        try:
            if route=="optimal":C.table(graph,mutant,F(1,2),"P00_opt",None)
            elif route=="own":C.table(graph,mutant,F(1,2),"P00_own",optimal["choices"])
            elif route=="graph":RG.verify(mutant,(F(0),)*3)
            elif route=="ledger":C.ledger(graph,mutant)
            elif route=="decomposition":C.decomposition(graph,own,mutant)
            elif route=="candidate":Main.verify_candidates(context["points"],context["fixed_value"],context["fixed_decomposition"],mutant)
            elif route=="pending":R.equal(mutant,context["pending"],"joint.pending_state")
            elif route=="summary":R.equal(mutant,context["summary"],"joint.complete_summary")
            else:raise ValueError("Unknown negative route")
        except R.E.Rejected as error:
            observed={"code":error.code,"path":error.path}
        R.equal(observed,{"code":code,"path":expected_path},name+".registered_rejection")
        results.append({**expected,"rejected":True,"observed":observed})
        del mutant
    for name in cache:get(name)
    return {"schema":"ndu.q4.joint-negative-review.v1","cases":tuple(results),"count":16,
        "all_full_non_noop_rejected":True,"exact_code_and_path_preregistered":True,
        "new_root_constructions":0,"producer_negative_module_imported":False}
