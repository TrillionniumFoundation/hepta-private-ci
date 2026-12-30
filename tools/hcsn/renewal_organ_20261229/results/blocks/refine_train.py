"""Development only. Author TRAIN labels remain in this evaluator."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from world_metric import group_rows,TYPES,nextboard,score
from world_parser import read,direct
from world_bind import infer
from world_refine import propose
def predict(v,g,name):
    return propose(v,infer(v,g),name)[0]
def draft(seq,g,name):
    result=[]
    for s in seq:
        rows=[];chain=[];x=s['initial']
        for t in s['steps']:
            rows.extend(predict(v,g,name)for v in t['rows'])
            if s['complete']:
                v=dict(t['rows'][0],board=x)
                a=predict(v,g,name)
                x=nextboard(x,a);chain.append(a)
        result.append(dict(independent=rows,chain=chain))
    return result
def report(root,arms):
    seq=[s for group in TYPES for s in group_rows(root,group,'train')]
    g=read(HERE/'role_direct.json')
    pred={a:draft(seq,g,a)for a in arms}
    return score(seq,pred,[])
if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]),sys.argv[2:]),sort_keys=True,indent=1))
