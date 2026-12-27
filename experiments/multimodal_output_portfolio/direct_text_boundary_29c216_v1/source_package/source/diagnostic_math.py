"""Arithmetic on already retained F64 logits; no forward/model/codec call.

No functions from this new source have been executed at source preparation.
All reported margins are exact differences of the saved binary64 words.
"""
from fractions import Fraction as F
import math
import struct

SUPPORT=tuple(range(33,127))
BOX=F(4)

def words(raw, count):
    if type(raw) is not bytes or len(raw)!=8*count: raise ValueError('Complete F64 words')
    out=struct.unpack('<'+'d'*count,raw)
    if any(not math.isfinite(x) for x in out): raise ValueError('Finite saved words')
    return tuple(F.from_float(x) for x in out)

def exact(x):
    return {'numerator':str(x.numerator),'denominator':str(x.denominator),
            'approximate':float(x)}

def rn(x):
    """Nearest-even binary64 conversion of a rational; only a bound calculation.

    The model source uses separate binary64 multiply/add operations. Rounding
    to nearest is monotone, so propagating box endpoints encloses every allowed
    parameter word. This does not evaluate a candidate parameter vector.
    """
    y=float(x)
    if not math.isfinite(y): raise ValueError('No overflow in bounded diagnostic')
    return F.from_float(y)

def class_bounds(original, features, beta):
    if len(features)!=16 or not F(0)<beta<=1: raise ValueError('Fixed T ABI')
    products=tuple(rn(BOX*abs(x)) for x in features)
    acc=products[0]
    for x in products[1:]: acc=rn(acc+x)
    acc=rn(acc+BOX)
    scale=rn(beta*acc)
    return rn(original-scale),rn(original+scale)

def rank_info(values,label):
    if len(values)!=94 or label not in SUPPORT: raise ValueError('ASCII support')
    ranked=sorted(range(94),key=lambda k:(-values[k],k))
    win,second=ranked[:2];target=label-33
    other=max((values[k] for k in range(94) if k!=target))
    return {'winner':win+33,'runner_up':second+33,'target':label,
            'target_is_first_argmax':win==target,
            'winner_margin':exact(values[win]-values[second]),
            'target_margin':exact(values[target]-other),
            'target_rank_first_tie':ranked.index(target)+1}

def diagnose(before,after):
    """Consume compact projections whose provenance is checked by the extractor."""
    for key in ('packet_identity','selected_positions','labels','features_words','original_selected_words','beta_word'):
        if before[key]!=after[key]: raise ValueError('Fixed input/head/label contract: '+key)
    positions=before['selected_positions'];labels=before['labels'];n=len(positions)
    if n!=4 or len(labels)!=4 or len(set(positions))!=4: raise ValueError('Four fixed slots')
    f=words(bytes.fromhex(before['features_words']),16)
    beta=words(bytes.fromhex(before['beta_word']),1)[0]
    original=words(bytes.fromhex(before['original_selected_words']),n*94)
    b=words(bytes.fromhex(before['output_selected_words']),n*94)
    a=words(bytes.fromhex(after['output_selected_words']),n*94)
    slots=[]
    for s,(offset,target) in enumerate(zip(positions,labels)):
        ov=original[s*94:(s+1)*94];bv=b[s*94:(s+1)*94];av=a[s*94:(s+1)*94]
        lower=[];upper=[]
        for v in ov:
            lo,hi=class_bounds(v,f,beta);lower.append(lo);upper.append(hi)
        k=target-33
        # Each class has separate W,b. This is a per-input box upper bound;
        # the same parameters must also work on the other input, so it is not
        # a certificate of simultaneous two-row attainability.
        optim=upper[k]-max(lower[j] for j in range(94) if j!=k)
        impossible=(optim<0 or (optim==0 and any(lower[j]==upper[k] and j<k for j in range(94) if j!=k)))
        real_radius=beta*BOX*(1+sum(map(abs,f),F(0)))
        real_upper=ov[k]-max(ov[j] for j in range(94) if j!=k)+2*real_radius
        bi,ai=rank_info(bv,target),rank_info(av,target)
        if bi['winner']!=before['predicted_ascii'][s] or ai['winner']!=after['predicted_ascii'][s]:
            raise ValueError('Saved first-maximum prediction differs from original output words')
        delta_max=max(abs(x-y) for x,y in zip(av,bv))
        old_rank=sorted(range(94),key=lambda k:(-bv[k],k))
        stable_margin=bv[old_rank[0]]-bv[old_rank[1]]-2*delta_max
        slots.append({'slot':s,'offset':offset,'before':bi,'after':ai,
            'winner_unchanged':bi['winner']==ai['winner'],
            'target_logit_change':exact(av[k]-bv[k]),
            'max_abs_logit_change':exact(delta_max),
            'strict_fixed_winner_margin_after_2delta':exact(stable_margin),
            'two_delta_bound_certifies_unchanged_winner':stable_margin>0,
            'box4_real_margin_upper':exact(real_upper),
            'box4_sequential_binary64_margin_upper':exact(optim),
            'target_impossible_within_fixed_head_row_box':impossible,
            'nonnegative_upper_is_not_shared_two_row_feasibility':True,
            'full_current_boxes':{'lower_words_model':[exact(x) for x in lower],
                                  'upper_words_model':[exact(x) for x in upper]}})
    return {'schema':'ndu.Direct.saved-text-boundary.diagnostic.v1','packet_identity':before['packet_identity'],
        'before_tape_identity':before['tape_identity'],'after_tape_identity':after['tape_identity'],
        'features_l1':exact(sum(map(abs,f),F(0))),'beta':exact(beta),'slots':slots,
        'all_first_argmax_unchanged':all(x['winner_unchanged'] for x in slots),
        'max_abs_logit_change_all_slots':exact(max(abs(x-y) for x,y in zip(a,b))),
        'new_model_or_codec_calls':0,'new_target_source_reads':0,
        'scope':'Saved words and fixed-head parameter-box bounds; no training, no feasibility solver, no unseen inference.'}
