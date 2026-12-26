from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json,sys
from ..direct_flight.simulator import check,encode,digest
from ..direct_flight_labels.run import timing,bill
from ..direct_flight_uniform.run import save,strict
from ..direct_flight_uniform.tree import setup
from ..direct_flight_fsm.run import HERE as BASIS,BASIS as PRIOR,PRIOR as OLD,lock as prior_lock
from ..direct_flight_fsm.wire import decode_bank
from ..direct_flight_fsm.automaton import expand
from .opening import trial,fields,BASE,MODES,CLOCK
from .prefix import expected,risk


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","opening.py","prefix.py","test_cost.py",
         "../direct_flight_labels/run.py","../direct_flight_labels/opening.py",
         "../direct_flight_permit_live/stream.py","../direct_flight_socket/protocol.py",
         "../direct_flight_half/test_half.py","../direct_flight_fsm/run.py",
         "../direct_flight_fsm/wire.py","../direct_flight_fsm/automaton.py",
         "../direct_flight_fsm/source.json","../direct_flight_fsm/results.json",
         "../direct_flight_uniform/results.json","../direct_flight_uniform/solve.py",
         "../direct_flight_uniform/tree.py","../direct_flight_obscured/results.json",
         "../direct_flight/simulator.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def measure(order,sizes,outfile):
    observed,clocks = {},dict(order=order,labels=CLOCK,units="ns",modes={})
    denied = {}
    settings = [(k,1) for k in BASE]+[(k,d) for k in MODES for d in sorted(sizes)]
    def traverse(seq):
        return seq[::-1] if order=="1" else seq
    with ThreadPoolExecutor(max_workers=1) as pool:
        pool.submit(int,0).result()
        for mode,d in traverse(settings):
            key = mode+"-"+str(d)
            records = []
            cases = [(i,v) for i in range(d) for v in (10,30)]
            # Every legal product at least once. Give small menus at least 32 samples.
            indexed = list(enumerate(cases*max(1,(31+len(cases))//len(cases))))
            for session,(i,v) in traverse(indexed):
                wire,choice,elapsed,reads = trial(pool,session,mode,d,i,v)
                records.append((elapsed,reads))
                check(choice==(i,int(mode!="plain" and v==30)),"menu")
                item = dict(wire=wire,cases=len(indexed),unique=len(cases))
                check(observed.setdefault(key,item)==item,"opening sizes")
            clocks["modes"][key] = dict(elapsed=timing([x for x,_ in records]),
                                        reads=timing([x for _,x in records]))
        for d in traverse(sorted(sizes)):
            for issue in ("different","missing"):
                for i in (0,d-1):
                    wire,choice,elapsed,reads = trial(pool,999,"public",d,i,30,issue)
                    check(choice is None and denied.setdefault(issue,wire)==wire,"decline")
    base = observed["plain-1"]["wire"]
    for key,line in observed.items():
        mode,index = key.split("-")
        extra = fields(mode,int(index))
        check(line["wire"]==[n+extra*(i%2==0) for i,n in enumerate(base)],"control")
        line["added"] = bill(line["wire"])-bill(base)
    check(denied["different"]==denied["missing"]==base[:2]+[0,0],"sunk")
    Path(outfile).write_text(json.dumps(clocks,sort_keys=True,separators=(",",":"))+"\n")
    return dict(measured=observed,error=denied,sunk=bill(denied["different"]),
                lost_after_send=bill(base),issues=4*len(sizes))


def compare(row,terms,cold,b,s,wire,reference):
    n,m,k,total,gross = terms
    additions = {}
    for mode in MODES:
        def cost(d):
            return wire["measured"][mode+"-"+str(d)]["added"]
        additions[mode] = {"fixed":cost(b)+(n-1)*cost(1),"rotate":cost(b)+(n-1)*cost(s)}
    base = F(gross-22*m,2)
    net = tuple(base+F(v) for v in reference["increment"])
    check(net==tuple(z[-1] for z in row),"natural totals")
    stats = risk(row,wire["sunk"])
    after_send = risk(row,wire["lost_after_send"])
    minimum = min(net)
    full = {label:{key:minimum-bill for key,bill in account.items()}
            for label,account in additions.items()}
    check(full["field"]["fixed"]==F(reference["min_full"]),"explicit field")
    rollout = {}
    for label,copies in (("one",1),("per_scheduler",n)):
        rollout[label] = dict(attached=copies*cold,dedicated=copies*(cold+16),
                              uses=strict(copies*cold,minimum),
                              separate_uses=strict(copies*(cold+16),minimum))
    return dict(warm=stats,lost_after_echo=after_send["independent"],worst_after_fields=full,
                paid_both=base,vs_no_single=minimum-base,rollout=rollout,
                prefix_digest=digest(save(row)),binding_prefix=row[stats["binding"]])


def rates(core,wire):
    out = {}
    for key,line in core["tables"].items():
        n,m,k,total,gross = line["terms"]
        row = tuple(F(t*(gross-22*m),2*n) for t in range(n+1))
        out[key] = risk([row],wire["sunk"])
    return out


def run(order,clock_path):
    source = lock()
    check(order in ("0","1") and source==json.loads((HERE/"source.json").read_bytes()),"lock")
    data,core,prev = [json.loads((d/"results.json").read_bytes()) for d in (BASIS,PRIOR,OLD)]
    check(data["source"]==prior_lock() and data["prior"]==digest(core) and core["prior"]==digest(prev),
          "archive")
    sizes = {1}
    for entries in data["tables"].values():
        for item in entries.values():
            sizes.update((item["bank"]["states"],len(item["bank"]["roots"])))
    wire = measure(order,sizes,clock_path)
    out = dict(source=source,prior=digest(data),wire=wire,index=data["index"],
               control=save(rates(core,wire)),tables={})
    for token in sorted(data["tables"],reverse=order=="1"):
        origin = core["tables"][token]
        role,group,key = next(k.split("/") for k,v in core["index"].items() if v==token)
        older = prev["tables"][prev[role][group][key]]["hidden"]
        options = out["tables"][token] = {}
        for label,entry in data["tables"][token].items():
            bank = entry["bank"]
            b,s = len(bank["roots"]),bank["states"]
            paid = label=="paid"
            weights = tuple(map(F,(origin[label] if label!="prior" else older)["weights"]))
            rows,roots,echo = decode_bank(bytes.fromhex(bank["frame"]),paid,b)
            check(echo.hex()==bank["ack"],"bank ack")
            bits = expand(setup(origin["terms"][:4],paid)[0],paid,rows,roots)
            targets = options[label] = {}
            for goal,target in core["tables"].items():
                terms = tuple(target["terms"])
                ref = origin["transfer"][label]["targets"][goal]
                outcomes = expected(terms,paid,bits,weights)
                targets[goal] = save(compare(outcomes,terms,bank["cold"],b,s,wire,ref))
    return out


if __name__=="__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
