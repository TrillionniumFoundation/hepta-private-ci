"""Frozen spelling and time edges, compared in a two-by-two design."""
from pathlib import Path
from collections import Counter
from functools import lru_cache
from hashlib import sha256
import gzip,json,sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
from bilingual.evaluate import grade
from bilingual.lex import LABELS
from bilingual_slots import TASKS
from calendar_eval.score import require,gold,report
from clock_spans.evaluate import readout,check_lock
from clock_spans import extract as old
from loop_action.model import extract as updated
from action_field.field import predict_batch
from pair_edit.edits import fold
from script_field.model import convert
PINS={'script_field/model.py':'73528940a9ad5589eee53b68fe9cc3f1b1611db645b40315e5bc9d0e7ade3383',
      'script_field/parameters.py':'37c7d405dd911b48a22e99498e47129fc4990b5186db07532ddb192cda432f6b',
      'script_field/WEIGHTS.json':'2d8f84101c6b933f5ccff51e0bdda3aeb0f38770dbfef3d7a65090e9cec4953a',
      'loop_action/LOCK.json':'b29413c8cc3920d825cf4ed6371d9fd5ba5252c83800a3b4d7543b2ea8e55edb'}

@lru_cache(20000)
def estimates(t,s,d):
    if t not in TASKS:
        return ()
    spans=(old if d=='base' else updated)(t,s)
    require(all(s[r['start']:r['end']]==r['value'] for r in spans))
    return tuple((r['slot'],r['start'],r['end'],r['weight']) for r in spans)

def remap(t,s,orig,d):
    return readout([dict(slot=k,start=a,end=b,value=orig[a:b],weight=v)
        for k,a,b,v in estimates(t,s,d)],orig)

def check(new,old):
    return dict(exact=new['complete_nonempty']>old['complete_nonempty'],f1=new['f1']>old['f1'],
                untagged=new['untagged_fp']<=old['untagged_fp'],outside=new['off_domain']<=old['off_domain'])

def score(rows,loc,texts,pred,d):
    counts=Counter()
    for (_,src,t,an),s,y in zip(rows,texts,pred,strict=True):
        route=LABELS[y] if y>=0 else None
        z=remap(route,s,src,d)
        if t not in TASKS:
            counts.update(negative=1,off_domain=int(bool(z)),off_domain_spans=z.total())
            continue
        aligned,q=gold(src,an)
        corr=aligned and route==t
        exact=corr and z==q
        counts.update(n=1,unaligned=int(not aligned),tagged=int(bool(q)),labels=q.total(),
            extracted=z.total(),matched=(q&z).total() if corr else 0,
            untagged_fp=int(bool(z) and not q),task_correct=int(route==t),
            complete=int(exact),complete_nonempty=int(exact and bool(q)))
    return report(counts)

def run(path):
    check_lock()
    for k,h in PINS.items():
        require(sha256((ROOT/k).read_bytes()).hexdigest()==h)
    for k,h in json.loads((ROOT/'loop_action/LOCK.json').read_bytes())['hashes'].items():
        require(sha256((ROOT/'loop_action'/k).read_bytes()).hexdigest()==h)
    manifest=json.loads((ROOT/'transport_eval/SOURCE.json').read_bytes())
    before=json.loads((ROOT/'finite_feedback/ACTION.json').read_bytes())['views']
    result={}
    for loc,m in manifest['views'].items():
        print(loc,file=sys.stderr,flush=True)
        z=gzip.decompress((path/(loc+'.gz')).read_bytes())
        require(sha256(z).hexdigest()==m['sha256'])
        rows=json.loads(z)
        gold=[LABELS.index(t) if t in LABELS else -1 for i,s,t,a in rows]
        transforms={'prior':[fold(s) if loc.startswith('zh-TW') else s for _,s,_,_ in rows],
                    'revised':[convert(s) for _,s,_,_ in rows]}
        panels={}
        for tag,txt in transforms.items():
            require(all(len(x)==len(s) and all(a.isspace()==b.isspace() for a,b in zip(x,s)) for x,(_,s,_,_) in zip(txt,rows)))
            pred=predict_batch(txt).astype(int).tolist()
            stats=grade(pred,gold)
            if tag=='prior':
                require(stats==before[loc]['scores']['clock'])
            parts={}
            for d in ('base','new'):
                parts[d]=score(rows,loc,txt,pred,d)
                parts['given_'+d]=score(rows,loc,txt,gold,d)
            if tag=='prior':
                require(parts['base']==before[loc]['spans']['scores']['full_new'])
            panels[tag]=dict(actions=stats,spans=parts,tests=check(parts['new'],parts['base']))
        a,b=panels['prior']['actions'],panels['revised']['actions']
        changed=sum(x!=z for x,z in zip(*transforms.values()))
        tests=dict(coverage=b['correct']*10>=b['n']*7,negative=b['false_positive']*100<=b['negative'],
            transfer=(b['correct']>a['correct'] and b['macro']>a['macro'] and b['false_positive']<=a['false_positive']
                if loc.startswith('zh-TW') else changed==0 and b['digest']==a['digest']),
            temporal=all(panels['revised']['tests'].values()))
        result[loc]=dict(panels=panels,changed=changed,tests=tests)
    return dict(data=result,authority='DENY_ALL',executed=False,passed=all(all(v['tests'].values()) for v in result.values()))

if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=1,allow_nan=False))
