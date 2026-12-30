"""Check actual bundle bytes. No external data or device calls."""
from hashlib import sha256
from dataclasses import replace
from types import MappingProxyType
import json,sys,base64,zlib
import numpy as np
from clock import load,decode,Track,H,HERE,require,handover,minimize

ARCHIVE=HERE.parent/'role_bundle'
CONTENT_PIN='ebd8a3b5f9986589e5bcb8f887d3cf1feb098d08441e7e2be19460e6da966c44'
SOURCE_PIN='6d6cfa8382a2bc0c29e62b9015199dfd919f67e328740fea949f65b72f0f4748'
MODEL=(0,1,2,3,2,1,0)
STRIDE=22312

def readback():
    raw=base64.b64decode((ARCHIVE/'READBACK.z.base64').read_bytes().strip(),validate=True)
    d=zlib.decompressobj()
    b=d.decompress(raw,7*STRIDE+1)
    require(len(b)==7*STRIDE and d.eof and not d.unused_data and not d.unconsumed_tail)
    require(sha256(b).hexdigest()==CONTENT_PIN)
    reports=json.loads((ARCHIVE/'NATIVE.json').read_bytes())['rows']
    rows=[]
    for i,(k,rec) in enumerate(zip(MODEL,reports,strict=True)):
        f=b[i*STRIDE:(i+1)*STRIDE]
        require(rec['model']==k and rec['payload']==sha256(f).hexdigest())
        require(f[:4072]==b[:4072])
        gain=np.frombuffer(f,dtype='<f4',offset=4072).reshape(912,5)
        require(np.isfinite(gain).all() and np.array_equal(gain,np.floor(gain)))
        require(not np.signbit(gain).any() and gain[:,1].max()<=65536 and gain[:,2:].max()<=2)
        n=(0,693,693,912)[k]
        require(not gain[n:].any() and (gain[:n,0]==1).all() and not gain[:,2+k:].any())
        rows.append(gain.astype('<u4'))
    return rows

def actual():
    frames=readback()
    return np.stack([frames[i][:,1+i] for i in range(1,4)]).astype('u1')

def serve(view,live):
    n=len(view.weights)
    weights=MappingProxyType({623+i:int(g) for i,g in enumerate(live.gain()[:n])})
    address=view.address
    event=view.address.get('praised',None)
    if n:
        current=replace(view,weights=weights,version="local-simulation")
        require(event==1077)
    else:
        current=view
        require(not weights)
    import codec as c,roles
    text='Alba praised Miro. Miro quietly praised Dara.'
    ans,index,_=c.read(roles.Relation(text),'Who did Miro praise?',current)
    if n:require(event==index)
    return text[slice(*ans)]

def journey(bank):
    frames=readback()
    sys.path.insert(0,str(HERE.parent/'role_growth'))
    import codec as c
    require(sha256(c.BLOB.read_bytes()).hexdigest()==SOURCE_PIN)
    views=c.load()
    live=bank.open(912)
    checkpoints=[]
    trail=[]
    for age,frame in zip(MODEL,frames,strict=True):
        if age>live.age:live=live.step(frame[:,1+age])
        elif age<live.age:live=live.undo()
        require(live.age==age)
        require(np.array_equal(live.gain(),frame[:,1]))
        if age:
            evidence=np.array(live.history()).T
            n=len(views[age].support)
            require(np.array_equal(evidence,frame[:,2:2+age]))
            require(np.array_equal(evidence[:n],np.asarray(views[age].support)))
            require(np.array_equal(live.gain()[:n],list(views[age].weights.values())))
        if len(checkpoints)<=age:checkpoints.append(live)
        else:require(checkpoints[age]==live)
        trail.append([age,int(live.gain()[454]),serve(views[age],live)])
    gold=json.loads((ARCHIVE/'REPLAY.json').read_bytes())['answers']
    require([z[-1] for z in trail]==gold)
    original=checkpoints[3]
    fork=original.change(454,3,0)
    require(fork.bank is original.bank and fork.undo()==original.undo())
    require(np.flatnonzero(fork.gain()!=original.gain()).tolist()==[454])
    require(fork.change(454,3,2)==original)
    test=serve(views[3],fork)
    require(test!=gold[3])
    second=original.change(454,1,2)
    require(second.change(454,1,1)==original)
    require([int(x[454]) for x in second.history()]==[2,0,2])
    replay=handover(second)
    require(replay.native_calls==912*3*27)
    return dict(exact_gain_checks=len(MODEL)*912,models=list(MODEL),
                readback_sha256=CONTENT_PIN,columns_sha256=SOURCE_PIN,weight_row=454,
                history_454=[int(x[454]) for x in original.history()],journey=trail,
                hypothetical_last_zero=[int(fork.gain()[454]),test],
                hypothetical_first_two=[int(second.gain()[454]),serve(views[3],second)],
                historical_edit_hia_calls=replay.native_calls,edited_columns=1,rollback_exact=True)

def independence(bank):
    t=bank.open(1)
    for _ in range(H):t=t.step([2])
    require(int(t.ids()[0])==3**H-1)
    require(t.undo(H)==bank.open(1))
    # Whole history is retained even where equivalent future scores would merge.
    seq=bank.open(3**H)
    xs=[]
    order=np.arange(3**H,dtype='u4')
    for i in range(H):
        x=(order//(3**(H-i-1)))%3
        xs.append(x)
        seq=seq.step(x)
        require(np.array_equal(seq.ids(),order//(3**(H-i-1))))
    for age in range(H+1):
        head=seq.undo(H-age)
        require(np.array_equal(head.ids(),order//3**(H-age)))
        require(np.array_equal(head.gain(),bank.levels()[age][head.ids()]))
    require(all(np.array_equal(x,y) for x,y in zip(seq.history(),xs,strict=True)))
    # A minimal terminal state need not identify its predecessor or permit clock extension.
    layer=minimize(bank.levels())
    keys=layer[-1][1]
    order=np.argsort(keys,kind='stable')
    previous=bank.levels()[-2][order//3]
    split=np.flatnonzero((np.diff(keys[order])==0)&(np.diff(previous)!=0))[0]
    i,j=map(int,order[split:split+2])
    collision=[i,j,int(seq.gain()[i]),int(previous[split]),int(previous[split+1])]
    sub=Track(bank,H,seq.ids()[[i,j]].tobytes())
    native=handover(sub)
    host=handover(sub,'q24')
    require(np.array_equal(native._state,host._state))
    a=native.step(np.zeros(2),dt=.27)
    b=host.step(np.zeros(2),dt=.27)
    require(np.array_equal(native._state,host._state) and np.array_equal(a,b))
    extension=np.rint(65536*np.minimum(1.,2*a)).astype(int).tolist()
    require(extension[0]!=extension[1])
    bad={}
    for key,fn in {
        'future':lambda:t.step([0]), 'past':lambda:t.undo(11),'negative':lambda:t.undo(-1),
        'age':lambda:Track(bank,0,b'\1\0'),'wide':lambda:bank.open(1).step([2,2]),
        'fraction':lambda:bank.open(1).step([.5]),'negative_count':lambda:bank.open(1).step([-1]),
        'overflow_count':lambda:bank.open(1).step([3]),'wrong_column':lambda:t.change(-1,1,0),
        'wrong_tick':lambda:t.change(0,0,2),'bad_write':lambda:t.change(0,1,3),
        'bad_table':lambda:decode((HERE/'SPLIT.z.base64').read_bytes(),'0'*64,True),
        'mutable':lambda:Track(bank,0,bytearray(2)),
    }.items():
        try:fn()
        except ValueError:bad[key]=True
        else:raise AssertionError(key)
    return dict(history_checked=3**H,generation_inverse_checks=(H+1)*(3**H),
                rejected=sorted(bad),same_terminal_different_previous=collision,
                next_zero_after_rehydration=extension,handover_hia_calls=native.native_calls)

if __name__=='__main__':
    b=load()
    print(json.dumps(dict(actual=journey(b),synthetic=independence(b)),sort_keys=True,indent=1))
