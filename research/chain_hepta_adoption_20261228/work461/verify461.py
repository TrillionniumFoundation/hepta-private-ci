"""Secondary sensitivity only. Whole pre-existing groups, fixed design and weights."""
import base64,hashlib,json,zlib
from fractions import Fraction as F
from pathlib import Path
P=Path(__file__).resolve().parent
def need(ok,s):
    if not ok:raise ValueError(s)
def load(q):return json.loads((P/q).read_bytes())
need(load('ranges461.json')==load('../work423/memory423.json')['chapters'],'fixed training split')
b=(P.parent/'work458/transfer458.b64').read_bytes()
need(hashlib.sha256(b).hexdigest()=='7ca3f05510efa637e2fcfd843a1c7b566530505ffdf81bd6199ebc14d4f0ba00','measurement')
x=json.loads(zlib.decompress(base64.b64decode(b,validate=True)))
locations=load('matches461.json')
need(x['stage']=='complete' and len(x['books'])==len(locations)==3,'books')
report=[]
for b,a in zip(x['books'],locations):
    need([a['id'],a['segment'],a['offset']]==[b['id'],b['segment'],b['left']],'segment')
    rows=a['matched']
    need(b['overlap']==len(rows)==len(set(r['block'] for r in rows)),'scan')
    for row in rows:
        need(0<=row['block']<512 and row['group']==row['block']//8 and
             row['matching_chapters'] and set(row['matching_chapters'])<=set(range(1,9)),'match bounds')
    removed=sorted(set(r['group']for r in rows))
    left=[i for i in range(64)if i not in removed]
    need(len(left)>0 and len(b['groups'])==5,'retained')
    values=[sum(F(g[i]) for i in left)/(512*len(left))for g in b['groups']]
    report.append(dict(id=b['id'],matched_windows=len(rows),removed_groups=removed,retained_targets=len(left)*512,
        kept=list(map(float,values)),exact=[str(v)for v in values]))
def means(weighted):
    w=[v['retained_targets'] if weighted else 1 for v in report]
    t=[sum(wi*F(v['exact'][i])for wi,v in zip(w,report))/sum(w)for i in range(5)]
    return dict(loss=list(map(float,t)),gru_minus_hcsn=[float(t[1]-t[0]),float(t[3]-t[2])])
print(json.dumps(dict(post_hoc=True,records=report,retained=sum(v['retained_targets']for v in report),
    equal_book=means(False),equal_target=means(True)),sort_keys=True,indent=2))
