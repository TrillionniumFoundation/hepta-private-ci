"""Independent aggregate scorer. Reads only the two caller-supplied array dictionaries."""
from fractions import Fraction
from math import comb
import numpy as np

CORE=('audio','vision','seed','edited','shuffled','ordinary','duration')
CAMERA=('vision','seed','edited','shuffled','ordinary')
FIELDS=('text','png','video','wave1','wave2','wave3')

def _need(x,message):
    if not bool(x):raise ValueError(message)

def _check(d,fold):
    for k in ('meta','names','pred','valid','permutation','emitted'):
        _need(k in d and isinstance(d[k],np.ndarray) and not np.ma.isMaskedArray(d[k]),'missing or masked '+k)
    q=d['meta']
    _need(q.dtype==np.dtype('int32') and q.ndim==2 and q.shape[1]==3 and len(q)>0,'meta')
    n=len(q)
    names=d['names']
    _need(names.ndim==1 and names.dtype.kind=='U','names type')
    cols=names.tolist()
    _need(len(cols)==len(set(cols))and all(k.strip()for k in cols)and set(CORE)<=set(cols),'names')
    p=d['pred'];v=d['valid'];j=d['permutation'];e=d['emitted']
    _need(p.dtype==np.dtype('int8')and p.shape==(n,len(cols)),'pred shape or type')
    _need(v.dtype==np.dtype('bool')and v.shape==(n,2),'valid')
    _need(j.dtype==np.dtype('int64')and j.shape==(n,),'permutation')
    _need(e.dtype==np.dtype('int8')and e.shape==(4,6),'emitted')
    _need((q[:,0]>=0).all()and (q[:,0]%5==fold).all(),'speaker split')
    _need(np.all((q[:,1]==0)|(q[:,1]==1)),'mode')
    for a,k in [(q[:,2],'truth'),(p,'prediction'),(e,'emission')]:
        _need(a.min()>=-1 and a.max()<=3,'invalid '+k)
    _need(not np.any(v[:,1]&~v[:,0]),'paired video without valid audio')
    _need(np.all(p[~v[:,0]]==-1),'prediction on invalid audio')
    _need(np.all(p[~v[:,1]][:,[cols.index(k)for k in CAMERA]]==-1),'prediction on invalid video')
    # Independent of np.roll. Enumerate recipients in ascending absolute row order.
    recipients=[i for i in range(n)if v[i,1]]
    m=len(recipients)
    donor=list(range(n))
    for rank,i in enumerate(recipients):donor[i]=recipients[(rank-m//2)%m]
    _need(j.tolist()==donor,'pairing or roll direction')
    hh=q[:,0];modes=q[:,1]
    speakers=set(map(int,hh))
    cells=[int(np.count_nonzero((hh==u)&(modes==t)))for u in speakers for t in (0,1)]
    moved=j!=np.arange(n)
    top=dict(rows=n,speakers=len(speakers),valid_audio=int(v[:,0].sum()),valid_video=m,
             video_without_audio=int((v[:,1]&~v[:,0]).sum()),unknown_truth=int((q[:,2]<0).sum()),
             min_rows_per_speaker_mode=min(cells),max_rows_per_speaker_mode=max(cells),
             all_speaker_modes_50=all(c==50 for c in cells),shift=m//2,moved=int(moved.sum()),
             moved_same_speaker=int(np.count_nonzero(moved&(hh==hh[j]))),
             moved_same_mode=int(np.count_nonzero(moved&(modes==modes[j]))),
             invalid_video_fixed=int((~v[:,1]).sum()),permutation_verified=True,
             nontrivial_roll=bool(m>=2),camera_pred_all_within_valid=True,audio_pred_all_within_valid=True)
    return [(int(s),int(mode),int(y),bool(av[0]),bool(av[1]),dict(zip(cols,map(int,z))))
            for (s,mode,y),av,z in zip(q,v,p)],top,cols

def _ratio(q):
    return dict(value=float(q),numerator=q.numerator,denominator=q.denominator)

def _sign(pos,neg,tie):
    n=pos+neg
    small=sum(comb(n,k)for k in range(min(pos,neg)+1))
    p=min(Fraction(1),Fraction(2*small,2**n))
    return dict(wins=pos,losses=neg,ties=tie,non_ties=n,two_sided=_ratio(p),
                p=float(p),below_005=p<Fraction(1,20),no_improvement=neg+tie)

def _mean(group_values):
    return sum(group_values,Fraction(0))/len(group_values)

def _scores(rows,cols,emitted):
    n=len(rows)
    if n==0:return dict(n=0,defined=False)
    counts={}
    for s,*_ in rows:counts[s]=counts.get(s,0)+1
    y=[r[2]for r in rows]
    heads={};correct={};by={};macro={}
    for k in cols:
        pred=[r[5][k]for r in rows]
        ok=[a>=0 and a==b for a,b in zip(y,pred)]
        correct[k]=ok
        h=dict.fromkeys(counts,0)
        for r,good in zip(rows,ok):h[r[0]]+=int(good)
        by[k]=h
        macro[k]=_mean([Fraction(h[s],counts[s])for s in counts])
        good=sum(ok);refused=pred.count(-1)
        heads[k]=dict(correct=good,wrong=n-good,refused=refused,answered=n-refused,
            answered_wrong=n-good-refused,accuracy=good/n,speaker_accuracy=float(macro[k]),
            speaker_exact=_ratio(macro[k]))
    pairs={}
    for k in cols:
        if k=='edited':continue
        a=correct['edited'];b=correct[k]
        gain=sum(x and not z for x,z in zip(a,b))
        loss=sum(z and not x for x,z in zip(a,b))
        both=sum(x and z for x,z in zip(a,b))
        same=sum(r[5]['edited']==r[5][k]for r in rows)
        net=[by['edited'][s]-by[k][s]for s in counts]
        _need(sum(net)==gain-loss==sum(a)-sum(b),'paired accounting')
        speaker_diff=macro['edited']-macro[k]
        ties=net.count(0)
        pairs[k]=dict(gains=gain,losses=loss,net=gain-loss,both_correct=both,
            both_incorrect=n-both-gain-loss,unchanged_prediction=same,changed_prediction=n-same,
            unchanged_rightness=n-gain-loss,net_accuracy=(gain-loss)/n,strict_row_gain=gain>loss,
            speaker_delta=_ratio(speaker_diff),strict_speaker_gain=speaker_diff>0,
            speaker_sign=_sign(sum(q>0 for q in net),sum(q<0 for q in net),ties))
    scores=dict(n=n,defined=True,speakers=len(counts),known_truth=sum(a>=0 for a in y),
        unavailable_audio=sum(not r[3]for r in rows),unavailable_video=sum(not r[4]for r in rows),
        arms=heads,edited_vs=pairs)
    replay={}
    for left,right in [('edited','ordinary'),('audio','plain_audio')]:
        if right not in cols:continue
        mismatch=one_missing=both_missing=0
        for r in rows:
            s,t=r[5][left],r[5][right]
            mismatch+=int(s!=t)
            one_missing+=int((s<0)!=(t<0))
            both_missing+=int(s<0 and t<0)
        replay[left+'_vs_'+right]=dict(prediction_mismatch=mismatch,
            both_refused=both_missing,only_one_refused=one_missing,
            different_valid_predictions=mismatch-one_missing,all_predictions_equal=mismatch==0)
    scores['replay']=replay
    scores['delivery']=_delivery(rows,emitted)
    return scores

def _delivery(rows,emitted):
    # An emitted row is indexed ONLY by a successful prediction. No -1 indexing.
    n=len(rows)
    produced=semantic=read_good=fully=unanimous=wrong_consensus=failed_decode=0
    outputs=[0]*4;by_field=[0]*6;by_reader=[0]*3
    controls={'constant_blue':[0,0,0],'rotate_next':[0,0,0]}
    totals={}
    for s,m,y,av,vv,head in rows:
        subj=totals.setdefault(s,[0,0,0,0,0]);subj[0]+=1
        i=head['edited']
        if i<0:continue
        outputs[i]+=1;produced+=1
        known=(y>=0 and i==y);semantic+=int(known)
        values=emitted[i]
        failed_decode+=int(-1 in values)
        same=len(set(values))==1 and values[0]>=0
        unanimous+=int(same)
        right=[z==i for z in values]
        read_good+=int(all(right))
        fully+=int(known and all(right));subj[1]+=int(known and all(right))
        wrong_consensus+=int(same and not(known and all(right)))
        for k,v in enumerate(right):by_field[k]+=int(v)
        for j in range(3):
            ok=int(known and all(right[:3])and right[3+j]);by_reader[j]+=ok;subj[2+j]+=ok
        # Counterfactual only: substitute an already scored class row, not a real new rendering.
        for name,fake in [('constant_blue',0),('rotate_next',(i+1)%4)]:
            mis=emitted[fake]
            controls[name][0]+=int(fake==i)
            controls[name][1]+=int(all(z==i for z in mis))
            controls[name][2]+=int(known and all(z==i for z in mis))
    sx=[_mean([Fraction(v[k],v[0])for v in totals.values()])for k in (1,2,3,4)]
    return dict(denominator=n,edited_recognized=semantic,emitted_rows=produced,not_emitted=n-produced,
        prediction_histogram_0123=outputs,all_six_match_prediction=read_good,
        matching_reads_per_output=dict(zip(FIELDS,by_field)),
        any_read_failure=failed_decode,unanimous_reads=unanimous,
        unanimous_but_not_full_success=wrong_consensus,strict_success=fully,strict_accuracy=fully/n,
        strict_per_audio_reader=by_reader,strict_speaker_accuracy=float(sx[0]),
        speaker_accuracy_per_audio_reader=[float(a)for a in sx[1:]],
        substitution_only={k:dict(same_class=v[0],six_read_as_prediction=v[1],end_to_end_apparent=v[2])
                           for k,v in controls.items()})

def _section(rows,columns,e):
    return dict(all=_scores(rows,columns,e),
        p=_scores([r for r in rows if r[1]==0],columns,e),
        l=_scores([r for r in rows if r[1]==1],columns,e),
        valid_pair_only_diagnostic=_scores([r for r in rows if r[3]and r[4]],columns,e))

def evaluate(a,b):
    """Return only aggregate statistics. a=hold0, b=hold1. Does no input/output."""
    x,u,ca=_check(a,0);y,v,cb=_check(b,1)
    _need(not {r[0]for r in x}.intersection(r[0]for r in y),'cross-hold subject')
    _need(np.array_equal(a['emitted'],b['emitted']),'conflicting output evidence')
    e=a['emitted'].tolist()
    common=list(CORE)+sorted((set(ca)&set(cb))-set(CORE))
    ha,hb,h=_section(x,ca,e),_section(y,cb,e),_section(x+y,common,e)
    g0,g1,gm=[s['all']['edited_vs']['audio']for s in (ha,hb,h)]
    checks=dict(hold0_row=g0['strict_row_gain'],hold0_speaker=g0['strict_speaker_gain'],
        hold1_row=g1['strict_row_gain'],hold1_speaker=g1['strict_speaker_gain'],
        pooled_speaker_p_below_005=gm['speaker_sign']['below_005'])
    qualified=all(checks.values())
    full50=u['all_speaker_modes_50'] and v['all_speaker_modes_50']
    eq=[int(sum(z==i for z in row))for i,row in enumerate(e)]
    return dict(schema='grid.second.v1',hold0=ha,hold1=hb,combined=h,
        contract=dict(hold0=u,hold1=v,same_arm_set=set(ca)==set(cb),same_emission_matrix=True,
            common_arms=common,both_match_nominal_mode_counts=full50,
            source_membership_verified=False,actual_video_donor_verified=False,
            numerical_replay_verified=False,device_execution_verified=False,temporal_readback_verified=False,
            emitted_fidelity_count_per_class=eq,emitted_identity=all(n==6 for n in eq)),
        primary=dict(passed=qualified,checks=checks,pooled_speaker_sign=gm['speaker_sign'],
            all_rows_used=len(x)+len(y),nominal_50_and_passed=full50 and qualified))
