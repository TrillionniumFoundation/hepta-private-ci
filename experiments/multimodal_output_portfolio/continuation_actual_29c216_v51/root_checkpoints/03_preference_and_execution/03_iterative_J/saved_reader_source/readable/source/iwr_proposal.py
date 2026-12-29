"""Finite saved-word proxy, landing, block-dot and actual decision checks.

The fixed original gradient is never recomputed. These are integer identities
on retained words, not an FD, codec evaluation, or new proposal execution.
"""
from fractions import Fraction
import struct
from reader_io import require,same,pin
from iwr_words import fixed,proxy_exponent,proxy_word,proposed_word
import iwr_contract as R

COUNT=768*512
BLOCK=4096


def verify(ret,raw_W,bar,record):
    proxy=ret.one('iw.proposal.proxy_return'); value=ret.one('iw.proposal.return')
    raw=bar['gradient_F64_exact_promotion']
    require(len(raw)==8*COUNT and len(raw_W)==4*COUNT and proxy['input']==pin(raw)
        and proxy['count']==COUNT and proxy['proxy_bits']==20
        and proxy['rounding']=='exact integer nearest/even'
        and proxy['is_original_conditional_gradient'] is False,
        'Original conditional J words and declared dyadic20 proxy')
    greatest=0
    for start in range(0,COUNT,BLOCK):
        ret.check()
        for (w,) in struct.iter_unpack('<Q',raw[8*start:8*min(COUNT,start+BLOCK)]):
            fixed(w,64); greatest=max(greatest,w&((1<<63)-1))
    exponent=proxy_exponent(greatest); qraw=proxy['proxy_i32le']
    require(proxy['scale_power_of_two_exponent']==exponent and proxy['all_zero'] is (greatest==0)
        and len(qraw)==4*COUNT and proxy['proxy_identity']==pin(qraw), 'Full signed dyadic proxy words and scale')
    require(value['old_W']==pin(raw_W) and value['step']==1/16
        and ret.check_ack(value['proxy_receipt'],'iw.proposal.proxy_return')==ret.series('iw.proposal.proxy_return',1)[0]
        and ret.check_ack(value['original_J_bar_receipt'],'iw.projection.complete_J_weight_bar')==ret.series('iw.projection.complete_J_weight_bar',1)[0]
        and same(record['proposal'],{k:v for k,v in value.items() if k!='trial_W_f32le'})
        and ret.check_ack(record['proposal_receipt'],'iw.proposal.return')==ret.series('iw.proposal.return',1)[0],
        'Fresh owner and J bar ACKs joined to full original proposal')
    trial=value.get('trial_W_f32le'); zero=greatest==0
    if zero:
        require(value['status']=='HOLD_ZERO_CONDITIONAL_J' and value['trial_W'] is None
            and trial is None and not ret.series('iw.word_slope.block'), 'Zero conditional J stops without new endpoint')
    else:
        require(type(trial) is bytes and len(trial)==len(raw_W) and value['trial_W']==pin(trial)
            and value['direction']=='fresh-J-only-dyadic20' and value['quality_floor_or_H_gradient_filter'] is False
            and value['backtracking_or_other_step'] is False
            and value['conditional_word_slope_is_not_hard_endpoint_acceptance'] is True,
            'One fixed original step and no optional quality filter or backtracking')
    blocks=ret.series('iw.word_slope.block',None if zero else 96); total=0
    gpin,wpin,tpin=pin(raw),pin(raw_W),None if trial is None else pin(trial)
    for number,start in enumerate(range(0,COUNT,BLOCK)):
        ret.check(); stop=min(COUNT,start+BLOCK); partial=0
        gs=struct.iter_unpack('<Q',raw[8*start:8*stop]); qs=struct.iter_unpack('<i',qraw[4*start:4*stop])
        old=struct.iter_unpack('<I',raw_W[4*start:4*stop])
        new=struct.iter_unpack('<I',trial[4*start:4*stop]) if trial is not None else None
        for g,q,w in zip(gs,qs,old):
            require(q[0]==proxy_word(g[0],exponent) and abs(q[0])<=1<<20,
                    'Exact saved nearest/even proxy coordinate')
            if new is not None:
                n=next(new)[0]
                require(n==proposed_word(w[0],q[0]),'Actual fixed step binary64 addition then F32 landing')
                partial+=fixed(g[0],64)*(fixed(n,32)-fixed(w[0],32))
        if zero: continue
        total+=partial; require(abs(total).bit_length()<=4096,'Bounded exact original dot integer')
        block=ret.value(blocks[number])
        require(block=={'start':start,'stop':stop,'gradient':gpin,'old_W':wpin,
            'trial_W':tpin,'partial_numerator':str(partial),'cumulative_numerator':str(total),
            'denominator_power':1223}, 'Every saved exact dot block, full operands and accumulation')
    if not zero:
        expected={'numerator':str(total),'denominator':str(1<<1223),'strictly_positive':total>0,
                  'blocks':96,'integer_products':COUNT}
        status='HOLD_NO_F32_WORD_CHANGE' if trial==raw_W else 'CANDIDATE' if total>0 else 'HOLD_CONDITIONAL_J_WORD_SLOPE'
        require(value['exact_J_word_slope']==expected and value['status']==status,
                'Exact actual displacement filter independent of later endpoint acceptance')
    return trial,{'status':value['status'],'gradient_words':COUNT,'proxy_coordinates':COUNT,
        'F32_landings_checked':0 if zero else COUNT,'dot_products_checked':0 if zero else COUNT,
        'dot_blocks_checked':len(blocks),'native_or_model_or_gradient_calls':0}


def decision(ret,before,after,record):
    v=ret.one('iw.complete_endpoint_decision')
    require(same(ret.ack(record['receipt'],'iw.complete_endpoint_decision'),record['value'])
        and same(v,record['value']) and len(before)==len(after)==5,'Whole actual decision return and ACK')
    deltas=tuple(Fraction.from_float(b)-Fraction.from_float(a) for a,b in zip(before,after))
    yes=deltas[0]>0
    expected={'schema':'ndu.iterative-shared-W.endpoint-decision.v1',
        'decision':'ACCEPT_IMPLEMENTED_WORD_ENDPOINT' if yes else 'HOLD_NO_STRICT_J_PROGRESS',
        'accepted':yes,'columns':R.COLUMNS,
        'before_words':tuple(struct.pack('<d',v).hex() for v in before),
        'after_words':tuple(struct.pack('<d',v).hex() for v in after),
        'exact_word_differences':tuple({'numerator':str(d.numerator),'denominator':str(d.denominator)} for d in deltas),
        'four_H_non_decrease_diagnostic_only':tuple(d>=0 for d in deltas[1:]),
        'four_H_floors_required':False,'gradient_acceptance_used':False,
        'real_NDU_or_global_optimality_certified':False,'external_adoption':False}
    require(same(v,expected),'Exact strict global two-context J word improvement; four H are reports')
    return expected
