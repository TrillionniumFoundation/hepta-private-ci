"""Exercise the native consensus learner on ungrouped observations, without test rows."""
from pathlib import Path
from struct import pack,iter_unpack
from array import array
from hashlib import sha256
import json,sys,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
import film_edit as ed
from film_adapt import base,mm,keys,key,number,check,PAIRS,BODY
from film_fold import fold
R=Path(__file__).resolve().parent
FULL='997c1eda41fd064f69d203a3c78248143a08b215518c460847f2b631b07b002a'
FOLDS='5fc5bf036a9a8cbadf2dddef7fee165700763e3fc59fade404fb7e5b18a61c44'
STAGES=(41160,82320,164641,329282)
def dump(x):return (json.dumps(x,indent=1,sort_keys=True)+'\n').encode()
def fingerprint(mapping,state):
    return ed.digest(dump([(list(k),j) for k,j in mapping.items()])+state)
def bank(mapping,state,engine,paths):
    check(len(mapping)*16==len(state),'aligned')
    book=mm.Parent({},engine)
    for (k,i),(s,w) in zip(mapping.items(),iter_unpack('<QQ',state),strict=True):
        check(0<s<100 and w==ed.emit(s),'weight')
        if not w:continue
        p,j=mm.address((key(i),'P'+str(101+k[0])))
        old=book.lookup(p)
        check(old[2*j:2*j+2]==(0,0),'alias')
        book.pages[p]=old[:2*j]+(0,w)+old[2*j+2:]
    for (k,i),(_,w) in zip(mapping.items(),iter_unpack('<QQ',state),strict=True):
        check(number(book.get((key(i),'P'+str(101+k[0]))))<<14==w,'HIA readback')
    body=dict(pages=[(p,j,list(v)) for (p,j),v in sorted(book.pages.items())],
              keys=[(list(k),j) for k,j in mapping.items()],paths=paths)
    return book.fingerprint(),ed.digest(dump(body))

def forward(kernel,paths,codes,pairs,engine,refs,fold_id,training):
    mapping={}
    events=array('Q')
    state=b''
    history=[]
    trace=[]
    reads=0
    tick=0.
    touched=0
    stream=sha256()
    chain=[fingerprint(mapping,state)]
    with pairs.open('rb') as inp:
        for line,b in enumerate(inp,1):
            a,t=json.loads(b)
            if fold(t)!=fold_id:
                stream.update(b)
                sym=codes[a]
                for k in keys(t):
                    index=mapping.setdefault(k,len(mapping)+1)
                    events.append(index-1)
                    events.append(sym)
            if line not in STAGES:continue
            n=len(mapping)
            n0=len(state)//16
            n_events=len(events)//2
            reads+=n_events
            if training:
                check(training[len(trace)][fold_id]==dict(n=reads//3,sha256=stream.hexdigest()),'split')
            start=time.monotonic()
            new=kernel.apply(events.tobytes(),state+bytes((n-n0)*16))
            tick+=time.monotonic()-start
            # One old byte plus a 16-bit offset per changed pre-existing key.
            undo=b''.join(pack('<HB',i//16,state[i]) for i in range(0,len(state),16)
                          if state[i]!=new[i])
            count=len(undo)//3
            touched+=n-n0+count
            history.append((n0,undo))
            state=new
            chain.append(fingerprint(mapping,state))
            ref=refs[len(trace)]
            original,pin=bank(mapping,state,engine,paths)
            check(n==ref['keys'] and original==ref['identity'],'pages')
            if fold_id<0:check(pin==ref['checkpoint'],'snapshot')
            trace.append(dict(n=n,events=n_events,existing=count,added=n-n0,
                        undo_bytes=2+len(undo),snapshot=pin,state=chain[-1]))
            events=array('Q')
    check(not events and line==STAGES[-1] and touched<=3*len(mapping),'lifetime')
    for j in range(3,-1,-1):
        n0,undo=history.pop()
        check(chain.pop()==fingerprint(mapping,state),'stale undo')
        old=bytearray(state[:16*n0])
        for i,s in iter_unpack('<HB',undo):old[16*i:16*i+16]=ed.row(s)
        while len(mapping)>n0:mapping.popitem()
        state=bytes(old)
        check(fingerprint(mapping,state)==chain[-1],'restore')
    check(not state and not mapping,'cold')
    return dict(stages=trace,calls_seconds=tick,fold=fold_id,events=reads,
                changed=touched,undo_bytes=sum(x['undo_bytes'] for x in trace))

def run(folder,pairs,full,folds,elf):
    start=time.monotonic()
    check(sys.byteorder=='little' and array('Q').itemsize==8,'ABI')
    check(base.body()[0]==BODY and base.file(pairs)==PAIRS,'train')
    check(base.file(full)==FULL and base.file(folds)==FOLDS,'reference')
    orig=json.loads(full.read_bytes())['snapshots']
    leave=json.loads(folds.read_bytes())
    model=base.Roles(base.read(folder,'vanilla_train_templates.txt'),
             (R/'film_routes.txt').read_text(),R/'weights'/'mq_synapse.json')
    paths=[None]+sorted(set(model.exact.values()))
    codes={k:paths.index(p)-1 for k,p in model.exact.items()}
    check(set(codes.values())==set(range(49)),'alphabet')
    engine=mm.CarryNative()
    k=ed.Kernel(elf)
    test=ed.proof(k)
    before=k.calls
    runs=[]
    for j in range(-1,5):
        refs=[orig[str(i)] for i in range(1,5)] if j<0 else leave['states'][j]
        runs.append(forward(k,paths,codes,pairs,engine,refs,j,leave['training'] if j>=0 else None))
    total=sum(v['events'] for v in runs)
    check(total==4939230 and bytes(k.weight)==ed.matrix(),'all')
    return dict(source=base.file(Path(__file__)),kernel=test,body=BODY,training=PAIRS,
        runs=runs,events=total,reverted=sum(len(x['stages']) for x in runs),pages_agree=24,
        checkpoints_agree=4,rollback_to_empty=6,calls=k.calls-before,readbacks=engine.calls,
        seconds=time.monotonic()-start,gpu=False)
if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
