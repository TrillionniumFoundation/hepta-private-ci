"""Measure draft coverage and exact time/date spans, not application completion."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import gzip,json,re,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from bilingual.cell import draft
from bilingual_slots import consume,parse,TASKS
from bilingual_slots.strict import narrow

MARK=re.compile(r'\[([a-zA-Z_0-9]+)\s*:\s*([^\[\]]*?)\s*\]')
ARMS=('named','routed','strict','no_context')

def require(ok):
    if not ok:
        raise ValueError('invalid input')

def pack(s):
    return ''.join(s.split())

def gold(text,annot):
    content=''
    spans=[]
    pos=0
    for m in MARK.finditer(annot):
        content+=pack(annot[pos:m.start()])
        left=len(content)
        content+=pack(m[2])
        right=len(content)
        if m[1] in ('date','time'):
            spans.append((m[1],left,right))
        pos=m.end()
    content+=pack(annot[pos:])
    return content==pack(text),Counter(spans)

def measure(text,target,ann,reply):
    require(reply['authority']=='DENY_ALL' and not reply['executed'])
    aligned,truth=gold(text,ann)
    predicted=Counter()
    for r in reply['spans']:
        a,b=r['start'],r['end']
        require(text[a:b]==r['value'])
        if r['slot'] in ('date','time'):
            predicted[(r['slot'],len(pack(text[:a])),len(pack(text[:b])))]+=1
    is_draft=reply['status']=='draft'
    correct=reply['task']==target
    hits=(truth&predicted).total() if aligned and correct else 0
    exact=aligned and correct and truth==predicted
    return Counter(n=1,unaligned=int(not aligned),tagged=int(bool(truth)),labels=truth.total(),
      extracted=predicted.total(),matched=hits,complete=int(exact),complete_nonempty=int(exact and truth.total()>0),
      drafts=int(is_draft),drafts_wrong_intent=int(is_draft and not correct),
      drafts_bad_or_unaligned=int(is_draft and not exact),drafts_exact=int(is_draft and exact),
      drafts_nonempty_exact=int(is_draft and exact and truth.total()>0),
      review=int(reply['status']=='review'),veto=int(reply['status']=='veto'))

def report(c):
    total=c['extracted']+c['labels']
    return dict(**c,f1=2*c['matched']/total if total else None)

def unpack(path,receipt,tag):
    z=gzip.decompress(Path(path).read_bytes())
    require(sha256(z).hexdigest()==json.loads(receipt.read_bytes())[tag])
    return json.loads(z)

def run(view,labels):
    data=unpack(view,HERE.parent/'bilingual/SOURCE.json','view')
    ann=unpack(labels,HERE/'SOURCE.json','annotations')
    rows={}
    for loc,context in [('en-US',dict(now='2027-01-04T10:00:00-05:00',timezone='America/New_York')),
                        ('zh-CN',dict(now='2027-01-04T10:00:00+08:00',timezone='Asia/Shanghai'))]:
        annotations=dict(ann[loc])
        require(len(annotations)==len(ann[loc])==498)
        counts={k:{name:Counter() for name in (*TASKS,'total')} for k in ARMS}
        controls=Counter()
        outcomes=Counter()
        for key,s,t in data[loc]:
            result=draft(s)
            routed=consume(result,s,**context)
            strict=narrow(routed)
            require(not strict['draft'] or strict==routed)
            if t not in TASKS:
                controls.update(n=1,proposed=int(result['task'] in TASKS),
                   drafts=int(bool(routed['draft'])),strict=int(bool(strict['draft'])))
                continue
            y=annotations.pop(key)
            outcomes.update(n=1,correct=int(result['task']==t),missing=int(result['task'] is None))
            for name,record in [('named',parse(t,s,**context)),('routed',routed),
                               ('strict',strict),('no_context',consume(result,s))]:
                detail=measure(s,t,y,record)
                counts[name][t].update(detail)
                counts[name]['total'].update(detail)
        require(not annotations and controls['n']==2476)
        rows[loc]=dict(arms={k:{t:report(c) for t,c in v.items()} for k,v in counts.items()},
                       control=dict(controls),intents=dict(outcomes),context=context)
    return dict(results=rows,authority='DENY_ALL',executed=False)

if __name__=='__main__':
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
