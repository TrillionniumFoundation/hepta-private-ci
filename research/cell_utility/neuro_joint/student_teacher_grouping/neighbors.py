"""Anonymous adjacent compare-and-swap. Synthetic device assignments stay outside the sorter."""
from collections import Counter,defaultdict
from itertools import product
import multiprocessing
from random import Random
import struct

from ..student_teacher_sharing import train as base

d,n,check = base.d,base.n,base.check
COUNT = d.COUNT
STAGES = (0,4,12,24,48)
VIEWS = ("all","first","last")
SIGNALS = ("request","both")
SETS = tuple(product(VIEWS,SIGNALS,range(16)))
ITEM = struct.Struct("<hB")
SWAPS = struct.Struct(f"<{len(SETS)}I")


def order_map():
    ids = list(range(COUNT))
    Random("feedback-blind-handles-v1").shuffle(ids)
    return tuple(ids)


def orders():
    translation = order_map()
    return tuple(tuple(translation.index(x) for x in record)
                 for key,record in base.permutations().items() if key.startswith("random_"))


def columns():
    family = d.i.c.FAMILY
    buy = family.index(("ask","ask","check","check",True))
    item = family.index(("go","go","check","check",True))
    nothing = family.index(("go","go","stop","stop",True))
    return dict(request=(buy,item),both=(buy,nothing))


def pack(block):
    return b"".join(ITEM.pack(x,t) for x,t in block)


def decode(block):
    check(len(block)==len(SETS)*ITEM.size)
    return list(ITEM.iter_unpack(block))


def compare(position,left,right,ctl,block):
    values = decode(block)
    changed = [0]*len(values)
    ctl.send_bytes(bytes(tag for score,tag in values))
    for phase in range(COUNT):
        lower = position%2==phase%2
        peer = right if lower else left
        if peer is not None:
            peer.send_bytes(pack(values))
            received = decode(peer.recv_bytes(len(block)))
            for j,(own,other) in enumerate(zip(values,received,strict=True)):
                # Keep position on equality, even if the opaque handles differ.
                if (lower and own[0]>other[0]) or (not lower and own[0]<other[0]):
                    values[j] = other
                    changed[j] += int(lower)
        if phase+1 in STAGES:
            ctl.send_bytes(bytes(tag for score,tag in values))
    ctl.send_bytes(SWAPS.pack(*changed))


def worker(position,local_slot,ctl,left,right,seed,model):
    main = half = None
    try:
        while True:
            message = ctl.recv_bytes(4096)
            if message==b"permit-128" and main is None:
                kind,index = d.source(local_slot)
                worlds = d.t.s.stream(seed,kind,index,128)
                framed = d.snapshot(worlds,(64,128),model)
                size = n.ROW.size+d.BILL.size
                half = d.Block.unpack(framed[:size],64).scores
                main = d.Block.unpack(framed[size:],128).scores
                del framed,worlds
                ctl.send_bytes(n.ROW.pack(*main))
            elif message==b"permit-64" and half is not None:
                ctl.send_bytes(n.ROW.pack(*half))
            elif message==b"retire":
                main = half = None
                ctl.send_bytes(b"ok")
                return
            elif message[:1]==b"S" and main is not None:
                compare(position,left,right,ctl,message[1:])
            else:
                ctl.send_bytes(b"no")
    finally:
        for conn in (ctl,left,right):
            if conn is not None:
                conn.close()


def batches(data,permutations):
    sources = columns()
    bundles = []
    for pos in range(COUNT):
        values = []
        for view,signal,r in SETS:
            x,y = sources[signal]
            tag = permutations[r][pos]
            row = data[view][tag]
            values.append((row[x]-row[y],tag))
        bundles.append(values)
    return bundles


def replay(bundles,traces,swaps):
    # Independent serial checker. Test all recorded passes and the terminal stable order.
    result = {}
    for j,(view,signal,r) in enumerate(SETS):
        lane = [row[j] for row in bundles]
        final = sorted(lane,key=lambda k:k[0])
        events = 0
        for count in range(COUNT+1):
            if count in STAGES:
                want = tuple(tag for _,tag in lane)
                check(want==tuple(row[j] for row in traces[count]) and sorted(want)==list(range(COUNT)))
                result[view,signal,r,count] = want
            if count==COUNT:
                break
            for left in range(count%2,COUNT-1,2):
                if lane[left][0]>lane[left+1][0]:
                    lane[left],lane[left+1] = lane[left+1],lane[left]
                    events += 1
        check(lane==final and events==swaps[j])
    return result


def run(seed,model):
    handles = order_map()
    ctx = multiprocessing.get_context("fork")
    links = [ctx.Pipe() for _ in range(COUNT-1)]
    processes,controls = [],[]
    traffic = defaultdict(Counter)
    def send(tag,sequence):
        for ctl,message in zip(controls,sequence,strict=True):
            ctl.send_bytes(message)
            traffic[tag].update(sent=4+len(message))
    def read(tag,size):
        answers = [ctl.recv_bytes(size) for ctl in controls]
        check(all(len(buf)==size for buf in answers))
        traffic[tag].update(received=COUNT*(size+4))
        return answers
    def request(tag,word,size):
        send(tag,[word]*COUNT)
        return read(tag,size)
    try:
        for rid,slot in enumerate(handles):
            parent,child = ctx.Pipe()
            left = links[rid-1][1] if rid else None
            right = links[rid][0] if rid+1<COUNT else None
            process = ctx.Process(target=worker,args=(rid,slot,child,left,right,seed,model))
            process.start()
            child.close()
            processes.append(process)
            controls.append(parent)
        check(set(request("denial",b"permit-64",2))=={b"no"})
        all_rows = tuple(map(n.ROW.unpack,request("main",b"permit-128",n.ROW.size)))
        first = tuple(map(n.ROW.unpack,request("split",b"permit-64",n.ROW.size)))
        last = tuple(tuple(x-y for x,y in zip(a,b,strict=True)) for a,b in zip(all_rows,first,strict=True))
        check(all(0<=v<=64*110 for rows in (first,last) for row in rows for v in row))
        evidence = dict(all=all_rows,first=first,last=last)
        initial = orders()
        data = batches(evidence,initial)
        send("route",[b"S"+pack(row) for row in data])
        paths = {key:read("route",len(SETS)) for key in STAGES}
        swaps = tuple(map(sum,zip(*(SWAPS.unpack(raw) for raw in read("audit",SWAPS.size)),strict=True)))
        check(set(request("retire",b"retire",2))=={b"ok"})
        for process in processes:
            process.join(10)
            check(process.exitcode==0)
        permutations = replay(data,paths,swaps)
    finally:
        for a,b in links:
            a.close()
            b.close()
        for conn in controls:
            conn.close()
        for proc in processes:
            if proc.is_alive():
                proc.terminate()
            proc.join(10)
    pairs = sum(len(range(count%2,COUNT-1,2)) for count in range(COUNT))
    steps = {key:[swaps[k] for k,v in enumerate(SETS) if key=="_".join(v[:2])]
             for key in ("_".join(v) for v in product(VIEWS,SIGNALS))}
    report = dict(traffic=traffic,physical_pairs=pairs,rounds=COUNT,replicas=len(SETS),
                  pair_bytes=2*pairs*(4+ITEM.size*len(SETS)),single_lane_bytes=2*pairs*(4+ITEM.size),
                  comparisons=len(SETS)*pairs,swaps=steps,workers=len(processes))
    return evidence,permutations,report
