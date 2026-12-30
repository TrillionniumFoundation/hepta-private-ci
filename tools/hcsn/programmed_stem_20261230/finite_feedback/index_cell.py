"""Deliver readout indices as bounded one-hot features. No user text or device actions."""
import json,sys
from pathlib import Path
from hashlib import sha256
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'closed_consumer'))
import run,verify

def consume(folder,checks):
    lock=json.loads((HERE/'TRAIN_LOCK.json').read_bytes())
    audit=json.loads((HERE/'PARTIAL.json').read_bytes())
    index=audit['stages'][-1]['options']['minimum']
    if not index or audit['stages'][-1]['staged']!=lock['candidates'][index]:
        raise ValueError('no locked selection')
    b=(Path(folder)/'ff-train.bin').read_bytes()
    n=lock['n']
    if sha256(b).hexdigest()!=lock['decisions'] or len(b)!=65*n:
        raise ValueError('decision digest')
    # The lexical order is query/set/remove, the consumer expects set/query/remove.
    routes={255:0,0:2,1:1,2:3,3:5,4:4,5:6,6:7}
    table=[routes[x] for x in b[n*index:n*(index+1)]]
    data=[(r,[int(k==r)<<24 for k in range(1,8)]) for r in table]
    ids=[bytes.fromhex(lock['candidates'][j]) for j in (0,index)]
    hcf=verify.packet(1,*ids,data)
    result=run.run(checks,hcf)
    return dict(locked_decisions=lock['decisions'],selected=index,count=n,
        decisions_per_route=[table.count(i) for i in range(8)],
        packet_sha256=sha256(hcf).hexdigest(),bytes=len(hcf),
        authority='DENY_ALL',external_actions=0,executed=False,
        assessment='staged one-hot dispatch only',receipt=result)

if __name__=='__main__':
    print(json.dumps(consume(*sys.argv[1:]),sort_keys=True,indent=1))
