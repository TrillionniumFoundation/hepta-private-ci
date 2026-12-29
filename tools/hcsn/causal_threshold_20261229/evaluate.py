"""Evaluate stable proposals, invariant abstentions, and uncertainty at a decision boundary."""
import argparse
import json
from pathlib import Path

import numpy as np

from capture import HERE,SIZES,PIN,CTRL,history,weights,digest,pick,check,sha
from guard import GAP,Q,NO,UNSURE,nominal,certify,certify_activation,activation_box,score_box,trunc,nearest_even_bound,fixed_head_bound

SCORE=(0,1,22,64,3356,16778)
ACTIVATION=(0,1,11,64,3356,16778)


def independent_extremes(lo,hi):
    # Favor or oppose one candidate using both the eligibility and ACT endpoints.
    for i in range(4):
        use=np.tile(np.arange(4)==i,2)
        yield np.where(use,hi,lo)
        yield np.where(use,lo,hi)


def rays(w):
    # Shared activation perturbations. Eligibility, action, and pairwise-contrast directions.
    differences=[w[4+i]-w[4+j] for i in range(4) for j in range(i)]
    vectors=np.sign(np.vstack((w,differences)))
    return np.vstack((vectors,-vectors))


def summarize(base,certificate,actual,*,exact):
    flips=actual!=base
    changed=flips.any(axis=0)
    uncertain=certificate==UNSURE
    check(not np.any(changed&~uncertain),'unsound certificate')
    check(np.array_equal(certificate[~uncertain],base[~uncertain]),'nominal outside confidence')
    if exact:
        check(np.array_equal(changed,uncertain),'missing box witness')
    proposals=base<NO
    switches=(actual<NO)&proposals&flips
    dropped=(actual==NO)&proposals
    return dict(certified_proposals=int((certificate<NO).sum()),
                invariant_abstentions=int((certificate==NO).sum()),
                uncertain=int(uncertain.sum()),extra_abstentions=int((uncertain&proposals).sum()),
                witnessed_proposal_changes=int((changed&proposals).sum()),
                witnessed_changes=int(changed.sum()),candidate_switch=int(switches.any(0).sum()),
                pick_to_abstain=int(dropped.any(0).sum()),abstain_to_pick=int((changed&~proposals).sum()),
                unresolved=int((uncertain&~changed).sum()))


def study_score(words,mask,verify,budgets=SCORE):
    base=nominal(words,mask,verify)
    out={}
    for e in budgets:
        lo,hi=score_box(words,e)
        cert=certify(lo,hi,mask,verify)
        actual=np.stack([nominal(w,mask,verify) for w in independent_extremes(lo,hi)])
        out[e]=summarize(base,cert,actual,exact=True)
    return out


def study_activation(acc,mask,verify,w):
    base=nominal(trunc(acc),mask,verify)
    response=rays(w)@w.T
    out={}
    for e in ACTIVATION:
        lo,hi,_=activation_box(acc,w,e)
        row_only=certify(lo,hi,mask,verify)
        refined=certify_activation(acc,w,mask,verify,e)
        check(not np.any((row_only!=UNSURE)&(refined!=row_only)),'lost simple certificate')
        actual=np.stack([nominal(trunc(acc+offset*e),mask,verify) for offset in response])
        out[e]=summarize(base,refined,actual,exact=False)
        out[e]['box_only_uncertain']=int((row_only==UNSURE).sum())
        out[e]['box_only_extra_abstentions']=int(((row_only==UNSURE)&(base<NO)).sum())
    return out



def first_uncertain(acc,mask,verify,w,*,mode):
    # Post-hoc binary search over the prespecified integer envelope.
    words=trunc(acc)
    hidden=mode=='activation'
    limit=max(ACTIVATION if hidden else SCORE)
    def unstable(e):
        if hidden:
            c=certify_activation(acc,w,mask,verify,e)
        else:
            c=certify(*score_box(words,e),mask,verify)
        return c==UNSURE
    if not unstable(limit).any():
        return dict(all_stable_through=limit)
    lower,upper=0,limit
    while upper-lower>1:
        mid=(lower+upper)//2
        if unstable(mid).any():
            upper=mid
        else:
            lower=mid
    check(not unstable(lower).any() and unstable(upper).any(),'radius')
    if hidden:
        candidates=[trunc(acc+shift*upper) for shift in rays(w)@w.T]
    else:
        candidates=list(independent_extremes(*score_box(words,upper)))
    base=nominal(words,mask,verify)
    record=dict(all_stable_through=lower,first_uncertain=upper,
                uncertain_frames=int(unstable(upper).sum()),witness=None)
    for d,perturbed in enumerate(candidates):
        new=nominal(perturbed,mask,verify)
        indices=np.flatnonzero(new!=base)
        if len(indices):
            idx=int(indices[0])
            check(unstable(upper)[idx],'witness contradiction')
            record['witness']=dict(frame=idx,direction=d,mask=mask[idx].tolist(),
                    original=words[idx].tolist(),perturbed=perturbed[idx].tolist(),
                    before=int(base[idx]),after=int(new[idx]))
            break
    if not hidden:
        check(record['witness'] is not None,'independent witness')
    return record

def one(size,src):
    pack=src/(size+'.npz')
    model=weights(size)
    c,old,scores=history(size)
    head=np.rint(model.head[16:24,:-1].astype(float)*Q).astype('i8')
    with np.load(pack,allow_pickle=False) as a:
        acc,mask,original,f32=[a[k] for k in ('acc','mask','original','f32')]
        meta=json.loads(str(a['metadata']))
        l1=a['hidden_l1']
        weighted=a['weighted_l1']
    check(meta['profile']==size and meta['historical_terminal']==c['terminal_sha256'] and
          meta['weight_sha256']==digest(model.head)==c['model_head_sha256'] and
          meta['max_hidden_word']+max(ACTIVATION)<=8*Q and
          meta['readout']['checked_scores']==772*28 and meta['readout']['calls']==772 and
          acc.shape==f32.shape==(772,8) and f32.dtype==np.float32 and
          l1.shape==(772,) and (l1<=meta['max_hidden_word']*head.shape[1]).all(),
          'activation domain')
    check(np.array_equal(pick(f32[:,4:],mask),original),'reported F32 mask-only decisions')
    check(np.array_equal(mask[260:],old[:,:,16:20].reshape(-1,4).astype(bool)) and
          np.array_equal(f32[260:],scores[:,:,4:6].reshape(-1,8)),'archived simulation')
    from capture import data
    x=data()
    check(np.array_equal(mask[:260],x.transpose(1,0,2).reshape(-1,32)[:,16:20].astype(bool)),
          'historical masks')
    result={'source':meta,'fixture_sha256':sha(pack.read_bytes()),
            'readout_l1':(np.abs(head).sum(1)/Q).tolist()}
    for name,sl,verify in [('historical',slice(0,260),True),('archived_synthetic',slice(260,None),False)]:
        score=f32[sl]
        m=mask[sl]
        raw=acc[sl]
        words=trunc(raw)
        base=nominal(words,m,verify)
        active=m & (score[:,:4]>0) if verify else m
        float_pick=pick(score[:,4:],active)
        if verify:
            check(base.tolist()==c['prefix_predictions']+c['final_predictions'],'baseline history')
        else:
            check(np.array_equal(float_pick,original[sl]),'baseline synthetic')
        differences=abs(words/Q-score)
        direct=study_score(words,m,verify)
        hidden=study_activation(raw,m,verify,head)
        # Additional exploratory propagation. Floating arithmetic is compared empirically.
        err=nearest_even_bound(l1[sl],head)
        cert=certify(words-err,words+err,m,verify)
        check((cert[cert!=UNSURE]==base[cert!=UNSURE]).all(),'rounding containment')
        rounding=dict(minimum_word_envelope=int(err.min()),maximum_word_envelope=int(err.max()),
                      uncertified=int((cert==UNSURE).sum()),
                      extra_abstentions=int(((cert==UNSURE)&(base<NO)).sum()),
                      f32_observed_outside=int((differences*Q>err).sum()))
        fine=fixed_head_bound(l1[sl],weighted[sl],model.head[16:24])
        tighter=certify(words-fine,words+fine,m,verify)
        check((tighter[cert!=UNSURE]==cert[cert!=UNSURE]).all(),'fixed-head stability')
        rounding['fixed_head']=dict(minimum_word_envelope=int(fine.min()),
                      maximum_word_envelope=int(fine.max()),uncertified=int((tighter==UNSURE).sum()),
                      extra_abstentions=int(((tighter==UNSURE)&(base<NO)).sum()),
                      f32_observed_outside=int((differences*Q>fine).sum()))
        rounding['coarse_uncertainties']=[dict(frame=int(i),base=int(base[i]),
             coarse=err[i].tolist(),tight=fine[i].tolist(),tight_verdict=int(tighter[i]))
             for i in np.flatnonzero(cert==UNSURE)]
        result[name]=dict(exploratory_rounding=rounding,frames=len(m),proposals=int((base<NO).sum()),apply_verify=verify,
               raw_f32_decision_changes=int((float_pick!=base).sum()),
               availability_only_f32_changes=int((original[sl]!=base).sum()),
               f32_to_q24_max=float(differences.max()),
               verify_sign_disagreements=int(((words[:,:4]>0)!=(score[:,:4]>0)).sum()),
               nominal_sha256=digest(base),score_words=direct,activation_words=hidden,
               exploratory_boundary={kind:first_uncertain(raw,m,verify,head,mode=kind)
                                     for kind in ('activation','score')})
    return result


def synthetic():
    # These are fabricated decision inputs. They do not come from a checkpoint.
    rows=[]
    masks=[]
    for d in range(-8,9):
        for bits in range(16):
            present=[bool(bits&(1<<i)) for i in range(4)]
            for x in [[Q,Q,Q,Q,GAP+d,0,-1,-1],[Q,Q,Q,Q,2*Q+GAP+d,2*Q,-1,-1],
                      [d,Q,Q,Q,Q,-1,-1,-1],[Q,d,Q,Q,Q,2*Q,-1,-1]]:
                rows.append(x)
                masks.append(present)
    words=np.asarray(rows,dtype=np.int64)
    eligibility=np.asarray(masks)
    return dict(rows=len(rows),proposals=int((nominal(words,eligibility,True)<NO).sum()),
                score_words=study_score(words,eligibility,True))


def run(src):
    return dict(test='conditional action stability v1',authority='DENY_ALL',actions=0,
                gpu=False,retrospective=True,stem_release_sha256=PIN,control_reference_sha256=CTRL,margin_q24=GAP,activation_directions=28,
                inputs={p:sha((HERE/p).read_bytes()) for p in
                     ['PLAN_ZH.md','capture.py','guard.py','evaluate.py']},
                models={s:one(s,src) for s in SIZES},new_synthetic_scores=synthetic())


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('src',type=Path)
    print(json.dumps(run(ap.parse_args().src),sort_keys=True,indent=2,allow_nan=False))
