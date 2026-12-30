"""Causal fast readout on native Cell snapshots. Only adjacent public Q24 values enter the head."""
from collections import Counter
from pathlib import Path
from hashlib import sha256
import json,os,sys,tempfile
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_cells as c
import temporal_decode as td
import hia_q38 as h
check=c.check

def recover_groups(kit,projector):
    groups={}
    def collect(binary,where,k,a,b,counts,trace):
        groups[k]=(a,b)
        counts['decisions']+=len(b)
    old=c.replay
    try:
        c.replay=collect
        c.run(kit,projector,None)
    finally:
        c.replay=old
    check(len(groups)==18,'groups')
    return groups

def test(groups,binary,dt,head):
    counts=Counter()
    digest=sha256()
    for k,(perm,sequence) in sorted(groups.items()):
        series=[dict(id=i+1,pitch=p,at_micros=4000000+i*dt) for i,p in enumerate(sequence)]
        cut=len(series)//2
        with tempfile.TemporaryDirectory(dir='/dev/shm') as folder:
            a,b=[c.process(binary,folder,k,perm,section) for section in (series[:cut],series[cut-1:])]
        check(a['final']==b['initial']==b['rows'][0]['snapshot'] and b['rows'][0]['replayed'],'restart')
        check(a['calls']+b['calls']==len(series) and a['definition_digest']==b['definition_digest'],'calls')
        check(b['rows'][0]['model_output_digest']==a['rows'][-1]['model_output_digest'],'duplicate')
        counts['restarts']+=1
        last=None
        for event,row in zip(series,a['rows']+b['rows'][1:],strict=True):
            now=row['snapshot']
            check(not row['replayed'] and row['authority']=='DENY_ALL' and not row['deadline_exceeded'],'authority')
            check(now['checkpoint']==row['after'] and now['revision']==now['sequence']==event['id'] and
                  now['at_micros']==event['at_micros'],'snapshot')
            y=now['trace_q24']
            if last is None:
                choice=td.unique(y)
                counts['initial']+=1
            else:
                elapsed=now['at_micros']-last['at_micros']
                x=last['trace_q24']
                check(last['sequence']+1==now['sequence'] and row['before']==last['checkpoint'] and
                      row['prediction_q24']==x and elapsed==dt,'adjacency')
                # First choose with no current pitch, drive, permutation, selected icon, or Q61.
                choice=head.decide(x,y,elapsed,complete=True)['decision']
                counts['fast_updates']+=1
                conservative=head.decide(x,y,elapsed)
                check(conservative['decision'] in (None,choice),'interval guard')
                counts['guard_only_confirmed']+=conservative['decision'] is not None
                for eps in (1,2):
                    # Extreme independent signs that work against the decision.
                    z=[min(h.Q,max(0,v+(eps if i==choice else -eps))) for i,v in enumerate(x)]
                    w=[min(h.Q,max(0,v+(-eps if i==choice else eps))) for i,v in enumerate(y)]
                    check(head.decide(z,w,elapsed,eps=eps,complete=True)['decision']==choice,'read noise')
                    counts['noise_checks']+=1
            truth=perm[event['pitch']]-1
            check(choice==truth,'fast decision')
            check(row['direct_icon']==truth+1,'reference')
            counts['total']+=1
            counts['native_right']+=row['icon']==truth+1
            counts['raw_unique_right']+=td.unique(y)==truth
            counts['fast_right']+=choice==truth
            counts['direct_right']+=row['direct_icon']==truth+1
            digest.update(bytes([k,event['id'],choice])+b''.join(u.to_bytes(4,'big') for u in y))
            last=now
        check(last==b['final'],'end')
    return dict(counts=counts,decision_sha256=digest.hexdigest(),interval_us=dt)

def run(kit,projector,binary):
    head=td.Head()
    head.engine=h.CarryNative()
    groups=recover_groups(kit,projector)
    rows=[test(groups,binary,dt,head) for dt in (1,564,1571,1572,1500000,1500001,4000000)]
    return dict(trials=rows,h_calls=head.engine.calls,elf=h.ELF,authority='DENY_ALL',
                source=sha256((ROOT/'av_trace.rs').read_bytes()).hexdigest(),service_actions=0)

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        os.environ['XDG_RUNTIME_DIR']=tmp
        print(json.dumps(run(*(Path(p).resolve() for p in sys.argv[1:])),indent=2,sort_keys=True))
