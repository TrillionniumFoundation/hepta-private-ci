"""Run one version-bound operation in a new, isolated interpreter."""
import sys,os,json,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from receiver import Pins,Receiver,Selection,TOP1,RESTORE,NotReady
def need(x):
    if not x:raise ValueError('claim')
def sha(x):return hashlib.sha256(x).hexdigest()
def proc(a):
    i=a['index']
    v=a['versions'][i]
    current=Pins(v['manifest'],v['matrix'])
    mode=a['mode']
    level=a['level']
    revision=a['revision']
    db=Receiver(Path('current.sqlite'),readonly=mode=='read')
    out=dict(index=i,op=mode,level=level,pid=os.getpid(),revision=revision)
    if mode=='part':
        request=db.next_part(current,level)
        need(request is not None)
        record=a['frame']
        need(record['index']==i and record['kind']==request.kind)
        q=bytes.fromhex(record['request'])
        r=bytes.fromhex(record['response'])
        need(q==b'GET1'+bytes.fromhex(request.sha256) and len(r)==4+int.from_bytes(r[:4],'big'))
        need(len(q)+len(r)==request.framed_bytes)
        need(db.accept(current,request.kind,r[4:]))
        nxt=db.next_part(current,level)
        out.update(framed=request.framed_bytes,kind=request.kind,next_part=nxt.kind if nxt else None)
        return out
    if mode=='switch':
        prev=a['expected']
        expected=None
        if prev:
            earlier=a['versions'][prev[0]]
            expected=Selection(Pins(earlier['manifest'],earlier['matrix']),prev[1],prev[2])
        need(db.next_part(current,level) is None)
        selected=db.select(current,level,expected=expected)
        need(selected.revision==revision)
    else:need(mode=='read')
    snap=db.open_current(current,level,revision=revision)
    need(snap.original_verified==(level==RESTORE))
    if level==RESTORE:
        data=snap.original()
        need(len(data)==1542 and sha(data)==v['matrix'])
        out['matrix']=sha(data)
    else:
        try:snap.original()
        except NotReady:pass
        else:raise ValueError('surplus')
    if mode=='read':
        features=a['features']
        answers=bytes(snap.top1(x)for x in features)
        need(len(features)==271 and sha(answers)==v['choices'])
        out['choices']=sha(answers)
        out['next']=db.next_part(current,RESTORE)
    return out
if __name__=='__main__':print(json.dumps(proc(json.load(sys.stdin)),sort_keys=True))
