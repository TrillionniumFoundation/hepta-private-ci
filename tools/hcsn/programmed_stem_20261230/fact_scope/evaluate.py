"""Check original arm identity and compare all methods on whole questions."""
from pathlib import Path
import sys,json
from collections import Counter
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'fact_path'))
from score import normalize,gold
from data import NAME,checked,inputs
from native import sha,pack
def measure(rows,out,legacy=None):
    q=[q for row in rows for q in row['questions']]
    raw=(out/'predicted.json').read_bytes()
    receipt=json.loads((out/'receipt.json').read_bytes())
    assert sha(pack(q))==receipt['prompts'] and sha(raw)==receipt['prediction']
    edits=inputs(rows)[0]
    assert sha(pack(edits))==receipt['edits']
    seq=json.loads(raw)
    assert len(seq)==len(q)==3*len(rows)
    if legacy:
        old=json.loads((legacy/'stream.json').read_bytes())
        for (p,_),r in zip(seq,old,strict=True):
            for arm,m in [('base_plain','field'),('base_flat','flat')]:
                assert p[arm]==(r[m][0] if r[m] else None)
    rowscores={}
    for a in sorted(seq[0][0]):
        rowscores[a]=Counter(correct=0,wrong=0,reject=0,first=0,all=0,any=0,
                gained=0,lost=0,new_wrong=0,correct_not_a_target=0,group_error=0)
    by_depth={}
    for j,row in enumerate(rows):
        accepted=gold(row)
        assert accepted
        targets={normalize(w['target_new']['str']) for w in row['requested_rewrite']}
        length=len(row['orig']['triples'])
        by_depth.setdefault(length,{k:Counter() for k in rowscores})
        for arm,score in rowscores.items():
            case=[]
            for p,_ in seq[3*j:3*j+3]:
                label=p[arm]
                x=0 if not label else 1 if normalize(label) in accepted else -1
                base=p['base_plain']
                b=0 if not base else 1 if normalize(base) in accepted else -1
                category={-1:'wrong',0:'reject',1:'correct'}[x]
                by_depth[length][arm][category]+=1
                score[category]+=1
                score['gained']+=int(x==1 and b!=1)
                score['lost']+=int(x!=1 and b==1)
                score['new_wrong']+=int(x==-1 and b!=-1)
                score['correct_not_a_target']+=int(x==1 and normalize(label) not in targets)
                case.append(x)
            score.update(first=int(case[0]==1),any=int(1 in case),all=int(all(x==1 for x in case)),group_error=int(-1 in case))
    for c in rowscores.values():c['utility']=c['correct']-4*c['wrong']
    return dict(cases=len(rows),identity=sha((out/'receipt.json').read_bytes()),arms=rowscores,hops=by_depth)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    folder,out,legacy=map(Path,sys.argv[1:4])
    rows=checked((folder/NAME).read_bytes())
    print(json.dumps(measure(rows,out,legacy),sort_keys=True,indent=1))
