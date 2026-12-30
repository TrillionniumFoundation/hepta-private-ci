"""Three explicit phases. The editing branch reads dev only. No model-writing routine in the new split."""
from projection import *
def digest(x):return sha(pack(x))
def blob(x):
    return dict(sha256=digest(x),zlib=base64.b64encode(zlib.compress(pack(x),9)).decode())
def unpack(v):
    raw=zlib.decompress(base64.b64decode(v['zlib'],validate=True))
    assert sha(raw)==v['sha256']
    return json.loads(raw)
def cohort(z,logits,y,dev=None):
    group=defaultdict(set)
    for (a,w,h),val in zip(z,y):group[a,w].add(int(val))
    slices=dict(all=np.arange(len(z)),mixed=np.array([i for i,(a,w,h) in enumerate(z) if len(group[a,w])==2],int))
    if dev is not None:
        known=set(dev)
        old={(a,w) for a,w,h in dev}
        paths={h for a,w,h in dev}
        slices.update(unseen_joint=np.array([i for i,x in enumerate(z) if x not in known],int),
               unseen_events=np.array([i for i,x in enumerate(z) if x[2] not in paths],int),
               unseen_struct=np.array([i for i,x in enumerate(z) if x[:2] not in old],int))
    out={}
    for name,idx in slices.items():
        q=y[idx]
        before=logits['parent'][idx]>0
        stats={}
        for key,v in logits.items():
            after=np.where(v[idx]!=0,v[idx]>0,before)
            g,b=int(sum((q>0)&after)),int(sum((q<0)&after))
            stats[key]=dict(correct=g,wrong=b,utility=g-4*b,added=int(sum(after&~before&(q>0))),
                  lost=int(sum(~after&before&(q>0))),stopped=int(sum(~after&before&(q<0))),
                  reopened=int(sum(after&~before&(q<0))),missed=int(sum(~after&(q>0))),blocked=int(sum(~after&(q<0))))
        out[name]=dict(n=len(q),by_mode=stats)
    return out
def collisions(z,y,pulse):
    report={}
    for name,x in pulse.items():
        keys=defaultdict(Counter)
        for i,(a,w,h) in enumerate(z):
            code=q(x[i]).tobytes() if name!='parent' else None
            keys[a,code][int(y[i])]+=1
        report[name]=dict(keys=len(keys),mixed=sum(len(c)==2 for c in keys.values()),
           minimal=sum(min(c[-1],c[1]) for c in keys.values()),
           protected_loss=sum(c[-1] if S.source(a%16,a//16) else c[1] for (a,_),c in keys.items() if len(c)==2))
    return report
def manifest():
    pins=js(D/'LOCK.json')
    for f,h in pins.items():assert sha((D/f).read_bytes())==h
    return digest(pins)
def fit_dev(root):
    code=manifest()
    z,rows,signs,pulse,direct,stats=prepare(root,'dev')
    y=feedback(root,'dev',rows)
    bank,journal,changes=fit(z,signs,pulse,y)
    logits,verification=evaluate(z,signs,pulse,direct,bank)
    grades=cohort(z,logits,y)
    for name,item in grades['all']['by_mode'].items():
        assert item['lost']==item['reopened']==0 and item['stopped']+item['added']==changes[name]['gained']
    rollback=replay(bank,journal,z,y,signs,pulse)
    receipt=dict(code=code,source='dev',stats=stats,observed=sha(y.astype('i1').tobytes()),
              changes=changes,checks=verification,grades=grades,undo=rollback,information=collisions(z,y,pulse),
              weights=digest(bank),transactions=digest(journal))
    write(D/'FIELD.json',blob(bank))
    write(D/'RECEIPTS.json',blob(journal))
    write(D/'DEV.json',receipt)
    print('frozen',digest(receipt),digest(bank))
def freeze_new(root,review):
    code=manifest()
    old=js(D/'DEV.json')
    bank=unpack(js(D/'FIELD.json'))
    assert old['weights']==digest(bank) and code==old['code']
    z,rows,signs,pulse,direct,stats=prepare(root,'new')
    logits,checks=evaluate(z,signs,pulse,direct,bank)
    receipt=dict(source='new',development=digest(old),weights=old['weights'],stats=stats,checks=checks)
    if not review:
        write(D/'BLIND.json',receipt)
        print('predictions',digest(receipt))
        return
    assert js(D/'BLIND.json')==receipt
    y=feedback(root,'new',rows)
    known=public(root,'dev')[0]
    report=dict(seal=digest(receipt),grades=cohort(z,logits,y,known),information=collisions(z,y,pulse))
    # Only the public old witness address is examined, never offered to the editor.
    subset=np.array([i for i,v in enumerate(z) if v[0]==1483],int)
    if len(subset):
        report['old_witness_1483']=collisions([z[i] for i in subset],y[subset],{k:x[subset] for k,x in pulse.items()})
        report['witness_n']=len(subset)
    write(D/'TRANSFER.json',report)
    print('transfer',digest(report))
if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:raise ValueError('choose dev, blind or score and use assertions')
    root=Path(sys.argv[2]).resolve()
    op=sys.argv[1]
    if op=='dev':fit_dev(root)
    elif op in ('blind','score'):freeze_new(root,op=='score')
    else:raise ValueError('unsupported split')
