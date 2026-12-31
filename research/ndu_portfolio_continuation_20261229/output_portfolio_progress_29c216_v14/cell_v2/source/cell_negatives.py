"""Sixteen full non-no-op mutations; creates inputs, never validates them."""
from fractions import Fraction as F
import json
import cell_contract as K

BASES={"graph":K.point_file(0,"GRAPH"),"optimal":K.point_file(0,"OPTIMAL"),
       "own":K.point_file(0,"SELECTED_OWN"),"ledger":K.point_file(0,"CHARGES"),
       "bound":"cells/C000.json","journal":"JOURNAL.json","summary":"SUMMARY.json"}


def encode(obj):
    raw=(json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")
    if len(raw)>K.FILE_CAP:raise ValueError("Complete negative byte cap")
    return raw


def changed(value,operation):
    def word(q):return {"q":[str(q.numerator),str(q.denominator)]}
    def rational(x):
        if type(x) is not dict or set(x)!={"q"}:raise ValueError("Saved rational")
        a,b=x["q"];q=F(int(a),int(b))
        if [str(q.numerator),str(q.denominator)]!=[a,b]:raise ValueError("Canonical rational")
        return q
    if operation=="plus_one":
        if type(value) is not int:raise ValueError("Integer mutation")
        return value+1
    if operation=="zero4":
        if type(value) is not list or len(value)!=4:raise ValueError("Four law derivatives")
        return [word(F(0)) for _ in range(4)]
    if operation=="old_gamma":return word(F(4,5))
    if operation=="drop_last":
        if type(value) is not list or not value:raise ValueError("Nonempty list")
        return value[:-1]
    if operation=="shift_box":
        if type(value) is not list or len(value)!=2:raise ValueError("Interval mutation")
        return [word(rational(x)+F(1,64)) for x in value]
    if operation=="bad_label":return "unregistered"
    if operation=="zero":return word(F(0))
    if operation=="minus_one":return word(rational(value)-1)
    if operation=="empty":return []
    if operation=="toggle":
        if type(value) is not bool:raise ValueError("Boolean mutation")
        return not value
    raise ValueError("Unknown registered mutation")


def rebuild(base,path,operation):
    if not path:return changed(base,operation)
    key=path[0]
    if type(base) is dict:
        copy=dict(base)
    elif type(base) is list:
        copy=list(base)
    else:raise ValueError("Mutation path container")
    copy[key]=rebuild(base[key],path[1:],operation)
    return copy


def produce(fetch,emit,guard):
    cache={};records=[]
    for ident,kind,path,operation,code,where in K.NEGATIVE_SPECS:
        guard();name=BASES[kind]
        if name not in cache:
            raw=fetch(name);cache[name]=(raw,K.strict_json(raw))
        base_raw,base=cache[name]
        bad=encode(rebuild(base,path,operation))
        if bad==base_raw:raise ValueError("No-op negative is forbidden")
        file="negative/"+ident+".json";emit(file,bad)
        records.append({"id":ident,"kind":kind,"source_file":name,"source_pin":K.pin(base_raw),
            "path":path,"operation":operation,"file":file,"pin":K.pin(bad),
            "non_noop":True,"expected_code":code,"expected_path":where})
    index={"schema":"ndu.q4.cell-negative-index.v1","records":records,
           "count":16,"created_not_verified":True,"actual":None}
    emit("NEGATIVE_INDEX.json",encode(index))
    return index
