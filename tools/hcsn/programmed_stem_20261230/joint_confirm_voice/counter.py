"""After scoring, replay the first observed failures as explicit examples. No threshold changes."""
from pathlib import Path
import sys,json,math
import numpy as np
from combine import Session,Receiver,need,pin
from pair import pools,banks
from capture import collect,signature
from corpus import labels,fetch
from intake import wrap


def prefix(path):
    length=sum(sum(math.dist(a,b) for a,b in zip(g,g[1:])) for g in path)*2/3
    parts=[]
    for g in path:
        points=[g[0]]
        parts.append(points)
        for a,b in zip(g,g[1:]):
            d=math.dist(a,b)
            if d>=length:
                if d>0:points.append([x+(y-x)*length/d for x,y in zip(a,b)])
                return parts
            length-=d
            points.append(b)
    return parts


def replay(visual,speech,folder):
    receiver=Receiver(visual,speech)
    book=Session(receiver)
    with np.load(folder/'private.npz',allow_pickle=False)as a:records=dict(a)
    need(signature(records)==json.loads((folder/'CAPTURE.json').read_bytes())['signatures'])
    paths,_,written,_=collect(folder/'uci.zip','tes')
    group,y,rep=labels('held')
    index=50*(group-4)+rep
    match=pools(written)[y,index]
    wav=fetch(folder/'voices','held')
    short=banks(records['pen_short'][match],records['sound_short'])['screen']
    pos=int(np.flatnonzero((short>=0)&(short!=y))[0])
    altered=wav[pos][:len(wav[pos])*2//3]
    a=book.begin()
    first=book.offer((a,prefix(paths[match[pos]])),(a,wrap(altered)))
    need(first['digit']==short[pos])
    check=book.confirm(a,int(y[pos]))
    wrong=book.confirm(a,first['digit'])
    undo=book.withdraw(a)
    need([check['status'],wrong['status'],undo['status']]==['rejected','noted','withdrawn'])
    out={'early':dict(intended=int(y[pos]),offered=first['digit'],enter_true=check['status'],
                      repeat_candidate=wrong['status'],undo=undo['status'])}
    mask=(y==6)|(y==8)
    swap=index[mask]*10+14-y[mask]
    pred=banks(records['pen'][match[mask]],records['sound'][swap])['screen']
    j=int(np.flatnonzero(pred>=0)[0])
    s=int(np.flatnonzero(mask)[j])
    expected=book.begin()
    other=Session(receiver).begin()
    voice=wrap(wav[swap[j]])
    ink=paths[match[s]]
    broken=book.offer((expected,ink),(other,voice))
    accepted=book.offer((expected,ink),(expected,voice))
    need(broken['status']=='rejected' and accepted['digit']==pred[j])
    out['wrong_binding']=dict(written=int(y[s]),spoken=int(y[swap[j]]),different_ticket=broken['status'],
                            same_ticket=accepted['digit'],undo=book.withdraw(expected)['status'])
    for tag,n in [('silence',800),('joined',0)]:
        d=banks(records['pen'][match[::2]],records[tag])['screen']
        j=int(np.flatnonzero(d>=0)[0])
        v=wrap(np.concatenate([wav[2*j],np.zeros(n,'<i2'),wav[2*j+1]]))
        t=book.begin()
        r=book.offer((t,paths[match[2*j]]),(t,v))
        need(r['digit']==d[j])
        out[tag]=dict(spoken=y[2*j:2*j+2].tolist(),offered=r['digit'],undo=book.withdraw(t)['status'])
    return out


if __name__=='__main__':
    print(json.dumps(replay(*map(Path,sys.argv[1:4])),sort_keys=True,indent=1))
