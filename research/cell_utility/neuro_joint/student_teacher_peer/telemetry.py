"""Instrument a second, byte-identical protocol run. Fixed shared memory is for measurements only."""
from collections import Counter,defaultdict
from contextlib import contextmanager
import json
import mmap
from pathlib import Path
import resource
import struct
import sys
from time import perf_counter_ns,process_time_ns

from . import measure as m

p,check = m.p,m.check
# At most 32 full installs, one fault, one retry, and 15 shrinking groups per worker.
LIMIT = 49
# Binary tree root receives at most four subtotals and four corresponding flags.
INBOUND = 8
SLOT = struct.Struct("<"+"Q"*(5+2*INBOUND))
FOOT = struct.Struct("<QQ")
STRIDE = SLOT.size*LIMIT+FOOT.size
WINDOW = 1_000_000


def peak():
    # Linux ru_maxrss is in KiB. Includes shared pages in each local process.
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024


def arrivals(events,window=WINDOW):
    events = sorted(events)
    left = total = top = batch = 0
    for right,(end,size) in enumerate(events):
        total += size
        while events[left][0]<=end-window:
            total -= events[left][1]
            left += 1
        top = max(top,total)
        batch = max(batch,right-left+1)
    return dict(max_frame=max((v for t,v in events),default=0),peak_window_bytes=top,peak_window_frames=batch)


class Link:
    def __init__(self,connection,received):
        self.sock,self.events = connection,received

    def recv_bytes(self,*args):
        value = self.sock.recv_bytes(*args)
        self.events.append((perf_counter_ns(),4+len(value)))
        return value

    def __getattr__(self,key):
        return getattr(self.sock,key)


class Meter:
    def __init__(self):
        self.region = mmap.mmap(-1,STRIDE*len(m.ALL))
        self.records = defaultdict(list)
        self.counter = 0
        self.host = Counter()

    @contextmanager
    def patch(self):
        original = p.worker,p.reduce,m.Trial.ask
        def worker(me,*args):
            start = process_time_ns()
            original[0](me,*args)
            FOOT.pack_into(self.region,STRIDE*me+LIMIT*SLOT.size,process_time_ns()-start,peak())

        def reduce(me,links,*args):
            events = []
            proxies = {i:Link(conn,events) for i,conn in links.items()}
            start = process_time_ns()
            receipt,model = original[1](me,proxies,*args)
            duration = process_time_ns()-start
            check(len(events)<=INBOUND and self.counter<LIMIT)
            loc = STRIDE*me+self.counter*SLOT.size
            self.counter += 1
            data,payload,_,flags,*_ = p.RECEIPT.unpack(receipt)
            numbers = [v for event in events for v in event]
            SLOT.pack_into(self.region,loc,duration,peak(),data+flags,payload+4*data+5*flags,len(events),
                           *numbers,*([0]*(2*INBOUND-len(numbers))))
            return receipt,model

        def ask(trial,name,action,commands):
            if action=="gossip":
                for me in commands:
                    self.records[me].append(name)
            start = process_time_ns()
            result = original[2](trial,name,action,commands)
            self.host[name] += process_time_ns()-start
            return result

        p.worker,p.reduce,m.Trial.ask = worker,reduce,ask
        try:
            yield
        finally:
            p.worker,p.reduce,m.Trial.ask = original

    def read(self,report):
        totals = Counter()
        strata = defaultdict(Counter)
        deliveries = defaultdict(list)
        check(set(self.records)==set(m.ALL))
        for me,panels in self.records.items():
            cpu,rss = FOOT.unpack_from(self.region,STRIDE*me+LIMIT*SLOT.size)
            check(cpu>0 and rss>0)
            totals["cpu"] += cpu
            totals["largest_rss"] = max(rss,totals["largest_rss"])
            for j,stage in enumerate(panels):
                cpu,rss,outbound,wire,count,*raw = SLOT.unpack_from(self.region,STRIDE*me+j*SLOT.size)
                packets = list(zip(raw[:2*count:2],raw[1:2*count:2],strict=True))
                check(cpu>0 and rss>0 and all(t>0 and size>=4 for t,size in packets))
                received = sum(v for t,v in packets)
                stats = strata[stage]
                stats.update(cpu=cpu,tx=wire,rx=received,tx_batches=outbound,rx_batches=count,owners=1)
                for tag,value in dict(max_owner_cpu=cpu,max_rss=rss,max_owner_tx=wire,
                                      max_owner_rx=received,max_owner_batches=count).items():
                    stats[tag] = max(stats[tag],value)
                deliveries[stage].extend(packets)
        check(set(strata)==set(report["direct"]))
        for stage,rows in strata.items():
            saved = report["direct"][stage]
            check(rows["rx"]==rows["tx"]==saved["peer_bytes"])
            check(rows["rx_batches"]==rows["tx_batches"]==saved["data"]+saved["flags"])
            rows.update(arrivals(deliveries[stage]))
        return dict(device=totals,host_control=self.host,batches=strata,
                    shared_measurement_bytes=len(self.region),window_ns=WINDOW)


def measure(*paths):
    reference = json.loads((m.HERE/"results.json").read_bytes())
    meter = Meter()
    before = process_time_ns()
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        with meter.patch():
            report,timings = m.run(*paths)
        elapsed = process_time_ns()-before
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        check(json.loads(json.dumps(report))==reference)
        data = meter.read(report)
    finally:
        meter.region.close()
    return dict(data,host_total=elapsed,host_rss=peak(),reproduced=True,wall=timings,
                children_total=round((after.ru_utime+after.ru_stime-child.ru_utime-child.ru_stime)*1e9))


if __name__=="__main__":
    check(sys.platform=="linux")
    print(json.dumps(measure(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
