"""Only the ranks, threshold bit and public source fingerprint leave the reader."""
import sys,json,hashlib
from pathlib import Path
from source import stream,FILES,digest,check
from field import ROOT,ARMS,bank,visible,RAW,CALLS

def pack(o):return json.dumps(o,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def identity(o):return hashlib.sha256(pack(o)).hexdigest()

def lock():
    z={k:digest(ROOT/k) for k in ('source.py','field.py','predict.py','score.py','PROTOCOL_ZH.md','FIELD.json','../hia_theta.py')}
    check(z['../hia_theta.py']=='f67fe08b53e875d30ea919b33634603a19daf5479293f7d3fd4b9ec586daa1e7')
    return identity(z)
def predict(k,path):
    pinned=lock()
    total=turns=0
    rows=[]
    for i,item in enumerate(stream(k,path)):
        q,history=visible(item)
        rows.append(bank(q,history))
        total+=len(history)
        turns+=sum(len(t) for t in history)
        if (i+1)%50==0:print(i+1,total,turns,flush=True,file=sys.stderr)
    check(len(rows)==500)
    return dict(dataset=k,source=FILES[k][1],profile=pinned,decisions=identity(rows),rows=rows,
        sessions=total,turns=turns,arms=list(ARMS),pulses=RAW,hia_calls=CALLS,external_actions=0,authority='DENY_ALL')
if __name__=='__main__':
    if sys.argv[1:]==['check']:print(lock())
    else:
        k,file,target=sys.argv[1:]
        r=predict(k,Path(file))
        with Path(target).open('xb') as fp:fp.write(pack(r))
        print(r['profile'],r['decisions'],r['turns'])
