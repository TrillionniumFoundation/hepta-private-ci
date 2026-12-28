"""Post-score specification of the two secondary diagnostic controls named in PROTOCOL."""
from pathlib import Path
import ast,json,hashlib
from collections import Counter
import numpy as np
from threadpoolctl import threadpool_limits
import score

root=Path(__file__).resolve().parent
def rules():
    tree=ast.parse((root/'make_panel.py').read_text())
    return next(ast.literal_eval(s.value) for s in tree.body if isinstance(s,ast.Assign) and s.targets[0].id=='groups')
def parse(query,grammar):
    # Oracle knows the entire constructed language. Match any 2 different phrases,
    # with no inspection of pair membership, identity, label or position in the panel.
    hits=[]
    for topic,_,_,template,terms in grammar:
        for i,first in enumerate(terms):
            for j,second in enumerate(terms):
                if i==j:continue
                clause=template.format(a=first,b=second)
                if query in (topic+'. '+clause,topic+'。'+clause):
                    hits.append((i,j,template.index('{a}')<template.index('{b}')))
    assert len(hits)==1
    return hits[0]
def main():
    read=lambda k:json.loads((root/(k+'.json')).read_bytes())
    rows=read('PANEL')
    result=read('SCORES')
    protocol=read('PROTOCOL')
    g=rules()
    raw=(root/'q24.bin').read_bytes()
    assert score.sha(raw)==result['model_evidence']
    assert [r['key'] for r in rows]==result['order']
    assert protocol['repair_source_sha256']==score.sha((root.parent/'repair.py').read_bytes())
    assert protocol['block_source_sha256']==score.sha((root.parent/'blocks.py').read_bytes())
    X=score.norm(np.frombuffer(raw,dtype='<i4').reshape(72,1024).astype(float))
    train=[i for i,r in enumerate(rows) if r['split']=='train']
    test=result['tests']['combined']
    y=np.array([result['actions'].index(r['action']) for r in rows])
    out=dict(protocol_sha256=result['protocol_sha256'],source_sha256=score.sha(Path(__file__).read_bytes()),
        generator_sha256=score.sha((root/'make_panel.py').read_bytes()),
        caveat='Secondary implementation specified after outcomes. Three grammar controls have the full generative lexicon.',
        controls={})
    def grade(name,v):
        out['controls'][name]=dict(metrics={k:score.grade(rows,v,y,t) for k,t in result['tests'].items()},choices=[int(v[i]) for i in test])
    votes=[]
    for group in range(6):
        members=sorted([i for i in train if rows[i]['group']==group],key=lambda i:y[i])
        assert [int(y[i]) for i in members]==list(range(4))
        v=score.classify(X@X[members].T)
        grade('group_'+str(group),v)
        votes.append(np.eye(5)[v][:,:4])
    counts=sum(votes)
    majority=score.classify(counts)
    grade('unique_plurality',majority)
    grade('strict_majority',np.where(counts.max(1)>=4,majority,-1))
    # Omniscient grammar diagnoses how many reversals can be solved by a marginal position alone.
    best=np.full(len(rows),-1)
    first=best.copy()
    last=best.copy()
    for i in test:
        a,b,a_first=parse(rows[i]['body']['request'],g)
        best[i]=a
        first[i],last[i]=(a,b) if a_first else (b,a)
    grade('oracle_full_grammar',best)
    grade('oracle_first_mentioned',first)
    grade('oracle_last_mentioned',last)
    for name,r in out['controls'].items():
        m=r['metrics']['combined']
        print(name,m['correct'],m['abstain'],m['both_correct'])
    with (root/'DIAGNOSTICS.json').open('x') as f:json.dump(out,f,indent=2)
if __name__=='__main__':
    with threadpool_limits(limits=1):main()
