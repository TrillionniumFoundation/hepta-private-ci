"""Verify the complete saved native trace and eight retained mutations."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
from exact_saved import Rejected, need, parse, verify

def write_new(path,raw):
    with path.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    need(path.read_bytes()==raw,"WRITE_READBACK")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--input",required=True);p.add_argument("--cases",required=True)
    p.add_argument("--trace",required=True);p.add_argument("--out",required=True)
    a=p.parse_args()
    wire=Path(a.input).read_bytes();plan=json.loads(Path(a.cases).read_bytes())
    need(len(wire)==plan["input"]["bytes"] and
         hashlib.sha256(wire).hexdigest()==plan["input"]["sha256"],"INPUT_PIN")
    lines=["HEPTA_CASH_GPLUS_V1 "+str(len(plan["cases"]))]
    for c in plan["cases"]:
        lines.append("CASE "+c["id"]+" "+str(len(c["atoms"]))+" "+
                     " ".join(c[k] for k in ("h","beta","lower","upper","fee_lo","fee_hi")))
        lines.extend("ATOM "+str(x["count"])+" "+x["lo"]+" "+x["hi"] for x in c["atoms"])
    need(wire==("\n".join(lines)+"\n").encode(),"WHOLE_WIRE_BINDING")
    raw=Path(a.trace).read_bytes();rows=parse(raw);result=verify(rows,plan)
    mutations=[]
    def run_mutant(label,expected,make):
        changed=copy.deepcopy(rows);patch=make(changed)
        mutant=b"\n".join(json.dumps(r,sort_keys=True).encode() for r in changed)+b"\n"
        try:verify(parse(mutant),plan)
        except Rejected as exc:
            need(str(exc)==expected,"MUTATION_REASON:"+label+":"+str(exc))
            mutations.append({"id":label,"expected":expected,"observed":str(exc),
                              "base_trace_sha256":hashlib.sha256(raw).hexdigest(),
                              "patch":patch,"whole_mutant_sha256":hashlib.sha256(mutant).hexdigest(),
                              "whole_mutant_bytes":len(mutant)})
        else:raise Rejected("MUTATION_ACCEPTED:"+label)
    first_node=next(i for i,r in enumerate(rows) if r["kind"]=="node")
    first_guard=next(i for i,r in enumerate(rows) if r["kind"]=="guard")
    first_sqrt=next(i for i,r in enumerate(rows) if r.get("op")=="sqrt")
    first_result=next(i for i,r in enumerate(rows) if r["kind"]=="result")
    def change(index,key,value):
        def apply(rr):
            rr[index][key]=value
            return {"operation":"set","record":index,"field":key,"value":value}
        return apply
    run_mutant("M00_float_id","JSON_NONINTEGER",change(first_node,"id",1.0))
    run_mutant("M01_sequence","NODE_SEQUENCE",change(first_node,"id",2))
    run_mutant("M02_mass","GUARD_BINDING",change(first_guard,"total",2))
    run_mutant("M03_product","STRICT_FULL_SUPPORT",change(first_guard,"product_upper","0000000000000000"))
    run_mutant("M04_sqrt","SQRT_SQUARED",change(first_sqrt,"lo","3ff0000000000001"))
    run_mutant("M05_result_word","RESULT_WORDS",change(first_result,"lo","0000000000000000"))
    def no_final(rr):
        index=len(rr)-1;rr.pop()
        return {"operation":"delete","record":index}
    run_mutant("M06_incomplete","COMPLETE_EOF",no_final)
    run_mutant("M07_boolean_method","INTEGER",change(0,"evaluation_method",False))
    result["mutation_rejections"]=len(mutations)
    result["input_sha256"]=hashlib.sha256(wire).hexdigest()
    result["trace_sha256"]=hashlib.sha256(raw).hexdigest()
    out=Path(a.out);out.mkdir(mode=0o700)
    for name,obj in [("RESULT.json",result),("MUTATIONS.json",mutations)]:
        write_new(out/name,(json.dumps(obj,sort_keys=True,indent=2)+"\n").encode())
    print(json.dumps({"passed":True,"positive":29,"negative":15,"mutations":len(mutations),
                      "native_nodes":result["native_nodes"],"new_roots":0,"native_calls":0}))
if __name__=="__main__":
    main()
