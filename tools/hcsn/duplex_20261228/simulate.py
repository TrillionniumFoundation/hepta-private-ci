"""First-layer revision receipts and mixed-carrier retrieval, all sources and address slots."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import resource
from time import perf_counter_ns
import tempfile

import numpy as np
from carrier import (D,Q24,POINTS,FULL,PLAN,SOURCES,INPUTS,CERT,modules,codec,cases,generator,
                     scripts,basis,require,original,dig,LEX)
from weights import Model,Bank,LIVE,ENC,merge
from tools.hcsn.retain_20261228.protocol import operations,Dictionary


def timing(values):
    return dict(n=len(values),average_us=sum(values)/len(values)/1000,
                p95_us=float(np.quantile(values,.95,method='higher'))/1000)


def rejects(fn):
    try:
        fn()
    except ValueError as error:
        return str(error)
    raise AssertionError('invalid request passed')


def negative(bank,coder,x,q):
    start=bank.bind()
    bad=[(3,0,'put',1,0),(0,80,'put',1,0),(0,0,'put',16,0),(0,0,'delete',3,0),
         (0,0,'delete',None,0),(0,0,'undo',None,0),(0,0,'put',1,2)]
    errors=[rejects(lambda:bank.write(*a)) for a in bad]
    packet=coder.synthesize(*generator(x,q,1))
    tests=[]
    for idx,jump in [(0,9*Q24),(700,1),(512,Q24)]:
        broken=packet.copy()
        broken[0,idx]+=jump
        tests.append(rejects(lambda:coder.unpack_packet(broken)))
    require(bank.bind()==start,'invalid update changed state')
    return dict(writes=errors,carriers=tests)


def checkpoint(bank,coder,x,q,truth,alternate=False):
    count=len(x) if bank.version in FULL else 733
    components=generator(x,q,count,alternate)
    frame=sha256()
    responses=sha256()
    old_margin=margin=1.
    invalid=wrong=other=0
    needed=np.asarray(truth.full()).reshape(3,80).T
    all_slots=bank.read(np.arange(80))[0]
    require(np.array_equal(needed,all_slots),'complete memory')
    expected=np.stack([ENC[a].T@bank.keys40 for a in needed.T])
    require(np.array_equal(expected,bank.state),'integer reconstruction')
    statuses=Counter()
    for k,slot in enumerate(all_slots):
        actual=merge(slot)
        require(actual==truth.lookup(k),'conflict policy')
        statuses[actual[0]]+=1
    old,_=bank.physical(original.normalize(coder.source.memory.astype('<f4')),True)
    require(dig(old)==LEX,'lexicon')
    for lo in range(0,count,192):
        before=[a[lo:lo+192] for a in components]
        packet=coder.synthesize(*before)
        frame.update(packet.tobytes())
        after,raw=coder.unpack_packet(packet)
        require(all(np.array_equal(a,b) for a,b in zip(before,after)),'carrier content')
        lex,key=after[3:5]
        scores,room=bank.read(key)
        terms,gap=bank.physical(original.normalize(coder.source.memory[lex].astype('<f4')),True)
        require(np.array_equal(scores,needed[key]) and np.array_equal(terms,old[lex]),'query')
        responses.update(scores.tobytes())
        responses.update(terms.tobytes())
        old_margin=min(gap,old_margin)
        margin=min(room,margin)
        if bank.version==240:
            uncontrolled,_=bank.physical(raw)
            naive,_=bank.physical(raw,True)
            invalid+=int(np.count_nonzero(uncontrolled==-1))
            wrong+=int(np.count_nonzero(uncontrolled!=needed[key]))
            other+=int(np.count_nonzero((naive!=old[lex]).any(axis=1)))
    require(len(np.unique(components[4]))==80 and len(np.unique(components[3]))==733,'coverage')
    rec=dict(packets=count,carrier=frame.hexdigest(),responses=responses.hexdigest(),
             slots=dig(all_slots),statuses=dict(statuses),lexicon=dig(old),margin=margin,
             lexical_margin=old_margin,control=dig(components[-1]))
    if bank.version==240:
        rec['undivided']=dict(invalid_sources=invalid,all_source_errors=wrong,
                              lexical_errors=other,total_source_queries=3*count)
    return rec


def run(args):
    start=perf_counter_ns()
    j,ctrl=modules(args)
    q,legal=ctrl.events()
    x=cases(args.data)
    c=basis(D)
    coder=codec(j,c)
    args.work.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=args.work) as tmp:
        core=j.WideOuter(tmp)
    truth=Dictionary()
    transitions=sha256()
    times={k:[] for k in ['write','read','table_write','table_read']}
    logs=[]
    with Model(args) as m:
        parent=m.full_hash()
        bank=Bank(m,c,core)
        bad=negative(bank,coder,x,q)
        def check():
            when=perf_counter_ns()
            item=bank.save(args.work)
            item.update(model=m.full_hash(),physical=bank.statistics(),
                        observation=checkpoint(bank,coder,x,q,truth))
            if bank.version==240:
                item['alternate']=checkpoint(bank,coder,x,q,truth,True)
                require(item['alternate']['carrier']!=item['observation']['carrier'],'changed context')
            item['elapsed_ns']=perf_counter_ns()-when
            logs.append(item)
        check()
        for rev,(_,source,key,action,value) in enumerate(operations(),1):
            t=perf_counter_ns()
            report=bank.write(source,key,action,value,rev-1)
            times['write'].append(perf_counter_ns()-t)
            t=perf_counter_ns()
            expected=truth.put(source,key,action,value)
            times['table_write'].append(perf_counter_ns()-t)
            require(report==expected,'transition')
            t=perf_counter_ns()
            values=bank.read([key])[0][0]
            estimate=merge(values)
            times['read'].append(perf_counter_ns()-t)
            t=perf_counter_ns()
            target=truth.lookup(key)
            times['table_read'].append(perf_counter_ns()-t)
            require(estimate==target and values[source]==expected[3],'operation result')
            transitions.update(np.asarray([rev,source,key,*report,*values],dtype='<i8').tobytes())
            if rev in POINTS:
                check()
        require(core.calls==968 and tuple(r['revision'] for r in logs)==POINTS,'operations')
        by_rev={r['revision']:r for r in logs}
        for a,b in [(0,720),(240,960),(960,964),(964,966)]:
            require(all(by_rev[a][k]==by_rev[b][k] for k in
                        ('weight','integers','rows','sha256','model')),'restore')
        dummy=Bank.__new__(Bank)
        damaged=args.work/'damaged.bin'
        value=bytearray((args.work/'240.bin').read_bytes())
        value[1234]^=1
        damaged.write_bytes(value)
        bad['snapshot']=rejects(lambda:dummy.restore_readonly(damaged,by_rev[240]))
        damaged.unlink()
    return dict(inputs=INPUTS,protocol=PLAN,program=scripts('carrier','weights','simulate'),
            joint=SOURCES,base=parent,checks=logs,transitions=transitions.hexdigest(),
            hia=core.meta,calls=core.calls,source_versions=bank.counter,
            maximum_q24_residual=coder.max_error,residual_limit=coder.error_bound,
            measured_packet_error=coder.peak,bound=CERT,negative=bad,
            timing={k:timing(v) for k,v in times.items()},
            max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            elapsed_ns=perf_counter_ns()-start)


def parser():
    p=argparse.ArgumentParser()
    for k in ('report','joint','interior','models','installed','patch','data','work'):
        p.add_argument(k,type=Path)
    return p


if __name__=='__main__':
    print(json.dumps(run(parser().parse_args()),indent=2,allow_nan=False,sort_keys=True))
