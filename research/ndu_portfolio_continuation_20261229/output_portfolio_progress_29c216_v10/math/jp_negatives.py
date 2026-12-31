"""Sixteen whole registered mutations; no numerical solver or graph calls."""
from fractions import Fraction as F
import json
import jp_contract as J
import jp_registry as Registry


def encode(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")


def parse(raw):
    def unique(items):
        out={}
        for k,v in items:
            J.need(k not in out,"Unique mutation input keys");out[k]=v
        return out
    def reject(_):raise ValueError("No JSON float/nonfinite")
    return json.loads(raw.decode(),object_pairs_hook=unique,parse_float=reject,parse_constant=reject)


def replacement(tree,path,operation):
    value=tree
    for key in path:value=value[key]
    if operation=="old_gamma":return {"q":["4","5"]}
    if operation=="zero":return {"q":["0","1"]}
    if operation=="quarter":return {"q":["1","4"]}
    if operation=="refund":return 8
    if operation=="unregistered":return "not_registered"
    if operation=="bad_sha":return "not_a_sha"
    if operation=="zero_law":return [{"q":["0","1"]} for _ in range(4)]
    if operation=="drop_last":return value[:-1]
    if operation=="toggle":
        J.need(type(value) is bool,"Boolean registered mutation")
        return not value
    def shifted(q):
        J.need(type(q) is dict and set(q)=={"q"},"Full tagged rational mutation")
        v=F(int(q["q"][0]),int(q["q"][1]))+F(1,4096)
        return {"q":[str(v.numerator),str(v.denominator)]}
    if operation=="shift_q":return shifted(value)
    if operation=="shift_box":
        J.need(type(value) is list and len(value)==2,"Complete interval mutation")
        return [shifted(q) for q in value]
    raise ValueError("Unregistered mutation operation")


def replace_path(tree,path,value):
    if not path:return value
    head,tail=path[0],path[1:]
    copied=dict(tree) if type(tree) is dict else list(tree)
    copied[head]=replace_path(tree[head],tail,value)
    return copied


def produce(read_raw,emit,guard):
    cache={};rows=[]
    for name,route,base,path,operation,code,expected_path in Registry.NEGATIVE_SPECS:
        guard();raw=read_raw(base);p=J.pin(raw)
        if base not in cache:
            tree=parse(raw);J.need(encode(tree)==raw,"Canonical full base")
            cache[base]=(p,tree)
        J.need(J.same(p,cache[base][0]),"Each reuse rereads whole raw original")
        tree=cache[base][1]
        mutated=encode(replace_path(tree,path,replacement(tree,path,operation)))
        J.need(mutated!=raw and len(mutated)<=J.FILE_CAP,"Full non-no-op within cap")
        filename=name+".json";emit(filename,mutated)
        rows.append({"id":name,"route":route,"base":base,"base_pin":p,"path":list(path),
            "operation":operation,"file":filename,"pin":J.pin(mutated),"full_original_mutation":True,
            "non_noop":True,"expected":{"code":code,"path":expected_path}})
    index={"schema":"ndu.q4.joint-negative-index.v1","cases":rows,"count":16,
           "status":"CREATED_NOT_VERIFIED","actual":None}
    emit("NEGATIVE_INDEX.json",encode(index))
    return index
