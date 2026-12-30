"""A bounded, role-filtered second pass over visible public events. No transcript export."""
from spans import visible
from pathlib import Path
import sys,json,hashlib
D=Path(__file__).resolve().parent
R=D.parent if (D.parent/'sequence').exists() else D.parent/'r20'
ORG=R.resolve().parent/'decentralized-cell-learning-r13-20261212/organic'

class Visible:
    def __init__(self,row):self.row=row
    def __getitem__(self,name):
        if name=='role':return self.row[name]
        if name=='content' and self.row['role'] in ('user','tool'):return self.row[name]
        raise RuntimeError('field not permitted')

class Bound:
    def __init__(self,messages):
        self.messages=messages
        self.end=-1
    def __iter__(self):
        for k,m in enumerate(self.messages):
            if k>self.end:raise RuntimeError('future event')
            yield Visible(m)

def run(tau):
    user=tools=seen=episodes=0
    meta=json.loads((ORG/'archive.json').read_bytes())
    for _,row in sorted(meta['archives'].items()):
        raw=(tau/row['path']).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==row['sha256']
        for sim in json.loads(raw)['simulations']:
            messages=sim['messages']
            guard=Bound(messages)
            left=visible(guard)
            right=visible([dict(role=m['role'],content=m['content'])for m in messages if m['role'] in ('user','tool')])
            n=0
            for i,m in enumerate(messages):
                if m['role']=='user':
                    guard.end=i
                    assert next(left)==next(right)
                    n+=1
                if m['role']=='tool':tools+=1
            user+=n;seen+=n-1;episodes+=1
    assert (episodes,user,seen,tools)==(2624,18231,15607,19699)
    return dict(episodes=episodes,user_events=user,scored=seen,tool_results=tools)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
