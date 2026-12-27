"""Archive sender, learner and ordered action commitment. No matching of current outcomes."""
from pathlib import Path
from hashlib import sha256
from struct import pack
from itertools import product
from time import process_time_ns,perf_counter_ns
from base64 import b64encode
import resource
import json
import sys
import zlib

from .cell import LANE,Client,STUDENTS,RULES,require
from ..student_teacher_crossstream.replay import TEACHERS,archive,families,live

HERE=Path(__file__).resolve().parent
SOURCES=("PLAN.md","cell.py","test_cell.py","actions.py","score.py","report.py")
QUOTAS=sorted([q for q in product(range(13),repeat=3) if 1<=sum(q)<=12],key=lambda q:(sum(q),q))


class Archive:
    """Trusted simulation sender. Only the selected packet crosses into a candidate."""
    def __init__(self,traces):
        self.traces=traces
        self.closed=[[],[],[]]

    def feedback(self):
        if min(map(len,self.closed))<24:
            return None
        frames=[]
        for t,bank in enumerate(self.closed):
            choices=[b""]
            for k in range(1,13):
                rows=bytearray()
                for j in range(k):
                    position=((2*j+1)*len(bank))//(2*k)
                    h,yes=bank[position]
                    rows.extend(pack("<HBH",LANE*t+position,int(yes),h))
                choices.append(bytes(rows))
            frames.append(choices)
        return frames

    def stage(self,ids):
        bindings=[]
        for uid in ids:
            for t,teacher in enumerate(TEACHERS):
                for _,messages in sorted(self.traces[teacher][uid].items()):
                    h=None
                    for kind,item in live(messages,"service_lookup"):
                        if kind=="query":
                            require(h is None)
                            h=item[0]
                        else:
                            require(kind=="outcome" and h is not None)
                            j=len(self.closed[t])
                            require(j<LANE)
                            bindings.append((t*LANE+j,h))
                            self.closed[t].append((h,item>=2))
                            h=None
                    require(h is None)
        return bindings


def evaluate(groups,traces):
    source=Archive(traces)
    stream=[]
    commitment=sha256()
    events=0
    lengths=[]
    for _,ids in groups:
        options=source.feedback()
        queries=source.stage(ids)
        events+=len(queries)
        lengths.append(len(queries))
        digest=sha256()
        for sid,h in queries:
            digest.update(pack("<HH",sid,h))
        commitment.update(digest.digest())
        stream.append((options,queries))
    invoices=[]
    for q in QUOTAS:
        client=Client(q,True)
        for options,queries in stream:
            packet=b"\0" if options is None else bytes([sum(q)])+b"".join(
                lane[k] for lane,k in zip(options,q,strict=True))
            client.receipt(packet)
            masks=[client.decide(h) for _,h in queries]
            client.close(queries)
            commitment.update(bytes(q)+packet+pack(f"<{len(masks)}H",*masks))
        invoices.append(pack("<16I",*client.invoice()))
    raw=b"".join(invoices)
    return dict(events=events,families=lengths,actions=commitment.hexdigest(),
                meters=b64encode(zlib.compress(raw,9)).decode(),invoice_hash=sha256(raw).hexdigest())


def measure(repo,out):
    wall,cpu=perf_counter_ns(),process_time_ns()
    pins={k:sha256((HERE/k).read_bytes()).hexdigest() for k in SOURCES}
    inventory,traces=archive(repo)
    table={}
    timings={}
    for intent,orders in sorted(families(inventory).items()):
        for d in ("forward","reverse"):
            key=intent+"/"+d
            a,b=perf_counter_ns(),process_time_ns()
            table[key]=evaluate(orders if d=="forward" else orders[::-1],traces)
            timings[key]=[perf_counter_ns()-a,process_time_ns()-b]
            print(key,table[key]["events"],timings[key],flush=True)
    payload=dict(source=pins,quotas=len(QUOTAS),students=STUDENTS,rules=RULES,
                 meters=["active","reads","bytes","unique","linked","active_queries","extra_serial",
                         "H_keys","pooled_keys","split_keys",*STUDENTS],conditions=table)
    with (out/"actions.json").open("x") as f:
        print(json.dumps(payload,sort_keys=True,separators=(",",":")),file=f)
    timing=dict(cpu_ns=process_time_ns()-cpu,wall_ns=perf_counter_ns()-wall,
                evaluations_wall_cpu_ns=timings,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    with (out/"runtime.json").open("x") as f:
        print(json.dumps(timing,sort_keys=True),file=f)


if __name__=="__main__":
    measure(Path(sys.argv[1]),Path(sys.argv[2]))
