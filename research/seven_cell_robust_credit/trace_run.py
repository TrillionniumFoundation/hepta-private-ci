"""Run the issue, delivery and reader stages in distinct processes, committing all orders before sending."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import os
import subprocess
import sys
from trace_source import HERE,check,digest,dump,put,rows


def deliver(module,free,memory,orders,arm,dest,ticket):
    from stack_live import Stack
    from dialogue_send import send
    from dialogue_native import Native
    api=Stack(module)
    try:
        class Driver:
            call=Native.call
        driver=Driver()
        driver.api=api.f
        driver.calls=api.calls
        return send(driver,free,memory,orders,arm,dest,ticket)
    finally:
        api.close()


def respond(models,free,orders,slot,manifest,invoice):
    from trace_fit import readout
    from trace_text import predict
    ticket=json.loads(manifest.read_bytes())
    bill=json.loads(invoice.read_bytes())
    name=bill["arm"]
    check(bill["ticket"]==digest(manifest) and digest(free/"turns")==ticket["free"],"free input")
    order=orders/(name+".bin")
    check(digest(order)==ticket["orders"][name] and digest(orders/"base")==ticket["base"],"prior choices")
    packets=slot/"packets"
    check(digest(packets)==bill["payload"] and packets.stat().st_size==bill["bytes"],"packet store")
    active=[]
    paid=[]
    output=[]
    with packets.open("rb") as handle:
        for b,row,base in zip(order.read_bytes(),rows(free/"turns"),rows(orders/"base"),strict=True):
            check(row[0]==base[0] and b in (0,1),"position")
            if b:
                item=json.loads(handle.readline())
                check(len(item)==min(3,2*row[3]) and row[3],"history")
                active.append(row)
                paid.append(item)
            output.append(base[1])
        check(not handle.read(1) and len(paid)==bill["orders"],"delivered set")
    if active:
        answers,_=predict(models,readout(),"paid",active,paid)
        for item,value in zip(active,answers,strict=True):
            output[item[0]]=value
    put(slot/"answers",b"".join(dump([i,y]) for i,y in enumerate(output)))
    return dict(arm=name,delivery=digest(invoice),answers=digest(slot/"answers"),positions=len(output))


def execute(module,models,fit,free,memory,dest,*extra):
    dest.mkdir(mode=0o700)
    env=dict(os.environ,OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",PYTHONHASHSEED="0")
    def invoke(output,*args):
        raw=subprocess.check_output([sys.executable,"-B","-s",*args],cwd=dest,env=env)
        info=json.loads(raw)
        put(output,raw)
        return info
    issue=dest/"issue"
    orders=dest/"orders"
    stage=invoke(issue,HERE/"trace_route.py",module,models,fit,free,orders,*extra)
    def use(name):
        slot=dest/name
        bill=dest/(name+".bill")
        receipt=dest/(name+".result")
        invoice=invoke(bill,HERE/"trace_run.py","delivery",module,free,memory,orders,name,slot,issue)
        answer=invoke(receipt,HERE/"trace_run.py","respond",models,free,orders,slot,issue,bill)
        check(invoice["arm"]==answer["arm"]==name,"reader identity")
        return name,dict(bill=digest(bill),receipt=digest(receipt))
    with ThreadPoolExecutor(3) as pool:
        outputs=dict(pool.map(use,stage["orders"]))
    return dict(issue=digest(issue),arms=outputs,code=digest(Path(__file__)),transport=digest(HERE/"dialogue_send.py"))


if __name__=="__main__":
    mode=sys.argv[1]
    if mode=="delivery":
        args=list(map(Path,sys.argv[2:]))
        args[4]=str(args[4])
        result=deliver(*args)
    elif mode=="respond":
        result=respond(*map(Path,sys.argv[2:]))
    else:
        check(mode=="execute","task")
        result=execute(*[Path(s).resolve() for s in sys.argv[2:8]],*sys.argv[8:])
    print(json.dumps(result,sort_keys=True,indent=2))
