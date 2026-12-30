"""Generate finite feedback ledgers. Never used to assign any new target facts."""
import sys,json
from pathlib import Path
from collections import Counter
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'fact_decision'))
from assess import sha,pack,inputs,checked,split,NAME,normalize,gold
from data import put
def record(rows,tag,src,preds,dst):
    anchor=D.parent/'fact_decision'
    seal=json.loads((anchor/'SEAL.json').read_bytes())['reports'][tag]
    b=(src/(tag+'_input.json')).read_bytes()
    assert sha(b)==seal['inputs']
    x=json.loads(b)
    a=(preds/(tag+'_answers.json')).read_bytes()
    assert sha(a)==json.loads((D.parent/'fact_world'/(tag.upper()+'_SEAL.json')).read_bytes())['predictions']
    pred=json.loads(a)
    counter=Counter()
    entries=[]
    n=0
    for row in rows:
        answers=gold(row)
        assert answers
        idx=[]
        for _ in row['questions']:
            name=pred[n]['bound'][0]['agree']
            addr=x[n]
            if addr is not None:
                ok=int(normalize(name) in answers)
                idx.append([*addr,ok])
                counter[ok]+=1
            else:assert name is None
            n+=1
        if idx:entries.append(idx)
    assert n==len(x)==len(pred)==seal['size']
    # One event per original question group, without any subject, entity, string, or desired answer ID.
    buf=pack(entries)+b'\n'
    put(dst/(tag+'_ledger.json'),buf)
    print(tag,n,len(entries),dict(counter),sha(buf))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    old,ext,src,preds,dst=map(Path,sys.argv[1:])
    dst.mkdir(exist_ok=True)
    record(checked((old/NAME).read_bytes()),'dev',src,preds,dst)
    record(split(old,ext)[0],'new',src,preds,dst)
