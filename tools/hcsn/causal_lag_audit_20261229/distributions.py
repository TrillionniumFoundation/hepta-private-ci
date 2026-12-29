"""Independent dense next-byte distributions and metamorphic checks on the original lazy scorer."""
import math
import sys
import numpy as np
from replica import LAG,sha,need
from scalar import ARMS,RATES,index_stream,scalar,prefix,slices,LAGS

FIELD='0a98d5b3635ac61b4b94c6c23cd8de3c0ddcbf846c94506be1d2e09ffc933b2e'
TRIAL='f9ea669e2df4ab53e51854b11f7cb2938d830fe32594b0bb7686498448bea67a'
MUTATE=(0,1,4,5,31,32,63,64,95,96,127,128,191,192,255,256,319)


def original():
    need(sha((LAG/'field.py').read_bytes())==FIELD and
         sha((LAG/'trial.py').read_bytes())==TRIAL,'primary script identities')
    sys.path.insert(0,str(LAG))
    import field
    need(field.ARMS==ARMS and field.LAGS==LAGS,'contract')
    return field


def scan(raw,suffix):
    """Count every match with an already observed follower, including overlaps."""
    count=np.zeros(256)
    i=raw.find(suffix)
    while 0<=i<len(raw)-len(suffix):
        count[raw[i+len(suffix)]]+=1
        i=raw.find(suffix,i+1)
    return count


def forecast(prior,past,gold,decoy,cumulative):
    # No target or future argument. Scan from scratch for each suffix, no sparse lookup.
    v=np.repeat(prior[:,None],4,axis=1)
    for n in range(1,min(5,len(past))+1):
        suffix=past[-n:]
        local=scan(past,suffix)
        good=scan(gold,suffix)
        bad=scan(decoy,suffix)
        scale=2**(n-5)
        rows=np.stack([local+scale*good,local+scale*bad,local,local+good])
        v*=RATES[n-1]
        v+=rows
        v/=rows.sum(axis=1)[:,None]+RATES[n-1]
    # Weight each component by its already observed product, using a common log shift.
    mixes=[]
    for j in (0,1):
        logs=-cumulative[:,[j,2]]
        weights=np.exp(logs-logs.max(axis=1,keepdims=True))
        weights/=weights.sum(axis=1,keepdims=True)
        mixes.append((weights[:,:,None]*v[:,[j,2]]).sum(axis=1))
    return np.stack([*mixes,v[:,2],v[:,3],prior,v[:,0],v[:,1]],axis=1)


def primary_scores(main,lex,tables,prefix_pair,raw):
    idx=lex.encode(raw[:-1])
    y=np.frombuffer(raw[1:],dtype=np.uint8)
    reference=tables[:,idx,y][:,None,:]
    evidence=main.evidence(prefix_pair,raw)
    loss,_=main.trajectory(reference,evidence[None,:])
    return idx,evidence,loss[:,0]


def check_full(lex,tables,windows,archived):
    main=original()
    full_table=np.asarray(tables)
    counters=dict(query_steps=0,full_distributions=0,coordinates=0,edited_targets=0,
                  max_mass_error=0.,max_direct_probability_error=0.,max_scalar_loss_error=0.,
                  max_lazy_loss_error=0.,max_alternative_loss_error=0.,max_archive_error=0.,
                  minimum_probability=1.,max_prefix_regret=0.)
    for book,(_,parts) in enumerate(windows):
        raw=parts[0][64:]
        gold,decoy=parts[0][:64],parts[-1][:64]
        pair=(main.Prefix(gold),main.Prefix(decoy))
        idx,ev,lazy=primary_scores(main,lex,full_table,pair,raw)
        keys=list(index_stream(lex.index,raw[:-1]))
        need(idx.tolist()==keys,'lexical change')
        cumulative=np.zeros((2,3))
        losses=[]
        for t in range(320):
            ctx=raw[:t+1]
            prior=full_table[:,keys[t]]
            dist=forecast(prior,ctx,gold,decoy,cumulative)
            counters['query_steps']+=1
            counters['full_distributions']+=14
            counters['coordinates']+=dist.size
            counters['minimum_probability']=min(counters['minimum_probability'],float(dist.min()))
            counters['max_mass_error']=max(counters['max_mass_error'],float(abs(dist.sum(2)-1).max()))
            for row,(p,unit) in enumerate(((pair[0],False),(pair[1],False),(None,False),(pair[0],True))):
                for side in (0,1):
                    check=main.predict(prior[side],ctx,p,unit=unit)
                    gap=float(abs(check-dist[side,(5,6,2,3)[row]]).max())
                    counters['max_direct_probability_error']=max(counters['max_direct_probability_error'],gap)
            y=raw[t+1]
            observed=-np.log(dist[:,:,y])
            losses.append(observed)
            counters['max_lazy_loss_error']=max(counters['max_lazy_loss_error'],
                                                 float(abs(observed-lazy[:,t]).max()))
            if t in MUTATE:
                # Replace both target and every later byte. Earlier scores must stay identical.
                alt=int(np.argmax(abs(dist[0,0]-dist[0,0,y])))
                need(alt!=y,'distinct target')
                changed=ctx+bytes([alt])+bytes(319-t)
                ni,ne,nl=primary_scores(main,lex,full_table,pair,changed)
                need(np.array_equal(ni[:t+1],idx[:t+1]) and np.array_equal(ne[:t],ev[:t])
                     and np.array_equal(ne[t,:,:,0],ev[t,:,:,0])
                     and np.array_equal(nl[:,:t],lazy[:,:t]),'future affected history')
                change=float(abs(-np.log(dist[:,:,alt])-nl[:,t]).max())
                counters['max_alternative_loss_error']=max(counters['max_alternative_loss_error'],change)
                counters['edited_targets']+=1
            # Current answer enters only after the preceding full predictions.
            cumulative+=observed[:,[5,6,2]]
        full=np.stack(losses,axis=1)
        csum=np.cumsum(full,axis=1)
        regret=csum[:,:,:2]-np.minimum(csum[:,:,5:],csum[:,:,2,None])
        counters['max_prefix_regret']=max(counters['max_prefix_regret'],float(regret.max()))
        for side in (0,1):
            independent=scalar(lex.index,tables[side],raw,prefix(gold),prefix(decoy))
            counters['max_scalar_loss_error']=max(counters['max_scalar_loss_error'],
                                                   float(abs(independent-full[side]).max()))
            counters['max_archive_error']=max(counters['max_archive_error'],
                           float(abs(np.array(slices(full[side]))-archived[book,side,0]).max()))
    need(counters['max_mass_error']<1e-12 and counters['minimum_probability']>0,
         'normalization')
    need(counters['max_direct_probability_error']<1e-13 and
         counters['max_prefix_regret']<=math.log(2)+1e-11,'distribution discrepancy')
    need(max(counters[k] for k in ('max_scalar_loss_error','max_lazy_loss_error',
             'max_alternative_loss_error','max_archive_error'))<1e-10,'score discrepancy')
    return counters
