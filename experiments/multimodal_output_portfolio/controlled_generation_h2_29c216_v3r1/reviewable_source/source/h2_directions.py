"""Two fixed box-interior directions; no adaptive result-dependent choices."""
import math
import numpy as np
import modal_proposals as proposals
from natural400_common import owned,checked,seal
import h2_qualification_contract as Q
from h2_calls import call,keep

def build(owner,control):
    arrays=proposals.arrays(owner,control);answer={}
    for group in ('generator','control'):
        direction={};counts={}
        for number,name in enumerate(proposals.NAMES):
            value=arrays[name];active=(number<8) if group=='generator' else (number>=8)
            scale=Q.GENERATOR_SCALE if group=='generator' else Q.CONTROL_SCALE
            signs=np.where(np.arange(value.size).reshape(value.shape)%2==0,1.,-1.)
            d=signs*scale if active else np.zeros_like(value)
            bound=16. if name=='modal_drive' else 4.
            mask=(value-Q.STEP*np.abs(d)<-bound)|(value+Q.STEP*np.abs(d)>bound)
            d=np.where(mask,0.,d);direction[name]=owned(d)
            counts[name]={'active_words':int(np.count_nonzero(d)),
                          'fixed_edge_words':int(np.count_nonzero(mask)),'block_selected':active}
        answer[group]={'directions':direction,'counts':counts,
            'identity':seal('H2.fixed-direction.'+group,tuple(direction.items())),
            'step':Q.STEP,'source':'index parity and original box words only'}
    return answer

def perturb(base,owner,control,direction,sign,source_sha,*,retain,label):
    if type(sign) is not int or sign not in (-1,1):raise ValueError('Symmetric preregistered endpoint')
    d={name:owned(sign*direction['directions'][name]) for name in proposals.NAMES}
    def propose():
        return proposals.propose(base,owner,control,d,step=Q.STEP,
            proposal_source='preregistered_finite_direction',proposal_source_sha256=source_sha,
            retain=lambda value:keep(retain,label+'.proposal_original',value))
    returned=call(retain,label+'.propose',propose)
    if any(row['clipped_words']!=0 for row in returned['changes']):
        raise ValueError('FD endpoint clipped; no adaptive replacement or rerun')
    return returned

def map_gradients(parameters):
    return dict(zip(proposals.NAMES,(parameters['text_weight'],parameters['text_bias'],
        parameters['numeric_weights'][0],parameters['numeric_biases'][0],
        parameters['numeric_weights'][1],parameters['numeric_biases'][1],
        parameters['numeric_weights'][2],parameters['numeric_biases'][2],
        parameters['drive_raw'],parameters['critic_weight'],parameters['critic_bias'])))

def dot(parameters,direction):
    bars=map_gradients(parameters);terms={}
    for name in proposals.NAMES:
        checked(bars[name],direction['directions'][name].shape,'Complete new11 direction bar')
        terms[name]=math.fsum(float(a)*float(b) for a,b in zip(bars[name].flat,direction['directions'][name].flat))
    return {'value':math.fsum(terms.values()),'terms':terms,'direction_identity':direction['identity']}

def difference(plus,minus,analytic):
    fd=(plus-minus)/(2*Q.STEP);error=abs(fd-analytic)
    tolerance=Q.FD_ATOL+Q.FD_RTOL*max(abs(fd),abs(analytic))
    return {'plus':plus,'minus':minus,'step':Q.STEP,'finite_difference':fd,'analytic':analytic,
        'absolute_error':error,'tolerance':tolerance,'minimum_signal':Q.MIN_SIGNAL,
        'passed':bool(all(math.isfinite(x) for x in (fd,analytic,error,tolerance)) and
                      abs(analytic)>=Q.MIN_SIGNAL and error<=tolerance),
        'scope':'two-direction empirical F64 comparison, not uniform C3 or IEEE enclosure'}
