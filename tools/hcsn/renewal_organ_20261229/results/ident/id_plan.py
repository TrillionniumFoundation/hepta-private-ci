"""Immutable synthetic categorical laws. No policy imports."""
from pathlib import Path
from hashlib import sha256
import json
HERE=Path(__file__).resolve().parent
raw=(HERE/'marked_clock.json').read_bytes()
if sha256(raw).hexdigest()!='a32ba31a0df98c441d4cebd421c93cc00faf469db47412a0f6683edd6374cbc7':raise ValueError('fixture')
rows=json.loads(raw)['action_service_wall_ns']
# Outcome order (continuation values -1.5,-1,-0.5,-0.25,0).
# Last-but-one is no jump. Successor 2 = first two, successor 1 = third or fifth.
n=[sum(a==i and (w>=1500000)==high for a,w in rows)for i,high in [(1,1),(1,0),(0,1),(0,0)]]
def event(masses,none):
    u,v,w,z=masses
    return (u,v,w,none,z)
BASE=event(n,192)
GOOD=event([0,48,0,144],192)
BAD=event([144,0,48,0],192)
MINVAR=event([8,96,88,0],192)
MAXVAR=event([96,8,0,88],192)
SCENES={'favorable':(BASE,GOOD),'reversed':(BASE,BAD),
       'rate':(BASE,event(n,576)),'tie':(BASE,BASE),'cross':(MAXVAR,MINVAR),
       'switch_fee':(BASE,MINVAR)}
POLICIES=('balanced','past','sparse','missing')
N=8192
K=20
AT=(32,128,512,2048,8192)
def seed(scene,i,policy):return int(sha256(f'ndu-id-01/{scene}/{i}/{policy}'.encode()).hexdigest(),16)
if __name__=='__main__':print(json.dumps(dict(worlds=SCENES,policies=POLICIES,n=N,k=K,checkpoints=AT),indent=1,sort_keys=True))
