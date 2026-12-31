"""ClockOwner peer. Intended for a new private directory and the synthetic five-event stream only."""
import json,sys,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import owner_span_physical as span
from owner_span_physical import SESSION,PROTOCOL,request,inputs,sha,check,verify,status
KINDS=['forecast','observe','forecast','observe','terminal']
def item(i):
    kind=KINDS[i]
    data=inputs(i//2).tobytes() if kind=='observe' else b''
    return dict(seq=i,attempt=i+1,kind=kind,request=request(i,kind,data))
def issue(a,i,other=False):
    kind=KINDS[i]
    args=(inputs(i//2,other and i==1),) if kind=='observe' else ()
    return getattr(a,kind)(SESSION,i,*args)
def binding():
    bound=span.codec.identity(span.ClockOrgan(),PROTOCOL)
    return bound,sha(span.codec.canonical(bound).encode())
def init(root):
    root.mkdir(mode=0o700)
    bound,identity=binding()
    with span.ClockOwner(root/'live.sqlite',create=True,protocol_commit=PROTOCOL) as a:
        a.create_session(SESSION)
    initial=verify(root/'live.sqlite',bound)
    check(initial['roots']==[span.seed(identity,SESSION)],'base')
    return dict(op='init',identity=identity,session=SESSION,initial=initial['roots'][0],
                requests=[item(i) for i in range(5)])
def compare(root,ack,cmd):
    bound,identity=binding()
    check(ack.get('ok') is True and type(ack['n']) is int and 0<=ack['n']<=5,'witness')
    c=span.Client(identity)
    c.n,c.root=ack['n'],ack['root']
    note=ack['pending']
    if note is not None:
        check(c.n<5 and note==item(c.n),'foreign intent')
    outstanding=None if note is None else note['request']
    live=root/'live.sqlite'
    prev=verify(live,bound)
    reason=status(c,prev,outstanding)
    if cmd=='read':
        return dict(before=reason,revision=len(prev['roots'])-1,checked=prev['replay_steps'])
    if cmd=='controls':
        check(c.n==5 and note is None and reason=='confirmed','must complete first')
        out={}
        for name,n,other in [('stale',2,False),('fork',5,True)]:
            db=root/(name+'.sqlite')
            with span.ClockOwner(db,create=True,protocol_commit=PROTOCOL) as a:
                a.create_session(SESSION)
                for i in range(n):
                    issue(a,i,other)
            probe=verify(db,bound)
            result=status(c,probe)
            check(result==name,'did not detect '+name)
            out[name]=dict(result=result,events=n,checked=probe['replay_steps'],
                state_same=probe['state']==prev['state'],receipt_same=probe['last']==prev['last'])
        check(out['fork']['state_same'] and out['fork']['receipt_same'],'control')
        return out
    check(cmd in ('apply','before','after') and note is not None,'missing intent')
    check(reason in ('confirmed','needs_ack'),'unsafe checkpoint or undocumented event')
    n=c.n
    if cmd!='apply':
        check(reason=='confirmed','fault only on new events')
    class Owner(span.ClockOwner):
        def _before_commit(self,kind,seq):
            check([kind,seq]==[KINDS[n],n],'write range')
            if cmd=='before':
                os._exit(81)
    with Owner(live,protocol_commit=PROTOCOL) as a:
        r=issue(a,n)
        if cmd=='after':
            os._exit(82)
    after=verify(live,bound)
    blob=span.codec.canonical(r)
    check(blob==after['last'] and status(c,after,outstanding)=='needs_ack','unbound response')
    msg=dict(op='commit',identity=identity,session=SESSION,**item(n),state=r['state_sha256'],receipt=sha(blob.encode()))
    c.ack(r,KINDS[n],inputs(n//2).tobytes() if KINDS[n]=='observe' else b'')
    check(status(c,after)=='confirmed','advance')
    return dict(before=reason,revision=len(after['roots'])-1,ack=msg,expected=c.root,
                checked=[prev['replay_steps'],after['replay_steps']])
def main():
    span.setup(Path(sys.argv[1]).resolve())
    root=Path(sys.argv[2])
    check(root.is_absolute() and root.resolve()==root,'lab path')
    cmd=sys.argv[3]
    got=init(root) if cmd=='init' else compare(root,json.load(sys.stdin),cmd)
    print(json.dumps(got,sort_keys=True))
if __name__=='__main__':
    main()
