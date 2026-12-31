"""Replay the previously exposed intent set with fixed, fully reloaded context heads."""
from slot_child import *
def predict(d,src,banks,storage,patch,feedback,child,pin):
    meta=pinned(child/'slot_child.json',pin)
    need(meta['ledger']==FEED and meta['source']==SEAL,'origin')
    index,field,support=allocate(feedback)
    need({str(i):v for i,v in index.items()}==meta['address'],'mapping')
    head=child/'feedback_heads.npz'
    need(sha(head.read_bytes())==meta['sha256'],'binary')
    data=get(src,'x')
    need(len(data)==2974 and json.loads((src/'slot_source.json').read_bytes())['part']=='test','size')
    active,C,P,spans=bank(data,'hcsn',storage/'intent_1B.npz')
    parent=P.argmax(1)
    next_input=apply(active,groupids(active,spans,parent,'context'),index)
    pred={'base':parent};terms={'hcsn':spans}
    codesets={}
    _,_,previous=original(banks,storage,patch,'1B')
    pred['both']=(active@previous.astype('i4')).argmax(1)
    inventory=pinned(storage/'mass_store.json',LOCK)
    with np.load(head,allow_pickle=False)as f:
        for size in SIZES:
            H,_=source(banks,size,Extension().M)
            entry=inventory['models'][size]
            base=storage/entry['file']
            need(sha(base.read_bytes())==entry['sha256'],'parent')
            with np.load(base,allow_pickle=False)as z:W=z['selected']
            log=meta['params'][size]
            need(digest(W)==log['prior'] and np.array_equal(W[ROWS],f['restore_'+size]),'restore')
            for m in ARMS2:
                key='m'+str(m)
                W[ROWS]=f[key+'_'+size]
                rec=log['arms'][str(m)]
                new=codes(H,W)
                need(digest(W)==rec['matrix']and digest(new)==rec['codes'],'binary')
                need(np.array_equal(new,design(C,index,field,support,m))and np.array_equal(new,codesets.setdefault(key,new)),'read')
                act=(next_input@new.astype('i4')).argmax(1)
                need(np.array_equal(act,pred.setdefault(key,act)),'transfer')
                W[ROWS]=f['restore_'+size]
                need(digest(W)==log['prior'],'undo')
    for s in ('simple','reset','ewma','chart'):
        B,_,Z,sp=bank(data,s,storage/'intent_1B.npz')
        gr=groupids(B,sp,Z.argmax(1),'context')
        pred[s]=(apply(B,gr,index)@codesets['m1'].astype('i4')).argmax(1)
        terms[s]=sp
    seal=dict(part='test',source=sha((src/'slot_source.json').read_bytes()),n=len(data),
        input=sha((src/'utterances.json').read_bytes()),lock=pin,
        routes=dump(d,'routes.json',{k:v.tolist()for k,v in pred.items()}),terms=dump(d,'terms.json',terms),
        arms={k:sha(v.astype('u1').tobytes())for k,v in pred.items()})
    save(d,'slot_seal.json',seal)
