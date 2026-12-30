"""Select frozen panels in memory. History contains natural speech only."""
from collections import defaultdict
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from context_transfer import later as L
from context_transfer import model as M
from context_transfer.model import need
from context_veto import dev
from context_veto.run import SECOND

OLD='3c215b13d9f8963cf4fbc153ebac34f4dc80921b46807ab1d6774f5faf29c433'
PIN='6d02257d67be956d7d7366bb3dd1faf20eafe4e2cccfd5980655f766091e41fc'


def supplement(dialogues):
    """One additional explicit reply, not the first reply already selected."""
    follow=[]
    for i,d in enumerate(dialogues):
        seen=set()
        first=set()
        second=set()
        for j,t in enumerate(d['turns']):
            if t['speaker']!='USER':
                continue
            names=[(f['service']+'.'+f['state']['active_intent'],f) for f in t['frames']
                   if f['state']['active_intent']!='NONE']
            if len(names)==len(t['frames'])==1:
                n,f=names[0]
                if n in seen and f.get('slots'):
                    if n in ('Calendar_1.AddEvent','Alarm_1.AddAlarm') and n in first and n not in second:
                        follow.append((i,j,t['utterance'],f))
                        second.add(n)
                    first.add(n)
            seen.update(n for n,_ in names)
    return follow


def fetch(folder):
    L.check(SECOND)
    histories={}
    old_collect=L.collect
    old_read=dev.read
    more={}
    def capture(rows):
        batches=old_collect(rows)
        batches['later']=supplement(rows)
        for i,d in enumerate(rows):
            t=next((v for v in d['turns'] if v['speaker']=='USER'),None)
            if t and len(t['frames'])==1:
                histories[id(t['frames'][0])]=()
        for group in ('switch','response','later'):
            for i,j,text,f in batches.get(group,()):
                histories[id(f)]=tuple((v['speaker'],v['utterance']) for v in rows[i]['turns'][:j])
        return batches
    def read(item):
        path,digest,rows=old_read(item)
        if '/dialogues_' in path:
            more[path]=capture(rows)
        return path,digest,rows
    L.collect=capture
    try:
        primary,source,exclude,parents=L.source_rows(folder)
    finally:
        L.collect=old_collect
    d,panels=L.propose(source,exclude,parents)
    got=L.R.record('SECOND_DECISIONS',dict(lock=SECOND,arms=M.NAMES,panels=d,
                   authority='DENY_ALL',executed=False),'verify')
    need(got==OLD and len(panels['response_train'])==451)
    dev.read=read
    try:
        first,meta=dev.panel(exclude,parents)
    finally:
        dev.read=old_read
    old=json.loads((ROOT.parent/'context_veto/DEV_DECISIONS.json').read_bytes())
    need(old['source']==meta and old['lock']==PIN)
    exclude.update(M.key(s) for s,f,_,_ in first)
    primary['dev']=first
    print('historical decisions matched',flush=True)
    # The previous dev panel scored the first user turn only. Its follow-ups
    # are selected here, in the same file and dialogue order as the old panels.
    for group,part in [('switch','dev'),('response','dev'),('later','test'),
                       ('later','train'),('later','dev')]:
        raw=[]
        for path,batch in sorted((more if part=='dev' else source).items()):
            if not path.startswith(part+'/'):
                continue
            for i,j,s,f in batch.get(group,()):
                k=M.key(s)
                if not k or k in exclude:
                    continue
                exclude.add(k)
                p=M.predict(s,parents)
                raw.append((s,f,p,{j:M.params(j,s) for j in sorted(set(p)) if j>=0}))
        panels[group+'_'+part]=raw
    # Frames stay on the scorer side of this split. No learner or state
    # transition receives an index, service name, slot value or prior intent.
    for name,raw in {**primary,**panels}.items():
        for s,f,p,outputs in raw:
            facts=histories[id(f)]
            need((name in primary)==(not facts))
            need(all(z[0] in ('USER','SYSTEM') and type(z[1]) is str for z in facts))
        yield name,[(histories[id(f)],s) for s,f,_,_ in raw],raw
