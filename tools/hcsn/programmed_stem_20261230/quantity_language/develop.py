"""Reuse the failed public panel for development only. Run after batch finishes."""
import sys,json,re
from fractions import Fraction as F
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from dev import DEV
from batch import assess,sha
def score(answer,gold):
    nz=[(x,y) for x,y in zip(answer,gold,strict=True) if x is not None]
    r=sum(y is not None and F(x)==F(y) for x,y in nz)
    return dict(right=r,wrong=len(nz)-r,decline=len(gold)-len(nz),
        net=r-4*(len(nz)-r),refusal_ok=sum(x==y==None for x,y in zip(answer,gold)))
if __name__=='__main__':
    work,rundir=map(Path,sys.argv[1:])
    reports=json.loads((rundir/'SEALED.json').read_bytes())
    src=(work/'gsm/main/questions.json').read_bytes()
    assert reports['source']==sha(src)
    public=[json.loads(s) for s in (work/'gsm/test.jsonl').read_text().splitlines()]
    assert [q['question'] for q in public]==json.loads(src)
    target=[q['answer'].split('####')[-1].strip().replace(',','') for q in public]
    stats={}
    for name,rep in reports['runs'].items():
        raw=(rundir/(name+'.json')).read_bytes()
        assert sha(raw)==rep['answer']
        dev,m=assess(work,[t[0] for t in DEV],rep['tier'],rep['mode'])
        stats[name]=dict(panel=score(json.loads(raw),target),selfcheck=score(dev,[t[1] for t in DEV]),
                         dev_answers=dev)
    print(json.dumps(stats,sort_keys=True,indent=1))
