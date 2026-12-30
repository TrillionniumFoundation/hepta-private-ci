"""Check Rust output, language-independent counters and sandbox feedback without external actions."""
from pathlib import Path
from collections import Counter
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from neuron_task import events as E,compile as C
from calendar_form.contract import require,canonical,envelope,digest
from calendar_form.verify import expected

LOCAL=('compile.py','task.rs','events.py','interaction.py','check.py','replay.py','PROTOCOL_ZH.md')
FORM=('__init__.py','contract.py','desktop.py','store.py','verify.py')


def save(name,write,**data):
    raw=canonical(envelope(external_actions=0,**data))+b'\n'
    dst=ROOT/(name+'.json')
    if write and not dst.exists():
        with dst.open('xb') as f:
            f.write(raw)
    require(dst.read_bytes()==raw)
    h=C.digest(raw)
    print(name,len(raw),h,flush=True)
    return h


def lock(write):
    C.prior()
    return save('LOCK',write,parent=C.SOURCE,scope='synthetic-development',
                files={p:C.digest((ROOT/p).read_bytes()) for p in LOCAL},
                form={p:C.digest((ROOT.parent/'calendar_form'/p).read_bytes()) for p in FORM})


def validate(native,ui,write=False):
    parent=C.prior()
    seal=lock(write)
    raw,metadata,answers=E.packets()
    require(native['qvi']==parent['qvi'] and native['source']==C.digest(raw))
    require(native['lanes']==3 and native['frames']==3456)
    require(native['authority']=='DENY_ALL' and native['external_actions']==0)
    runtime=native['runtime']
    require(runtime['weights']==parent['runtime']['weights'] and not runtime['authority_grants'])
    require(runtime['ticks']==runtime['forced_abstention']==runtime['sparse_matches_drive']==96)
    require(runtime['arbitrary_tick_rejected']==runtime['stale_generation_rejected']==96)
    require(runtime['recovered_at']==48)
    classes=native['classes']
    require(E.readback(raw)==[lane[1] for row in classes for lane in row])
    report={}
    for j,name in enumerate(E.METHODS):
        decisions=E.decisions(metadata,classes,j,raw)
        by=Counter()
        for index,(item,row,target,source) in enumerate(zip(decisions,classes,answers,E.SPEC,strict=True)):
            requested=not source[3]
            emitted=item['status']=='draft'
            correct=tuple(p[j] for p in row)==target
            by['reads']+=1
            by['raw_match']+=int(correct)
            by['clear']+=int(requested)
            by['challenges']+=int(not requested)
            by['requested_ok']+=int(requested and emitted and correct)
            by['requested_wrong']+=int(requested and emitted and not correct)
            by['requested_withheld']+=int(requested and not emitted)
            by['challenge_sent']+=int(not requested and emitted)
        report[name]=dict(counts=by,gate=Counter(d['status'] for d in decisions))
    primary=E.decisions(metadata,classes,0,raw)
    require(ui['authority']=='DENY_ALL' and ui['external_actions']==0 and ui['isolated'])
    sessions=ui['sessions']
    require([s['session'] for s in sessions]==[1,2])
    events=Counter()
    for s in sessions:
        require(s['empty'] and s['authority']=='DENY_ALL' and not s['executed'] and s['external_actions']==0)
        stream=[d for d in primary if d['status']=='draft' and d['session']==s['session']]
        require(s['stale_frame_rejected']==len(stream))
        rows=[]
        serial=rev=0
        stack=[]
        for item,rec in zip(stream,s['events'],strict=True):
            req=E.materialize(item,rows)
            if req=='undo':
                require(stack and item['slot']==stack[-1][2])
                rows,serial,_=stack.pop()
                rev+=1
                outcome='undone'
                visible=rows
            else:
                outcome,serial2,after,visible=expected(rows,serial,req)
                if outcome in ('added','removed'):
                    stack.append((rows,serial,item['slot']))
                    rev+=1
                rows,serial=after,serial2
            events[outcome]+=1
            require(rec==dict(index=item['index'],task=item['operation'],slot=item['slot'],
                  outcome=outcome,revision=rev,shown=len(visible),after=digest(rows),request=digest(req)))
        require(s['cleanup']==len(stack))
    require(events==Counter(added=4,listed=6,removed=4,undone=4,conflict=2))
    source=save('NATIVE',write,lock=seal,native=native)
    public=save('GUI',write,native=source,receipt=ui)
    return save('RESULTS',write,lock=seal,native=source,gui=public,methods=report,events=events,
                checks=sum(s['checks'] for s in sessions),stale_rejected=sum(s['stale_frame_rejected'] for s in sessions),
                cleanup=sum(s['cleanup'] for s in sessions))


if __name__=='__main__':
    validate(json.loads((ROOT/'NATIVE.json').read_bytes())['native'],
             json.loads((ROOT/'GUI.json').read_bytes())['receipt'])
