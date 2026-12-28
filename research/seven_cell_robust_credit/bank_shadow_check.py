"""Match the eight real child records against HIA and an independent loss enumeration."""
from itertools import product
import json
from pathlib import Path
import re
import sys

from reg57_bank import load,freeze,choose,Q
from lineage_source import check,wire,digest

HERE=Path(__file__).resolve().parent


def replay(folder,records):
    handles,head,pick=load(folder)
    check(handles and len(records)==8)
    rows=[]
    names=set()
    ids=set()
    for (a,b,c),row in zip(product(range(2),repeat=3),records,strict=True):
        shadow,actual=row
        kind,train,first,second,chosen,parent,left,right,ack=shadow.split()
        label,episode,source,held,answer,pred,prior,observed,keep=actual.split()
        check(kind=="SHADOW" and label=="FROZEN")
        check((int(train),int(first),int(second))==(a,b,c))
        check(episode.startswith("sample.") and keep in ("true","false"))
        check(int(source)==a*Q and int(observed)==(1-a)*Q)
        check(prior==parent and 0<int(parent)<Q)
        check(len({episode,held,left,right})==4)
        for item in (left,right):
            check(item.startswith("forecast."))
        for h in (ack,answer):
            check(re.fullmatch("[a-f0-9]{64}",h) and int(h,16)>0 and h not in ids)
            ids.add(h)
        check(episode not in names)
        names.add(episode)
        bank=freeze(head,Q//8,3*Q//8,a)
        check(bank==tuple((1+2*(a+i))*(Q//8) for i in (1,0,2)))
        q=choose(pick,bank,[b,c])
        losses=[(x-b*Q)**2+(x-c*Q)**2 for x in bank]
        check(q==int(chosen)==bank[losses.index(min(losses))]==(1+2*(a+b+c))*(Q//8))
        check((keep=="true")==(a!=b))
        check(int(pred)==(int(parent) if keep=="true" else a*Q))
        rows.append(dict(bits=[a,b,c],slot=bank.index(q),q=q,parent=int(parent),
                         used=int(pred),keep=keep=="true",ticket=episode,proof=ack))
    return dict(records=digest(records),rows=rows,independent_b=False)


if __name__=="__main__":
    data=json.loads((HERE/"bank_shadow_rows.json").read_bytes())
    sys.stdout.buffer.write(wire(replay(Path(sys.argv[1]),data)))
