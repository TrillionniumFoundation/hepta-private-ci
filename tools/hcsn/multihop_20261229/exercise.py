"""CPU experiment for full-graph propagation and selective reversal."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
from time import perf_counter
import numpy as np
from .facts import check,records,number,PINS,questions,tables,direct,L,PAGES
from .physical import Resident,block,CLOCK


def score(paths,expected):
    check(len(paths)==len(expected),'size')
    result=Counter()
    for obs,target in zip(paths,expected):
        result['cases']+=1
        result['full_path']+=int(obs==target)
        result['end']+=int(len(obs)==len(target) and obs[-1]==target[-1])
        result['abstain']+=int(len(obs)<len(target))
        result['wrong_end']+=int(len(obs)==len(target) and obs[-1]!=target[-1])
    return dict(result)


def trial(kit,source,key):
    rows=records(source,key)
    keys,base,changes=tables(rows)
    q=questions(rows)
    compiler=dict(keys=len(keys),base=len(base),edits=len(changes),
                  inserted=len(changes.keys()-base.keys()),replaced=len(changes.keys()&base.keys()),
                  changed_nonempty=sum(k in base and base[k]!=v for k,v in changes.items()),
                  empty_base=sum(v==0 for v in base.values()),empty_edit=sum(v==0 for v in changes.values()))
    parent=base.copy()
    successor={**base,**changes}
    start=perf_counter()
    m=Resident(kit)
    layout=m.configure(keys)
    _,setup=m.overwrite(range(len(keys)),[base.get(k,0) for k in keys])
    base_sha=m.digest()
    ts=perf_counter()
    trace=[]
    def physical(label,queries,db=None):
        t=perf_counter()
        values,hashes=m.evaluate(queries)
        elapsed=perf_counter()-t
        row=dict(label=label,count=len(queries),seconds=elapsed,bytes_sha256=hashes,
                 output_sha256=sha256(json.dumps(values,separators=(',',':')).encode()).hexdigest())
        if db is not None:
            t=perf_counter()
            expected=direct(db,queries)
            row['table_seconds']=perf_counter()-t
            row['table_disagrees']=sum(a!=b for a,b in zip(values,expected))
        trace.append(row)
        return values

    old=physical('before',q,parent)
    locations=[i for i,k in enumerate(keys) if k in changes]
    objects=[changes[keys[i]] for i in locations]
    t=perf_counter()
    log,update=m.overwrite(locations,objects)
    update['seconds']=perf_counter()-t
    new_sha=m.digest()
    new=physical('after',q,successor)
    # Complete key space, plus the first 512 subjects paired with a relation outside both worlds.
    probes=[(s,(p,)) for s,p in keys]+[(s,(65535,)) for s,_ in keys[:512]]
    verify=physical('keys',probes,successor)
    check(all(p<65535 for _,p in keys),'invalid probe relation')
    probe_counts=Counter()
    for k,answer in zip(keys,verify):
        name='edited' if k in changes else 'preserved'
        probe_counts[name]+=1
        probe_counts[name+'_correct']+=int(answer==(successor[k],))
    probe_counts['missing_rejected']=sum(not a for a in verify[len(keys):])
    # All paths need a second hop. Intervene on the second group with no output.
    for stage in range(PAGES,2*PAGES):
        m.tensors[block(stage,'gate.bias')].fill(-60)
    closed=physical('gate_closed_at_two',q)
    for stage in range(PAGES,2*PAGES):
        m.tensors[block(stage,'gate.bias')].fill(0)
        m.tensors[block(stage,'time.bias')].fill(0)
    clock=physical('clock_zero_at_two',q)
    for stage in range(PAGES,2*PAGES):
        m.tensors[block(stage,'time.bias')].fill(CLOCK)
    # Remove all writes leading to the second query, preserving the other groups.
    saved=[]
    for stage in range(PAGES):
        w=m.tensors[block(stage,'out.weight')]
        saved.append(w.copy())
        w.fill(0)
    cut=physical('remove_first_output',q)
    for stage,w in enumerate(saved):
        m.tensors[block(stage,'out.weight')][...]=w
    check(m.digest()==new_sha,'intervention leak')
    m.undo(log)
    check(m.digest()==base_sha,'restore')
    replay=physical('restored',q,parent)
    check(replay==old and trace[-1]['bytes_sha256']==trace[0]['bytes_sha256'],'restored path')
    _,again=m.overwrite(locations,objects)
    check(m.digest()==new_sha and again['changed']==update['changed'],'reapply')
    # The following fields are never used to construct or evaluate either model.
    before=[tuple(number(t[2],'Q') for t in r['orig']['triples']) for r in rows]
    after=[tuple(number(t[2],'Q') for t in r['orig']['new_triples']) for r in rows]
    check(all(len(a)==len(b) for a,b in zip(before,after)),'target shape')
    detail={}
    for n in sorted(set(map(len,before))):
        ids=[i for i,u in enumerate(before) if len(u)==n]
        detail[str(n)]=score([new[i] for i in ids],[after[i] for i in ids])
    return dict(source=key,pins=PINS[key],compiler=compiler,layout=layout,setup=setup,
                setup_seconds=ts-start,update=update,base_sha256=base_sha,edited_sha256=new_sha,
                probes=dict(probe_counts),old=score(old,before),frozen=score(old,after),
                edited=score(new,after),by_length=detail,table=score(direct(successor,q),after),
                gate=score(closed,after),wrong_clock=score(clock,after),cut=score(cut,after),
                rollback_exact=True,reapply_exact=True,trace=trace,
                elapsed=perf_counter()-start,peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                numpy=np.__version__,threads=os.environ.get('OPENBLAS_NUM_THREADS'))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('kit',type=Path)
    p.add_argument('source',type=Path)
    p.add_argument('case',choices=PINS)
    a=p.parse_args()
    print(json.dumps(trial(a.kit,a.source,a.case),indent=2))
