"""After forecast lock, instrument three emitted-history policies in a separate CPU replay."""
from pathlib import Path
import json,sys,collections
from rq_clock import Bank,ClockHead,reopen
from rq_control import restore
from rq_main import ARMS
from rq_slots import prepared,columns,compile_query
from rq_frame import frame
from sheet_split import check,canonical,sha,write
class Tap:
    def __init__(self,clock):
        self.clock=clock
        self.calls=[]
    def decide(self,x,role,policy):
        self.calls.append((tuple(x),role))
        return self.clock.decide(x,role,policy)
def inspect(data,session,seal_hash):
    d=Path(__file__).resolve().parent
    seal=(session/'rq_seal.json').read_bytes()
    check(sha(seal)==seal_hash,'seal')
    raw=(session/'private_predictions.json').read_bytes()
    a=json.loads(seal);check(sha(raw)==a['predictions'],'data')
    t,q,fr,meta=frame(data,a['partition'])
    check(meta==a['data'],'frame')
    src=json.loads((d/'rq_child.json').read_bytes())
    slot=Tap(Bank(reopen(src['clock'])))
    ctrl=ClockHead(restore(src['packets']),slot)
    tab={};stats=[collections.Counter(),collections.Counter()]
    pair=collections.Counter()
    seen=[set(),set()]
    for (k,text),(_,clean),forecast in zip(q,fr,json.loads(raw),strict=True):
        if not clean:continue
        if k not in tab:tab[k]=columns(t[k])
        pkt=prepared(tab[k],text)
        differs={'ewma':False,'expiry':False}
        seq=None
        for mode in ('clock','ewma','expiry'):
            slot.calls=[]
            pred,_=compile_query(pkt,'main',mode,ctrl)
            check(canonical(pred)==canonical(forecast[mode]),'replay')
            if seq is None:seq=slot.calls
            else:check(seq==slot.calls,'identical emission points')
        for x,r in seq:
            seen[r].add(x)
            number=sum(v!=0 for v in x)
            z=stats[r]
            z['calls']+=1;z['pulse_'+str(min(number,3))]+=1
            z['empty']+=int(not x)
            c=slot.clock.decide(x,r,'clock')
            for mode in differs:
                mismatch=c!=slot.clock.decide(x,r,mode)
                z[mode+'_differ']+=mismatch
                z[mode+'_differ_le1']+=int(number<=1 and mismatch)
                differs[mode]|=mismatch
        for mode,diff in differs.items():
            change=canonical(forecast['clock'])!=canonical(forecast[mode])
            check(diff or not change,'undetected discrepancy')
            pair[mode+'_changed']+=change;pair[mode+'_mismatch']+=diff
    return dict(seal=seal_hash,clean_n=meta['clean_n'],roles=['comparison','count'],stats=stats,
        unique=list(map(len,seen)),paired=pair)
