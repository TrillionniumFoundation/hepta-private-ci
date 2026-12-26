"""Full HIA table check plus prefix-only replay against the committed bit policy."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import native as n
from ..student_teacher_bit import train as bit

v,x,m,g,b,i,p,check,np = n.v,n.x,n.m,n.v.g,n.b,n.v.i,n.v.p,n.check,n.np
HERE = n.HERE
LENGTH = m.N-m.B-1
CHUNK = 65536
FILES = ("packed.json","native.py","lookup.hepta.in","stream.hepta.in","measure.py","test_native.py",
         "../student_teacher_sharing/selection.json","../student_teacher_evidence/engine.py",
         "../student_teacher_evidence/steps.hepta.in","../student_teacher_bit/selection.json",
         "../student_teacher_bit/train.py","../student_teacher_exchange/projection.json")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def import_data(model,raw):
    report = json.loads((HERE/"packed.json").read_bytes())
    check(report["files"]==v.identity() and report["checked"]==v.N*m.P)
    summary = report["summary"]
    check(x.digest(model)==summary["packed"] and x.digest(raw)==summary["direct"])
    check(len(model)==summary["both"] and len(raw)==summary["raw"]==report["checked"]*4)
    return np.frombuffer(raw,dtype="<u4").reshape(v.N,m.P)


def invalid(query,step,model,layer):
    good = n.QUERY.pack(0,47)
    body = n.query(model,good)
    bad = [b"",body[:7],b"!"+body[1:],body[:-1],body+b"!",n.query(model,b""),
           n.query(model,good*(CHUNK+1)),n.query(model,good+n.QUERY.pack(v.N,0)),
           n.query(model,good+n.QUERY.pack(0,m.P))]
    for value in bad:
        check(query.direct(value,4*(CHUNK+1))[0]==100)
    check(query.direct(body,3)[0]==100)
    base = n.frame(layer,9,b"\1")
    wrong = [b"",base[:15],b"!"+base[1:],base[:-1],base+b"!",n.frame(layer,0,b""),
             n.frame(layer,0,b"\0"*(LENGTH+1)),n.frame(layer,0,b"\0",used=LENGTH),
             n.frame(layer,1<<20,b"\0"),n.frame(layer,1,b"\0"),n.frame(layer,8,b"\0"),
             n.frame(layer,9,b"\0",score=1),n.frame(layer,0,b"\0",used=1,score=8193),
             n.frame(layer,9,b"\0\4\5"),n.frame(layer,9,b"\1\xff")]
    for value in wrong:
        check(step.direct(value,LENGTH+5)[0]==100)
    check(step.direct(base,4)[0]==100)
    return dict(lookup=len(bad)+1,stream=len(wrong)+1)


def complete(kernel,model,direct):
    start = x.source.timestamp()
    before = kernel.ticks
    flat = direct.ravel()
    seen = 0
    for lo in range(0,len(flat),CHUNK):
        hi = min(lo+CHUNK,len(flat))
        ids = np.arange(lo,hi)
        rows = np.column_stack((ids//m.P,ids%m.P)).astype("<u2").tobytes()
        code,output = kernel.direct(n.query(model,rows),len(rows))
        check(code==0 and output==flat[lo:hi].tobytes())
        seen += hi-lo
    check(seen==v.N*m.P)
    timing = p.interval(start)
    timing.update(ffi=kernel.ticks-before)
    return dict(checked=seen,calls=kernel.calls),timing


def lookup(kernel,model,known):
    # Construct a packet solely from the 48 first segments and their flags.
    h = i.profiles(known)
    hist = np.asarray([int.from_bytes(b.q.c.pack(t),"little") for t in h],dtype=np.int32)
    flags = np.array([t[4]>=6 for t in h],dtype=np.uint8)
    peers = (int(flags.sum())-flags).astype(np.uint8)
    rows = np.column_stack((hist,peers)).astype("<u2").tobytes()
    code,output = kernel.direct(n.query(model,rows),len(rows))
    check(code==0)
    return np.frombuffer(output,dtype="<u4").astype(np.int64),hist,flags,peers


def reference(weights,curves,tickets,events):
    check(events.shape==(m.P,LENGTH) and tickets.shape==(m.P,) and events.max()<5)
    arms = tickets&7
    prices = tickets>>3
    values = weights[arms[:,None],events].cumsum(axis=1,dtype=np.int64)
    above = (arms[:,None]!=0)&(values+curves[arms,LENGTH:0:-1]>=prices[:,None])
    final = values[:,-1]+n.SUB*LENGTH
    return above.astype(np.uint8),final


def replay(kernel,layer,tickets,events,width):
    check(events.shape==(m.P,LENGTH) and tickets.shape==(m.P,) and 0<width<=LENGTH)
    above = bytearray()
    final = []
    first = []
    for ticket,row in zip(tickets.tolist(),events,strict=True):
        total = 0
        before = len(above)
        for used in range(0,LENGTH,width):
            codes = row[used:used+width].tobytes()
            frame = n.frame(layer,ticket,codes,used,total)
            code,output = kernel.direct(frame,len(codes)+4)
            check(code==0)
            above.extend(output[:-4])
            total = int.from_bytes(output[-4:],"little")
        hit = above.find(1,before)
        first.append(hit-before+m.B+1 if hit>=0 else 0)
        final.append(total)
    return bytes(above),np.asarray(final),np.asarray(first)


def condition(draw,law,seed,key,old,former,kernels,models,direct):
    query,step = kernels
    model,(layer,weights,curves) = models
    panels = g.PANEL[key]
    data = np.frombuffer(old,dtype="<u2").reshape(panels,m.P,2)
    bits,counts,codes,tickets_all,flags = [sha256() for _ in range(5)]
    costs,streams = {},0
    start = x.source.timestamp()
    def collect(key,initial,engine=None,before=None):
        timing = p.interval(initial)
        if engine:
            timing.update(ffi=engine.ticks-before)
        costs.setdefault(key,Counter()).update(timing)
    for j in range(panels):
        begin = x.source.timestamp()
        people = g.profiles(seed,key,j)
        actors = g.initial(seed,key,j)
        prefix,current = g.draw(draw,law,seed,key,j,people,actors,g.PREFIX)
        collect("generate_first",begin)
        begin,before = x.source.timestamp(),query.ticks
        tickets,hist,sent,peers = lookup(query,model,prefix)
        collect("lookup",begin,query,before)
        check(np.array_equal(tickets,direct[hist,peers]) and np.array_equal(tickets&7,data[j,:,1]))
        bits.update(sent.tobytes())
        counts.update(peers.tobytes())
        tickets_all.update(tickets.astype("<u4").tobytes())
        begin = x.source.timestamp()
        suffix,_ = g.draw(draw,law,seed,key,j,people,current,g.CONTINUE)
        codes.update(np.hstack((prefix,suffix)).tobytes())
        events = suffix[:,:-1]
        collect("generate_last",begin)
        begin,before = x.source.timestamp(),step.ticks
        actual,total,first = replay(step,layer,tickets,events,LENGTH)
        collect("replay",begin,step,before)
        begin = x.source.timestamp()
        expected,score = reference(weights,curves,tickets,events)
        check(expected.tobytes()==actual and np.array_equal(score,total))
        check(np.array_equal(first,data[j,:,0]))
        flags.update(actual)
        collect("crosscheck",begin)
        if j==0:
            begin,before = x.source.timestamp(),step.ticks
            live,totals,hits = replay(step,layer,tickets,events,1)
            collect("single",begin,step,before)
            check(live==actual and np.array_equal(hits,first) and np.array_equal(totals,total))
            streams += m.P*LENGTH
    check(codes.hexdigest()==former["observations"])
    costs["all"] = p.interval(start)
    result = dict(panels=panels,devices=m.P*panels,steps=m.P*panels*LENGTH,single=streams,
                  events=codes.hexdigest(),all_bits=bits.hexdigest(),peers=counts.hexdigest(),
                  tickets=tickets_all.hexdigest(),decisions=flags.hexdigest(),first=int(np.count_nonzero(data[:,:,0])))
    return result,costs


def run(paths,model,raw,source):
    start = x.source.timestamp()
    files = identity()
    packed = import_data(model,raw)
    _,previous,_,seed = bit.sources()
    selection = json.loads((bit.HERE/"selection.json").read_bytes())
    check(selection["files"]==bit.identity() and selection["seed"]==previous["seed"])
    projection = json.loads((g.HERE/"projection.json").read_bytes())
    check(projection["files"]==g.identity())
    law = g.tables(projection)
    layer = n.layer()
    clocks = dict(read=p.interval(start))
    reports = {}
    whole = sha256()
    noted = x.source.timestamp()
    with n.build(*paths,"lookup",len(model)) as query, n.build(*paths,"stream",len(layer[0])) as step, g.library() as (draw,cc):
        check(cc==projection["compiler"])
        clocks["build"] = p.interval(noted)
        bad = invalid(query,step,model,layer[0])
        exhaustive,clocks["complete"] = complete(query,model,packed)
        for key,count in g.PANEL.items():
            raw = source.read(count*m.P*4)
            ref = selection["conditions"][key]
            check(x.digest(raw)==ref["choices"])
            whole.update(raw)
            result,clocks[key] = condition(draw,law,seed,key,raw,previous["conditions"][key],
                                           (query,step),(model,layer),packed)
            check(result["all_bits"]==ref["all_bits"] and result["peers"]==ref["peers"])
            reports[key] = result
            print(key,count,round(clocks[key]["all"]["wall"]/1e9,3),file=sys.stderr,flush=True)
        check(query.calls==exhaustive["calls"]+sum(g.PANEL.values()))
        check(step.calls==sum(v["devices"]+v["single"] for v in reports.values()))
    check(whole.hexdigest()==selection["choices"] and source.read(1)==b"" and files==identity())
    clocks["all"] = p.interval(start)
    return dict(files=files,lookup=query.info,stream=step.info,invalid=bad,complete=exhaustive,
                layer_bytes=len(layer[0]),layer=x.digest(layer[0]),model_bytes=len(model),
                queries=query.calls,steps=step.calls,classes=reports),clocks


if __name__=="__main__":
    with Path(sys.argv[6]).open("rb") as old:
        report,cost = run(tuple(map(Path,sys.argv[1:4])),Path(sys.argv[4]).read_bytes(),
                          Path(sys.argv[5]).read_bytes(),old)
    with Path(sys.argv[7]).open("x") as clock:
        print(json.dumps(cost,indent=2,sort_keys=True),file=clock)
    print(json.dumps(report,indent=2,sort_keys=True))
