"""Full 768-wide readout retraction under frozen, balanced owner mass."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import sys
import json
from bridge import SOURCE_PINS
from local_owner import need, Q, digest
from native_replay import read,module

D=Path(__file__).resolve().parent


def run(root,teacher,full_episodes=False,checkpoint=None):
    for k,v in SOURCE_PINS.items():need(sha256((teacher/k).read_bytes()).hexdigest()==v,k)
    read(root,'action_edit/cell_head_identity.py')
    identity=module('identity',root/'action_edit/cell_head_identity.py')
    sys.path.insert(0,str(teacher.resolve()))
    import traces
    rows,_=traces.records(['train'])
    import learner as le
    np=le.np
    profiles=json.loads((teacher/'manifest.json').read_text())['ids']
    bridge=json.loads((D/'BRIDGE.json').read_text())['domains']
    out={}
    for dm,splits in profiles.items():
        d=le.Sets(dm,rows,splits['train'])
        ids=d.train('gs')
        metadata=bridge[dm]['source']
        lam=metadata['lambda_sum']
        n=len(d.acts)
        x,y,w=d.batch(ids)
        G,H=le.mass(x,y,w)
        W=le.direct(G,H,lam)
        def q(a):return np.rint(a*Q).astype(np.int64)
        need(sha256(q(W).astype('<i8').tobytes()).hexdigest()==metadata['weight_commitment'],'base')
        Xq=(x*Q).rint().astype(np.int64)
        encoder=digest(metadata['profile'])
        def tag(a):
            head=dict(cell_id='cell:tau-observed-'+dm,input_width=768,action_width=n,
                      weights_q24=a.T.reshape(-1).tolist()+[0]*1536,bias_q24=[0]*(n+2),
                      abstain_threshold_q24=0)
            return identity.canonical_cell_head_digest_v1(head,encoder,1)
        def predict(a):
            need(768*int(abs(a).max())*int(abs(Xq.data).max())<2**63,'i64')
            v=Xq@a
            r=np.sign(v)*(abs(v)//Q)
            need(int(abs(r).max())<=8*Q,'logit range')
            return r.argmax(1)
        need(tag(q(W))==bridge[dm]['head'],'base digest')
        base=predict(q(W))
        keys=[d.keys[i] for i in ids]
        counts=Counter(keys)
        per=Counter(k[:2] for k in counts)
        owners=splits['train']
        need(len(per)==2*len(owners) and min(per.values())>1,'teacher support')
        results={}
        def trial(kind,idx,drop,adjust):
            r=results.setdefault(kind,Counter())
            r['trials']+=1
            keep=np.full(len(w),True)
            keep[drop]=False
            r['removed_rows']+=len(drop)
            # Only changed owner-local rows contribute to this update.
            delta=adjust-w[idx]
            U,V=le.mass(x[idx],y[idx],delta)
            inc=le.direct(G+U,H+V,lam)
            del U,V
            # Reconstruct remaining rows, balancing the surviving episodes from scratch.
            f,labels,omega=d.batch(ids[keep])
            recovered=w.copy()
            recovered[idx]=adjust
            need(float(abs(omega-recovered[keep]).max())<1e-10,'weight algebra')
            A,B=le.mass(f,labels,omega)
            ref=le.direct(A,B,lam)
            del A,B,f,labels,omega
            r['max_abs_coefficient_error']=max(r['max_abs_coefficient_error'],float(abs(inc-ref).max()))
            qa,qb=q(inc),q(ref)
            taga,tagb=tag(qa),tag(qb)
            r['q24_coefficients_different']+=int((qa!=qb).sum())
            r['q24_head_matches']+=int(taga==tagb)
            expected=predict(qb)
            r['surviving_rows']+=int(keep.sum())
            r['surviving_action_changes_from_base']+=int((expected[keep]!=base[keep]).sum())
            r['incremental_decision_mismatches']+=int((expected[keep]!=predict(qa)[keep]).sum())
            if kind!='profile':
                P,R=le.mass(x[drop],y[drop],w[drop])
                naive=q(le.direct(G-P,H-R,lam))
                r['naive_head_mismatches']+=int(tag(naive)!=tagb)
                r['naive_decision_mismatches']+=int((expected[keep]!=predict(naive)[keep]).sum())
            return digest([kind,len(drop),taga,tagb])
        log=sha256()
        # Optional local checkpoint for interruption recovery. These short-lived
        # files contain case counters and output digests only.
        state=None if checkpoint is None else checkpoint/(dm+'.json')
        seen={}
        binding=digest([sha256(Path(__file__).read_bytes()).hexdigest(),bridge[dm]['head'],len(keys)])
        if state and state.exists():
            saved=json.loads(state.read_bytes())
            need(saved['binding']==binding,'checkpoint binding')
            seen=saved['seen']
            results['episode']=Counter(saved['results'])
        number=0
        for owner in owners:
            ix=np.array([i for i,k in enumerate(keys) if k[0]==owner])
            if not full_episodes:
                log.update(bytes.fromhex(trial('profile',ix,ix,np.zeros(len(ix)))))
            episodes=sorted(k for k,z in counts.items() if k[0]==owner and (z>1 or full_episodes))
            need(len(episodes),'partial support')
            for ep in (episodes if full_episodes else episodes[:1]):
                group=np.array([i for i in ix if keys[i][:2]==ep[:2]])
                single=np.array([i for i in group if keys[i]==ep])
                times=per[ep[:2]]
                upd=w[group]*(times/(times-1))
                upd[np.isin(group,single)]=0
                number+=1
                key=str(number)
                if key not in seen:
                    seen[key]=trial('episode',group,single,upd)
                    if state and (number%8==0 or number==len(counts)):
                        temp=state.with_suffix('.tmp')
                        temp.write_text(json.dumps(dict(binding=binding,seen=seen,results=results['episode'])))
                        temp.replace(state)
                log.update(bytes.fromhex(seen[key]))
                if not full_episodes:
                    # Retaining exactly one action conserves the episode's original mass.
                    upd=np.zeros(len(single))
                    upd[0]=w[single].sum()
                    log.update(bytes.fromhex(trial('suffix',single,single[1:],upd)))
        if full_episodes:
            need(number==len(counts)==len(seen)==results['episode']['trials'],'case count')
        out[dm]=dict(profile_count=len(owners),training_rows=len(ids),base_head=tag(q(W)),
                     evidence_sha256=log.hexdigest(),cases=results)
    return out


if __name__=='__main__':
    each='--all-episodes' in sys.argv[3:]
    p=D/('WITHDRAW_ALL_PLAN.json' if each else 'WITHDRAW_GS_PLAN.json')
    checkpoint=None
    if '--checkpoint' in sys.argv[3:]:
        need(each,'checkpoint is for exhaustive episode testing')
        checkpoint=Path(sys.argv[sys.argv.index('--checkpoint')+1])
        checkpoint.mkdir(mode=0o700,exist_ok=True)
    print(json.dumps(dict(domains=run(Path(sys.argv[1]),Path(sys.argv[2]),each,checkpoint),
                          plan_sha256=sha256(p.read_bytes()).hexdigest(),
                          scope='synthetic training only, no extra Rust invocation'),indent=2,sort_keys=True))
