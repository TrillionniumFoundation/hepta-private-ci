"""Scoring owner for sealed, shuffled, query-only global updates."""
from pathlib import Path
import sys,json
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
import r_owner as o
from r_owner import src,check,file
ARMS=('primary','parent','terminal','strict','no_lex')
def evaluate(data,folder,pin):
    check(file(folder/'seal.json')==pin,'seal')
    m=json.loads((folder/'seal.json').read_bytes())
    check(m['n']==27513,'all cases')
    order=o.order()
    cols=['answer','new_answer','answer_alias','new_answer_alias','orig_triples','new_triples','split']
    rows=src.project(data,cols)
    results={}
    for k in src.K:
        z=m['universe'][str(k)]
        p=folder/(str(k)+'.jsonl')
        check(file(p)==z['predictions'],'predictions')
        answers=[None]*len(order)
        with p.open() as f:
            for j,line in zip(order,f,strict=True):answers[j]=json.loads(line)
        groups={tag:{arm:Counter() for arm in ARMS} for tag in ('changed','overlap','test_only','unchanged')}
        control=Counter()
        for i,c in enumerate(rows):
            group=src.role(c,k)
            if group not in ('overlap','test_only','unchanged'):continue
            tags=[group]+([] if group=='unchanged' else ['changed'])
            old=c['orig_triples'][-1][2]
            target=old if group=='unchanged' else c['new_triples'][-1][2]
            col='answer' if group=='unchanged' else 'new_answer'
            canonical=c[col].upper()
            wanted={canonical}|{x.upper() for x in (c[col+'_alias'] or [])}
            pred=answers[i*3:i*3+3]
            initials=[q['parent'][0]==target for q in pred]
            for q in pred:
                control['n']+=1
                control['parent_old_id']+=q['parent'][0]==old
                control['primary_differs']+=q['primary'][0]!=q['parent'][0]
                control['tie_recovery']+=q['primary'][0] is not None and q['strict'][0] is None
                control['tie_recovery_correct']+=q['primary'][0]==target and q['strict'][0] is None
            for tag in tags:
                for arm,v in groups[tag].items():
                    hits=[q[arm][0]==target for q in pred]
                    v['n']+=3
                    v['id']+=sum(hits)
                    v['all']+=all(hits)
                    v['any']+=any(hits)
                    v['errors']+=sum(o is not None and o!=target for o,w in [q[arm] for q in pred])
                    v['canonical']+=sum((q[arm][1] or '').upper()==canonical for q in pred)
                    v['aliases']+=sum((q[arm][1] or '').upper() in wanted for q in pred if q[arm][1])
                    v['lost']+=sum(b and not a for a,b in zip(hits,initials,strict=True))
                    v['gained']+=sum(a and not b for a,b in zip(hits,initials,strict=True))
                    v['diff']+=sum(q[arm][0]!=q['parent'][0] for q in pred)
        check(groups['changed']['primary']['n']==3*k,'extent')
        conditions={}
        for tag in ('changed','test_only'):
            a=groups[tag]
            conditions[tag]=all(a['primary'][stat]>a[other][stat] for stat in ('id','all')
                                for other in ('parent','terminal','no_lex'))
        v=groups['unchanged']
        conditions['hold']=v['primary']['lost']==0 and v['primary']['errors']<=v['parent']['errors']
        results[k]=dict(groups=groups,diagnostics=control,conditions=conditions)
    return dict(pin=pin,program=file(__file__),scores=results,passes=all(all(x['conditions'].values()) for x in results.values()))
if __name__=='__main__':
    print(json.dumps(evaluate(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]),sort_keys=True,separators=(',',':')))
