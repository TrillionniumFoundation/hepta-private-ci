"""Only previously separated development records. Evaluate the semantic proposal before digit replay."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pathlib import Path
from collections import Counter
import json
from roles import Roles
from head import Head,compiled,rule
D=Path(__file__).resolve().parent
def reference(op,x,y):
    a,b=sorted(map(int,(x,y)))
    if op=='add':return str(a+b)
    if op=='diff':return str(b-a)
    if op=='mul':return str(a*b)
    if op=='div' and a and b%a==0:return str(b//a)
    return None
def judge(a,v):return '-' if a==None else 'Y' if int(a)==v else 'X'
if __name__=='__main__':
    import sys
    data=json.loads(Path(sys.argv[1]).read_bytes())
    assert len(data)==255
    roles=Roles();h=Head(compiled(sys.argv[2]))
    cnt=Counter();buckets=Counter()
    for i,x in enumerate(data):
        body,q=x['Body'],x['Question']
        c=roles.choose(body,q)
        if not c.pair:cnt['-']+=1;continue
        proposal=h.read(c.row,c.col)[0]
        assert rule(c.row,c.col,sys.argv[2])==proposal
        a=reference(proposal,*c.pair);t=judge(a,x['Answer'])
        cnt[t]+=1;buckets[proposal,t]+=1
        if t=='X':print(i,c.row,c.col,c.pair,proposal,x['Equation'],body,q)
    print(cnt,cnt['Y']-4*cnt['X'],buckets)
