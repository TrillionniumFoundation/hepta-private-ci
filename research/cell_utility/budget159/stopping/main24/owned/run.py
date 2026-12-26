"""Fresh local service, isolated kernel slot and private E6 model buffers."""
import gzip
import json
import os
from pathlib import Path
from struct import pack
from time import monotonic_ns

from ..run import CHECK, choose, expand, models, parse, pin, read, require, save
from ...events import scalar
from ...guard.native import packet, expected, WORK, MARK, WRITER, PINS

HERE = Path(__file__).resolve().parent
OWNER, SLOT = "cell-main24", "m24-writer"
INSTALL = dict(worker_sha256="66cafa9be89f637b5cff3ac4d66430d2282c16830399542db4920a44426d7498",
               backend_sha256="b657c65daaf6932af8847853e0952514b5ea973421d827917ef54504b2f52e98",
               catalog_sha256="e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9")


def inputs(a):
    note = read(CHECK,"milestone24.json")["rebuilt"]
    raw = a.checkpoint.read_bytes()
    require(pin(raw)==note["checkpoint"] and note["word"]==4592107454530065530,"input identity")
    bias = json.loads(gzip.decompress(raw))["network"]["b2"]
    parent = pack("<4d",*bias)
    change = scalar(note["word"])
    target = pack("<4d",*(x-change for x in bias[:3]),bias[3])
    require(pin(parent)==note["original"] and pin(target)==note["candidate"],"M24 words")
    return parent,target


def prepare(x,y):
    return packet(x,y,1.),x,x,WORK,MARK


def encode(parts):
    return [dict(bytes_hex=raw.hex()) for raw in parts]


def qualify(svc,client,parts):
    from tools.hia_agent_native_qualification import Session
    name,h,core,elf,limit,_ = PINS[WRITER]
    src = (Path(os.environ["M22"])/name).read_bytes()
    require(pin(src)["sha256"]==h,"source")
    session = Session(client,prefix=OWNER)
    case = dict(function=WRITER,arguments=encode(parts))
    load = dict(schema="hepta.hia.agent.workload.v2",cases=[case],warmup_iterations=0,
                repetitions=1,foreign_buffer_exports=[dict(function=WRITER,max_buffer_bytes=limit)])
    session.freeze(load,budget=dict(max_candidates=1,max_total_wall_ms=120000))
    program = session.import_program(src.decode(),format="hia-asm.v1")
    admission = session.verify(program)
    receipts = [admission["verification_receipt"]]
    built = session.emit(program,receipts=receipts)
    encoded = session.encoding(program,built)
    require(encoded["checks"] and all(r["status"]=="proved" for r in encoded["checks"]),"encoding")
    record = session.read_json(built["build_receipt"])
    ref = built["native_artifact"]
    image = session.read(ref)
    require(record["core_sha256"]==core and pin(image)==dict(bytes=38520,sha256=elf)
            and record["native_build"]["artifact_sha256"]==elf,"compiled program")
    receipts = receipts+[encoded["verification_receipt"]]
    result = session.evaluate(built,built,receipts=receipts)
    print("evaluate",result.get("outcome"),result.get("report_complete"),flush=True)
    measures = session.read_json(result["measurements"])
    require(all(result[k] is True for k in ("termination_confirmed","report_complete",
            "planned_workload_complete")) and result["outcome"]=="unchanged","evaluation")
    row, = measures["observations"]
    require(measures["planned_cases"]==1 and row["index"]==0 and
            all(row[k]==v for k,v in case.items()),"exact case")
    for k in ("baseline_vm","candidate_vm","baseline_native","candidate_native"):
        check_row(row[k],expected(parts))
    adoption = client.result("hia_adopt",dict(catalog_sha256=svc.catalog_sha256,
        request_key=OWNER+"/adopt",context=record["context"],target_slot=SLOT,
        expected_current=dict(generation="0",epoch="0"),candidate_artifact=ref,
        evaluation_receipt=result["evaluation_receipt"],verification_receipts=receipts))
    require(adoption["current"]==dict(generation="1",epoch="1") and
            adoption["active_artifact"]==ref,"new local slot")
    return ref,dict(source=h,core=core,elf=pin(image),evaluation=result["outcome"],
                    vm_steps=[row[k]["ledger"]["steps"] for k in ("baseline_vm","candidate_vm")],
                    generation=adoption["current"],encoding_checks=len(encoded["checks"]))


def check_row(row,truth):
    require(row["status"]=="returned" and row["values"]==[truth[0]]==[0] and
            type(row["values"][0]) is int,"qualification status")
    require(len(row["buffers"])==5,"arity")
    for i,(data,item) in enumerate(zip(truth[1:],row["buffers"],strict=True)):
        require(item==dict(argument=i,kind="readbuf" if i<2 else "mutbuf",
                           byte_length=len(data),sha256=pin(data)["sha256"]),"qualification buffer")


def recover(svc,lease,response,truth,kept):
    require(response["termination_confirmed"] is True and
            response["generation"]==lease["generation"]=="1" and
            response["artifact"]==lease["artifact"],"call provenance")
    items = response["buffers"]
    actual = [None]*5
    projected = [None]*5
    for item in items:
        i = item["argument"]
        require(type(i) is int and i in range(5) and actual[i] is None,"unique result")
        ref = item["artifact"]
        data,meta = svc.store.get(ref,kind="invocation-buffer")
        require(pin(data)["sha256"]==ref["sha256"]==item["sha256"] and
                meta==dict(lease=lease["id"],generation="1",artifact=lease["artifact"],
                           function=WRITER,argument=i,termination_confirmed=True),"stored provenance")
        kept.append((ref,data,meta))
        projected[i] = {k:v for k,v in item.items() if k!="artifact"}
        actual[i] = data
    require(len(items)==5 and tuple(actual)==truth[1:],"exact oracle bytes")
    check_row(dict(response,buffers=projected),truth)
    return actual[2],projected


def audit(svc,lease,calls):
    with svc.store.lock:
        rows = svc.store.db.execute("SELECT request_id,acquire_request_id,state,request,result,"
            "started_ns,completed_ns FROM hia_owned_lease_calls_v1").fetchall()
    require(len(rows)==len(calls) and {r[0] for r in rows}==set(calls),"one record per call")
    for key,acq,state,request,result,start,end in rows:
        args,response = calls[key]
        require((acq,state)==("lease","complete") and
                all(type(t) is str and t.isascii() and t.isdecimal() and
                    str(int(t))==t for t in (start,end)) and 0<int(start)<=int(end) and
                json.loads(request)==dict(acquire_request_id=acq,lease=lease,function=WRITER,
                                          arguments=args) and json.loads(result)==response,
                "service request and result")



def roundtrip(svc,ref,x,y):
    from hepta.hia_owned_leases import OwnedSlotLeases
    binding = dict(plan=pin((HERE/"PLAN.md").read_bytes()),parent=pin(x),target=pin(y))
    owner = svc.owned_slot_leases(OWNER,binding)
    intent = dict(target_slot=SLOT,expected_generation="1",expected_artifact=ref)
    lease = owner.acquire("lease",**intent)
    require(lease["generation"]=="1" and lease["artifact"]==ref and lease["slot"]==SLOT,"lease")
    calls,records,elapsed,kept = {},{},{},[]
    def invoke(key,before,after):
        parts = prepare(before,after)
        truth = expected(parts)
        args = encode(parts)
        t = monotonic_ns()
        response = owner.invoke("lease",key,WRITER,args)
        elapsed[key] = monotonic_ns()-t
        calls[key] = args,response
        audit(svc,lease,calls)
        data,records[key] = recover(svc,lease,response,truth,kept)
        require(data==after and data[24:]==before[24:],"fourth word")
        print(key,pin(data),flush=True)
        return data
    forward = invoke("forward",x,y)
    reverse = invoke("inverse",forward,x)
    require(owner.close(expected_acquisitions={"lease":intent})["closed"] is True,"close")
    summary = OwnedSlotLeases.observe(svc,OWNER,binding)
    require(summary["closed"] is True and summary["completed_invocations"]==2 and
            summary["pending_invocations"]==[],"terminal receipts")
    audit(svc,lease,calls)
    with svc.store.lock:
        require(not svc.store.db.execute("SELECT 1 FROM leases WHERE active=1").fetchall(),"released")
    for original,data,meta in kept:
        require(svc.store.get(original,kind="invocation-buffer")== (data,meta),"retained bytes")
    require(svc.identities==INSTALL,"component change")
    return (forward,reverse),dict(buffers=records,completed=2,pending=0,active=0,closed=True),elapsed



def main():
    from hepta.hia_agent_service import HIAAgentService
    from tools.hia_agent_native_qualification import ToolClient
    a = parse()
    t = monotonic_ns()
    x,y = inputs(a)
    svc = HIAAgentService(a.out/"service")
    require(svc.identities==INSTALL,"installation")
    with svc.store.lock:
        require(not svc.store.db.execute("SELECT 1 FROM slots").fetchall(),"empty")
    with (a.out/"tools.jsonl").open("x") as f:
        def log(obj):
            print(json.dumps(obj,sort_keys=True),file=f,flush=True)
        client = ToolClient(svc.call,validate=True,journal=log)
        ref,verified = qualify(svc,client,prepare(x,y))
    q = monotonic_ns()
    print(verified,flush=True)
    return a,svc,ref,verified,x,y,t,q


def replay(a,returned):
    from struct import unpack
    with models(a) as (assets,_):
        ctx,_,_,_,_,_,_,impl,_ = assets
        locked,worlds,choices = choose(a,assets)
        require(locked==read(HERE.parent,"choices.json"),"frozen forest")
        raw = a.checkpoint.read_bytes()
        counts = {}
        for label,buf in zip(("primary","parent"),returned,strict=True):
            model = json.loads(gzip.decompress(raw))
            model["network"]["b2"] = list(unpack("<4d",buf))
            checkpoint = gzip.compress(impl.edit.canonical(model),mtime=0)
            actor = impl.real_actor.make_actor(ctx,raw,checkpoint)
            require(actor.network["b2"].astype("<f8").tobytes()==buf,"recipient load")
            total = 0
            for world,reference in zip(worlds,choices,strict=True):
                tree,n = expand(ctx,actor,world)
                require(tree==reference[label],"action tree")
                total += n
            require(total==locked["tree_counts"][label+"_states"],"states")
            counts[label] = total
        changed = sum(t["primary"]!=t["parent"] for t in choices)
        return dict(trace=locked["trace"],changed=changed,worlds=len(worlds),states=counts)


def run():
    a,svc,ref,qualification,x,y,t,q = main()
    returned,records,cost = roundtrip(svc,ref,x,y)
    r = monotonic_ns()
    observed = replay(a,returned)
    clock = dict(prepare_ns=q-t,exchange_ns=r-q,invoke_ns=cost,replay_ns=monotonic_ns()-r)
    print(observed,clock,flush=True)
    save(a.out,"results.json",dict(installation=INSTALL,qualification=qualification,
        observations=observed,service=records,production_writes=0,payments=0))
    save(a.out,"time.json",clock)


if __name__=="__main__":
    run()
