"""Reproduce locked rules on already-used CF 2400, then score in a second pass."""
from pathlib import Path
import sys,json,hashlib
from collections import Counter,defaultdict
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
from mq_visible import load,PINS,sha
import mq_orbit_single as core
from mq_syntax import Grammar,decisions,MIX
from mq_syntax_bound import bundle,VIEWS,grade

def locked():
    m=json.loads((root/'syntax_lock.json').read_bytes())
    for name,d in m.items():core.check(sha((root/name).read_bytes())==d,'locked program')
    return m

def predict(a,d,u,E,wide,scripts,choose=decisions):
    sys.path.insert(0,str(scripts))
    import mq_english,mq_facts
    nd=mq_facts.graph(a)[1]
    names=dict(nd)
    for k,n in mq_facts.graph(json.loads(wide.read_bytes()))[1].items():
        if k not in names and len(n)==1:names[k]=n
    p=mq_english.Parser(nd,d,d)
    grammar=Grammar(p)
    rows=defaultdict(list);signature=hashlib.sha256()
    checks=Counter()
    for i,c in enumerate(a[600:]):
        display={r['target_new']['id']:r['target_new']['str'] for r in c['requested_rewrite']}
        for question in c['questions']:
            feats,old=grammar.options(question,E[i],d)
            checks['questions']+=1;checks['options']+=len(feats)
            read=core._Local(u)
            fresh={q:core.image(read,E[i],q) for q in feats}
            for tag,labels,images in [('old',nd,old),('new',names,fresh)]:
                def name(v):
                    if v in display:return display[v]
                    if len(labels.get(v,()))==1:return next(iter(labels[v]))
                    return None
                picks=choose(feats,images)
                text={k:(v,name(v)) for k,v in picks.items()}
                synopsis={k:bundle(feats,images,k) for k in VIEWS}
                for k,v in picks.items():
                    if v is not None:core.check(v in synopsis['weights'][2],'non-invariant decision')
                signature.update(json.dumps(text,sort_keys=True,separators=(',',':')).encode()+b'\n')
                rows[tag].append((i,text,synopsis))
    return dict(checked=dict(checks),prediction_signature=signature.hexdigest()),rows

def report(items,gold):
    scores=defaultdict(Counter);diagnostics={}
    fiber_checks={tag:{} for tag in VIEWS}
    for idx,text,synopsis in items:
        truth,aliases=gold[idx]
        p=text['rank_cover'][0]
        before='none' if p is None else 'good' if p==truth else 'wrong'
        for arm,(v,word) in text.items():
            after='none' if v is None else 'good' if v==truth else 'wrong'
            cnt=scores[arm]
            cnt[before+'_to_'+after]+=1
            cnt['answered']+=int(v is not None)
            cnt['wrong']+=int(after=='wrong')
            cnt['correct']+=int(after=='good')
            cnt['string']+=int(bool(word and core.normal(word) and core.normal(word) in aliases))
            cnt['gained']+=int(before!='good' and after=='good')
            cnt['lost']+=int(before=='good' and after!='good')
        key,role,avail=synopsis['weights']
        outputs=tuple(sorted((k,avail[y] if y is not None else None) for k,(y,w) in text.items()))
        core.check(fiber_checks['weights'].setdefault(key,outputs)==outputs,'decisions not invariant')
    for k in VIEWS:
        inputs=((*s[k],text['rank_cover'][0],gold[i][0],text) for i,text,s in items)
        diagnostics[k]=grade(inputs)
    return dict(scores={k:dict(v) for k,v in scores.items()},bounds=diagnostics)

def main(base,wide,source1,source2,scripts,additional=False):
    lock=locked()
    if additional:
        extra=json.loads((root/'challenge_lock.json').read_bytes())
        for name,d in extra.items():core.check(sha((root/name).read_bytes())==d,'locked challenge')
        lock.update(extra)
        from mq_syntax_challenge import challenge
        def choose(features,images):
            result=challenge(features,images)
            result['rank_cover']=result.pop('base')
            return result
    else:choose=decisions
    a,d,u,E,rows=load(base,wide,source1,source2,scripts)
    before,items=predict(a,d,u,E,wide,scripts,choose)
    # No endpoint reference or alias is read before all decisions are frozen.
    gold=[(c['orig']['new_triples'][-1][2],
           {core.normal(w) for w in [c['new_answer'],*c['new_answer_alias']]}) for c in a[600:]]
    result={name:report(rs,gold) for name,rs in items.items()}
    for tag,ok,wrong in (('old',5198,100),('new',5599,107)):
        ctrl=result[tag]['scores']['rank_cover']
        core.check(ctrl['correct']==ok and ctrl['wrong']==wrong,'control')
    return dict(locked=lock,pins=PINS,before=before,result=result)

if __name__=='__main__':
    try:
        mode=sys.argv[-1]=='--challenge'
        out=main(*map(Path,sys.argv[1:-1] if mode else sys.argv[1:]),additional=mode)
    except Exception as exc:
        t=exc.__traceback__;loc=[]
        while t:
            loc.append((Path(t.tb_frame.f_code.co_filename).name,t.tb_lineno));t=t.tb_next
        print(json.dumps(dict(error=type(exc).__name__,locations=loc)),file=sys.stderr)
        raise SystemExit(2) from None
    print(json.dumps(out,separators=(',',':'),sort_keys=True))
