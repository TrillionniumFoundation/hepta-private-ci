"""Issue labels for E without a path to annotations. The controller API receives only prior cardinality flags."""
import json
import os
import subprocess
from pathlib import Path
import sys
from follow_issue import restored
from intent_pack import ARMS
from intent_host import SYSTEMS
from mixed_head import LOCK, issue
from quarter_bare import mapped
from sense_prepare import HERE, check, digest, dump, put
import shift_gate as gate
from trace_source import rows

INPUTS = "75b442211d2c224dbee798bbd1a1e338a2ab9e66a4f7bbe7691ca9f73ea9ca09"
PROOF = "1559a8c60b46936139ba7f3d5e0bff056461b4be574749a643ebc17157811074"


def infer(api,guard,old,prior,member,free,save,spec):
    domain = member if member in SYSTEMS else "Mix"+member
    check(digest(free/"items")==spec["free"],"frozen features")
    diag = issue(api,guard,domain,"B",old/domain/"fit",prior,free,save)
    check(diag["n"]==spec["n"] and diag["features"]==spec["free"],"full order")
    labels = diag["vocabulary"]
    arm = ARMS[restored()["selected"][SYSTEMS.index(domain)]]
    check(arm=="safe","recovered B")
    def mask(a):
        return sum(1<<labels.index(x) for x in a)
    book = mask(["BookRestaurant"]) if "BookRestaurant" in labels else 0
    data = []
    for i,_,a,_,_ in rows(save):
        original = a["base"]
        one = a["one"]
        valid = guard(mask(original),mask(one),book)
        allowed = len(original)<2 and "BookRestaurant" not in set(one)-set(original)
        check(valid in (0,1) and valid==allowed,"top guard")
        top = one if allowed else original
        choices = dict(base=original,pair=a[arm],exact=a["exact_safe"],one=one,top=top)
        data.append((member,i,choices))
    return data,diag


def panels(data):
    size = min(map(len,data))
    block = min(128,size)
    limit = size//block*block
    yield "single",data[0],None
    yield "mixed",data[1],None
    for k,sides in (("single_first",(0,1)),("mixed_first",(1,0))):
        yield k,[row for p in range(0,limit,block) for d in sides for row in data[d][p:p+block]],block


def emit(folder,fn,domain,arrays,edge):
    receipts = {}
    for label,panel,block in panels(arrays):
        file = folder/label
        controller = gate.Stream(fn,edge)
        with file.open("xb") as f:
            for j,(member,i,options) in enumerate(panel):
                decisions = controller.before()
                check(all(x in (0,1) for x in decisions),"controller")
                a = dict(options)
                for name,q in zip(gate.NAMES,decisions,strict=True):
                    a[name] = a["top"] if q else a["pair"]
                f.write(dump([j,member,i,a,decisions]))
                controller.after(len(a["base"])>1)
        receipts[label] = dict(count=len(panel),block=block,file=digest(file))
    return receipts


def run(stack,old,prior,kernel,domain,first,second,out):
    from stack_live import Stack
    check(digest(HERE/"shift_source.json")==INPUTS and digest(HERE/"shift_gate.json")==PROOF,"selection")
    # Keep the proof process separate so no mapped library name is recycled.
    audit = subprocess.check_output([sys.executable,"-B","-E","-s","-S",HERE/"shift_gate.py",kernel])
    check(audit==(HERE/"shift_gate.json").read_bytes(),"window proof")
    check(digest(HERE/"mixed_head.py")=="922abed9314e81b33acabe1559cc48ea0cee3cba2b3d0768014e2f35839aabe2","proposal code")
    check(domain in SYSTEMS,"role")
    spec = json.loads((HERE/"shift_source.json").read_bytes())["domains"]
    out.mkdir(mode=0o700)
    owned = []
    api = Stack(stack)
    try:
        guard = mapped(old/"guard",LOCK,"mixed",owned)["set_wide"]
        fn = mapped(kernel,gate.LOCK,"shift",owned)["shift_pick"]
        arrays = []
        models = {}
        for member,folder in ((domain[3:],first),(domain,second)):
            data,diag = infer(api,guard,old,prior,member,folder,out/(member+".bin"),spec[member])
            arrays.append(data)
            models[member] = diag
        edge = gate.thresholds()[domain]
        tickets = emit(out,fn,domain,arrays,edge)
        return dict(code=digest(Path(__file__)),domain=domain,phase="E",models=models,streams=tickets,
                    gate=PROOF,plan=gate.PLAN,source=INPUTS,edge=edge)
    finally:
        api.close()
        for fd in owned:
            os.close(fd)


if __name__=="__main__":
    a = sys.argv
    v = run(*map(Path,a[1:5]),a[5],*map(Path,a[6:9]))
    print(json.dumps(v,sort_keys=True,indent=2))
