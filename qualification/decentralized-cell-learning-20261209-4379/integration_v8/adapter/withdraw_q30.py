"""Counter the FP cancellation case by defining a distinct integer aggregate contract."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys
from bridge import SOURCE_PINS
from local_owner import Q,need,digest
from native_replay import module,read

D=Path(__file__).resolve().parent
EXTRA={'federated.py':'c8a14d0b291b2a2749e328e9fdeb7d7507c8a1dc03b8827fb6f8310e403566c3',
       'smallio.py':'7e6507c3b6e44490862547042d2906f15f96d09e96ef2d0b00b500afa26953e6'}


def calculate(root,teacher):
    need(__debug__,'packet assertions')
    read(root,'action_edit/cell_head_identity.py')
    identity=module('identity',root/'action_edit/cell_head_identity.py')
    for file,h in {**SOURCE_PINS,**EXTRA}.items():
        need(sha256((teacher/file).read_bytes()).hexdigest()==h,file)
    sys.path.insert(0,str(teacher.resolve()))
    import federated as fe
    np=fe.np
    rows,_=fe.records(['train'])
    users=json.loads((teacher/'manifest.json').read_text())['ids']
    old=json.loads((D/'BRIDGE.json').read_text())['domains']
    ref=json.loads((teacher/'federated.json').read_text())
    out={}
    for dm,grp in users.items():
        d=fe.Sets(dm,rows,grp['train'])
        ids=d.train('gs')
        profiles=grp['train']
        actions=len(d.acts)
        width=768
        length=width*(width+1)//2+width*actions
        scale=1<<30
        enc=digest(old[dm]['source']['profile'])
        ridge=old[dm]['source']['lambda_sum']
        need(ref[dm]['P']==30 and ref[dm]['vector_len']==length,'packet definition')
        digestvec=lambda x:sha256(x.astype('<i8',copy=False).tobytes()).hexdigest()

        def fit(z):
            G,H=fe.unpack(z/scale,width,actions)
            W=fe.direct(G,H,ridge)
            q=np.rint(W*Q).astype(np.int64)
            head=dict(cell_id='cell:tau-observed-'+dm,input_width=width,action_width=actions,
                      weights_q24=q.T.reshape(-1).tolist()+[0]*(2*width),bias_q24=[0]*(actions+2),
                      abstain_threshold_q24=0)
            tag=identity.canonical_cell_head_digest_v1(head,enc,1)
            return tag,q

        def packet(order):
            x=fe.worker((*d.batch(np.asarray(order)),30))
            return fe.decode(x[0],length)

        def independent(order):
            # Cold profile from the filtered source stream, no archived aggregate.
            need(order==sorted(set(order)) and len(order)>0,'source order')
            ep=[d.keys[i] for i in order]
            need(len(set(k[:2] for k in ep))==2 and len(set(k[0] for k in ep))==1,'teacher support')
            sizes=Counter(ep)
            per=Counter(k[:2] for k in sizes)
            w=np.array([1/(sizes[k]*per[k[:2]]) for k in ep])
            w=w*(100/w.sum())
            X=d.X[order]
            Y=d.Y[order]
            G=(X.T@X.multiply(w[:,None])).toarray()
            H=X.T@(w[:,None]*Y)
            raw=np.concatenate((G[np.triu_indices(width)],H.reshape(-1)))
            need(float(abs(raw).max())*scale<2**61,'owner bounds')
            return np.rint(raw*scale).astype(np.int64)

        aggregate=np.zeros(length,dtype=np.int64)
        original={}
        sparse={}
        bound=0
        def sparsevec(z):
            ii=np.flatnonzero(z)
            return ii.astype(np.int32),z[ii]
        def cold(skip,extra=None):
            z=np.zeros(length,dtype=np.int64)
            for key in reversed(profiles):
                if key==skip:
                    if extra is not None:z+=extra
                else:
                    ii,v=sparse[key]
                    z[ii]+=v
            return z
        for p in profiles:
            ordered=[int(i) for i in ids if d.keys[i][0]==p]
            rescanned=[i for i,row in enumerate(d.rows)
                       if row[0]=='train' and row[2][0]==p and row[2][-1]<4]
            need(ordered==rescanned,'order')
            original[p]=ordered
            a=packet(ordered)
            b=independent(rescanned)
            need(np.array_equal(a,b),'baseline local')
            bound+=int(abs(a).max())
            need(bound<2**53,'no i64 overflow and exact dyadic conversion')
            aggregate+=a
            sparse[p]=sparsevec(b)
        need(np.array_equal(aggregate,cold(None)) and digestvec(aggregate)==ref[dm]['agg_sha'],
             'baseline aggregate')
        head,q=fit(aggregate)
        need(head!=old[dm]['head'],'distinct reference')
        log=sha256()
        stats={}
        max_bound=0
        for p in profiles:
            stream=original[p]
            contribution=packet(stream)
            outside=aggregate-contribution
            counts=Counter(d.keys[i] for i in stream)
            suffix=next(k for k in sorted(counts) if counts[k]>1)
            tests=[('profile',None),('suffix',suffix)]+[('episode',k) for k in sorted(counts)]
            for kind,ep in tests:
                trial=stats.setdefault(kind,Counter())
                trial['trials']+=1
                if ep is None:
                    after=outside
                    fresh=cold(p)
                    b=bound
                else:
                    selected=[i for i in stream if d.keys[i]==ep]
                    drop=set(selected[1:] if kind=='suffix' else selected)
                    active=[i for i in stream if i not in drop]
                    # Rebuild changed owner from scratch by an independent row predicate.
                    scan=[i for i,r in enumerate(d.rows)
                          if r[0]=='train' and r[2][0]==p and r[2][-1]<4 and
                          (r[2]!=ep or (kind=='suffix' and r[3]==0))]
                    need(active==scan,'case selection')
                    replacement=packet(active)
                    recomputed=independent(scan)
                    need(np.array_equal(replacement,recomputed),'cold local mismatch')
                    b=bound+int(abs(replacement).max())
                    need(b<2**53,'replace bounds')
                    after=outside+replacement
                    fresh=cold(p,recomputed)
                max_bound=max(max_bound,b)
                need(np.array_equal(after,fresh),'aggregate mismatch')
                trial['q30_aggregate_matches']+=1
                h1,q1=fit(after)
                h2,q2=fit(fresh)
                need(h1==h2 and np.array_equal(q1,q2),'different Q24 after refit')
                trial['q24_head_matches']+=1
                trial['changed_heads']+=int(h1!=head)
                log.update(bytes.fromhex(digest([kind,digestvec(after),h1])))
        need(stats['episode']['trials']==ref[dm]['trials'],'all episodes')
        out[dm]=dict(cases=stats,base_head=head,base_aggregate=digestvec(aggregate),
                     old_float_head=old[dm]['head'],max_absolute_accumulation_bound=max_bound,
                     evidence_sha256=log.hexdigest(),baseline_cold_profiles=len(sparse))
    return out


if __name__=='__main__':
    print(json.dumps(dict(domains=calculate(Path(sys.argv[1]),Path(sys.argv[2])),
                          plan_sha256=sha256((D/'WITHDRAW_Q30_PLAN.json').read_bytes()).hexdigest(),
                          scope='independent Q30 profiles with immutable unaffected cold profile cache',
                          arithmetic='owner RNE Q30, i64 sums, same scipy solver, RNE Q24'),
                     sort_keys=True,indent=2))
