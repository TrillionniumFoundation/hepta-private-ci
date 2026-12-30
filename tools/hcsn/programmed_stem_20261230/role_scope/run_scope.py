"""Freeze before generating interference and running the detached CPU readers."""
from collections import Counter,defaultdict
from pathlib import Path
import json,sys,hashlib,tempfile
from scope import Frame,g,HERE,ALL,WEIGHTS,evaluate,verify
from model import generations
from cases import HELD,held,drift
from panels import generate,challenges
FILES=['scope_table.py','FIELD.json','scope.py','panels.py','run_scope.py','PROTOCOL_ZH.md',
       '../role_margin/model.py','../role_margin/cases.py','../role_margin/editor.py',
       '../role_margin/PRECISION.json','../role_growth/grow.py','../hia_theta.py',
       '../span_relation/roles.py','../span_relation/fill.py','../span_relation/FIELD.json',
       '../span_norm/matched.py','../span_cell/reader.py','../span_cell/run.py','../span_cell/BASIS.json']
LOCK=HERE/'LOCK.json'


def hashes():return {k:hashlib.sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def original():
    for stem,key in HELD:
        for label,batch in [('template',held(key,stem)),('drift',drift(key,stem))]:
            for item in batch:
                text,q,y=item[-3:]
                yield dict(key=key,text=text,q=q,target=y,panel=label,label=str(item[1] if label=='template' else item[0]))


def address(text,y):
    if y is None:return (-1,-1)
    assert text.count(y)==1
    i=text.index(y)
    return (i,i+len(y))


def measure(rows):
    views={}
    groups=defaultdict(lambda:defaultdict(Counter))
    examples={}
    traces=hashlib.sha256()
    seen=set()
    for case in rows:
        key,text,q,y,panel=(case[k] for k in ('key','text','q','target','panel'))
        if key not in views:views[key]=generations(key)[-1]
        view=views[key]
        scores,_,frame=evaluate(text,q,view)
        target=address(text,y)
        tags=['all',panel,panel+'_'+case['label']]
        if 'length' in case:
            tags.extend((panel+'_n'+str(case['length']),panel+('_positive' if y else '_empty'),
                    panel+'_form'+str(case['form']),panel+'_key_'+key))
            if case['length']<15:tags.extend((panel+'_short',panel+'_short_'+case['label']))
        if panel in ('template','drift'):tags.append('old')
        if panel=='alone' and y is not None:tags.append('alone_expected_present')
        seen.add((text,q))
        baseline=scores['four_static']==target
        for k,p in scores.items():
            value=int(p==target)
            assert p==(-1,-1) or p in frame.obj.span
            for tag in tags:
                groups[tag][k].update(n=1,hit=value,reject=int(p==(-1,-1)),
                    gain=int(value>baseline),loss=int(value<baseline),
                    false_assertion=int(y is None and p!=(-1,-1)))
        name=panel+'_'+case['label']
        focus='strict' if panel=='alone' else 'scope'
        if name not in examples and scores[focus]!=target:
            examples[name]=dict(**case,observed={k:frame.title(v) for k,v in scores.items()})
        traces.update(g.pack([case,scores]))
    return dict(groups=groups,distinct_text_questions=len(seen),
        sources={k:f.rows for k,f in views.items()},trace=traces.hexdigest(),failures=examples)


def extra():
    view=generations('praised')[-1]
    data,q=challenges()
    report=[]
    for label,text,want in data:
        scores,events,f=evaluate(text,q,view,True)
        report.append(dict(label=label,text=text,want=want,events=events,
            answers={k:f.title(p) for k,p in scores.items()}))
    return dict(rows=report,q=q)


def main():
    if sys.argv[1]=='freeze':
        with LOCK.open('x') as out:out.write(json.dumps(hashes(),indent=1,sort_keys=True)+'\n')
        return
    raw=LOCK.read_bytes()
    assert hashes()==json.loads(raw)
    digest=hashlib.sha256(raw).digest()
    seed=int.from_bytes(digest[:7],'big')
    tempfile.tempdir=str(HERE)
    old=measure(original())
    baseline=json.loads((HERE/'../role_margin/PRECISION.json').read_bytes())['modes']['real']
    assert old['groups']['old']['four_static']['hit']==baseline['global_ceiling']==504
    new=measure(generate(seed))
    assert new['groups']['all']['scope']['n']==3072
    report=dict(lock=digest.hex(),seed=seed,unit_transitions=verify(),history=old,new=new,challenges=extra())
    assert hashes()==json.loads(raw)
    with Path(sys.argv[1]).open('x') as out:out.write(json.dumps(report,sort_keys=True,indent=1)+'\n')


if __name__=='__main__':
    assert __debug__
    main()
