"""Separate reconstruction and exact designated rejection of all mutations."""
from fractions import Fraction as F
import json
import q4_read_exact as R
import q4_read_graph as Graph
import dcr_control as Values
import cell_contract as K


def wire(obj):
    return (json.dumps(R.pack(obj),sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")


def rebuild(base,path,operation):
    ancestors=[];value=base
    for key in path:
        ancestors.append((value,key));value=value[key]
    if operation=="plus_one":
        R.need(type(value) is int,"MUTATION_TYPE","integer");replacement=value+1
    elif operation=="zero4":
        R.need(type(value) in (tuple,list) and len(value)==4,"MUTATION_TYPE","law")
        replacement=[F(0)]*4
    elif operation=="old_gamma":replacement=F(4,5)
    elif operation=="drop_last":
        R.need(type(value) in (list,tuple) and len(value)>0,"MUTATION_TYPE","list")
        replacement=list(value)[:-1]
    elif operation=="shift_box":
        a,b=R.box(value);replacement=[a+F(1,64),b+F(1,64)]
    elif operation=="bad_label":replacement="unregistered"
    elif operation=="zero":replacement=F(0)
    elif operation=="minus_one":replacement=R.bounded(value)-F(1)
    elif operation=="empty":replacement=[]
    elif operation=="toggle":
        R.need(type(value) is bool,"MUTATION_TYPE","boolean");replacement=not value
    else:raise ValueError("Unknown fixed mutation")
    for parent,key in reversed(ancestors):
        copied=dict(parent) if type(parent) is dict else list(parent)
        copied[key]=replacement;replacement=copied
    return replacement


def verify(fetch,baseline,guard):
    sources={"graph":K.point_file(0,"GRAPH"),"optimal":K.point_file(0,"OPTIMAL"),
        "own":K.point_file(0,"SELECTED_OWN"),"ledger":K.point_file(0,"CHARGES"),
        "bound":"cells/C000.json","journal":"JOURNAL.json","summary":"SUMMARY.json"}
    index=R.unpack(K.strict_json(fetch("NEGATIVE_INDEX.json")))
    R.fields(index,("schema","records","count","created_not_verified","actual"),"negative.index")
    R.equal(index["schema"],"ndu.q4.cell-negative-index.v1","negative.schema")
    R.equal(index["count"],16,"negative.count");R.equal(index["created_not_verified"],True,"negative.created")
    R.equal(index["actual"],None,"negative.actual")
    R.need(type(index["records"]) in (list,tuple) and len(index["records"])==16,"ALL_NEGATIVES","negative")
    reviews=[];raw_cache={}
    for spec,kept in zip(K.NEGATIVE_SPECS,index["records"]):
        guard();ident,kind,path,operation,code,where=spec
        source=sources[kind]
        if source not in raw_cache:raw_cache[source]=fetch(source)
        original=raw_cache[source]
        R.need(type(original) is bytes and original==wire(baseline[kind]),
               "NEGATIVE_RAW_BINDING","negative.validated_base."+ident)
        expected_bad=rebuild(baseline[kind],path,operation)
        filename="negative/"+ident+".json";bad_raw=fetch(filename)
        R.need(bad_raw!=original,"NON_NOOP",ident)
        R.need(type(bad_raw) is bytes and bad_raw==wire(expected_bad),
               "NEGATIVE_RAW_BINDING","negative.full_reconstruction."+ident)
        expected={"id":ident,"kind":kind,"source_file":source,"source_pin":K.pin(original),
            "path":path,"operation":operation,"file":filename,"pin":K.pin(bad_raw),
            "non_noop":True,"expected_code":code,"expected_path":where}
        R.equal(kept,expected,"negative.registered."+ident)
        bad=R.unpack(K.strict_json(bad_raw))
        rejected=None
        try:
            if kind=="graph":Graph.verify(bad,(F(0),F(0),F(0)))
            elif kind=="optimal":Values.table(baseline["graph"],bad,F(1,2),"C000_opt")
            elif kind=="own":Values.table(baseline["graph"],bad,F(1,2),"C000_own",baseline["choices"])
            elif kind=="ledger":Values.ledger(baseline["graph"],bad)
            elif kind=="bound":R.equal(bad,baseline[kind],"cell.C000.complete_bound")
            elif kind=="journal":R.equal(bad,baseline[kind],"journal.full")
            elif kind=="summary":R.equal(bad,baseline[kind],"summary.full")
            else:raise ValueError("Unregistered validator")
        except R.E.Rejected as exc:
            rejected={"code":exc.code,"path":exc.path}
        R.equal(rejected,{"code":code,"path":where},"negative.exact_rejection."+ident)
        reviews.append({"id":ident,"code":code,"path":where,"non_noop":True,
                        "complete_base_and_mutation_verified":True})
    return {"schema":"ndu.q4.cell-negative-review.v1","count":16,"records":reviews,
            "all_designated_relations_rejected":True,"new_root_calls":0,"actual":None}
