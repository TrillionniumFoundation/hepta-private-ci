"""Original115 critic words, new current-node/actual-path-budget tape."""
import numpy as np
import qvi_batch as q
import natural400_media as media
import visible_modal_critic as old
from natural400_common import checked,owned,seal
import h2_contract as C


def _id(t):
    return seal(C.PROFILE+':critic:'+t['owner'].identity+':'+t['node_identity']+':'+repr(t['budget']),
                tuple((k,t[k]) for k in ('features','raw','sigmoid','values')))


def forward(base,actuator,owner,packet,node,budget):
    import h2_engine
    h2_engine.validate_node(base,actuator,packet,node);owner.validate()
    if type(owner) is not old.Owner or owner.base_identity!=base.identity or owner.actuator_identity!=actuator.identity:
        raise ValueError('Same actual generator and115-word critic owner')
    if budget.get('profile')!=C.PROFILE or budget.get('path')!=node['path'] or budget.get('failed') is not False:
        raise ValueError('Current selected-path budget')
    balances=[]
    for name in ('q_step','scalar_multiply'):
        limit,used=budget['limits'][name],budget['reserved'][name]
        if type(limit) is not int or type(used) is not int or not 0<=used<=limit or limit<=0:raise ValueError('Path balance')
        balances.append((limit-used)/limit)
    features=owned(np.concatenate((node['composed'].head_tape.features[0],media.missing_fraction(packet),balances))[None,:])
    raw=owned(features@owner.weight+owner.bias);sigmoid=owned(q.sigmoid(raw))
    values=owned(old.VALUE_LOWER+old.VALUE_SPAN*sigmoid)
    t={'profile':C.PROFILE,'owner':owner,'node_identity':node['identity'],'budget':budget,
       'features':features,'raw':raw,'sigmoid':sigmoid,'values':values,'target_reads':0,
       'state_sufficiency_claimed':False,'uniform_error_proved':False}
    t['identity']=_id(t)
    return t


def validate(t):
    if type(t) is not dict or t.get('profile')!=C.PROFILE:raise TypeError('New H2 critic tape')
    t['owner'].validate()
    for name,shape in (('features',(1,22)),('raw',(1,5)),('sigmoid',(1,5)),('values',(1,5))):checked(t[name],shape,name)
    if t['identity']!=_id(t):raise ValueError('Retained current critic words changed')
    return t


def policy(t,allowed):
    validate(t)
    if allowed!=(True,)*5:raise ValueError('Fixed full support at nonterminal H2 nodes')
    logits=C.ETA*t['values'][0];weights=np.exp(logits-logits.max());p=weights/weights.sum()
    result={'profile':C.PROFILE,'critic_identity':t['identity'],'allowed':allowed,
        'policy':owned(p),'log_policy':owned(np.log(p)),'inverse_temperature':C.ETA}
    result['identity']=seal(C.PROFILE+':policy:'+t['identity'],(('probability',result['policy']),('logs',result['log_policy'])))
    return result


def validate_policy(p,t):
    validate(t)
    if (p.get('profile')!=C.PROFILE or p['critic_identity']!=t['identity'] or p['allowed']!=(True,)*5
            or p['inverse_temperature']!=C.ETA):raise ValueError('Actual current-node full-support law')
    checked(p['policy'],(5,),'routing p');checked(p['log_policy'],(5,),'routing logs')
    if np.any(p['policy']<=0):raise ValueError('No silent underflow/support loss')
    if p['identity']!=seal(C.PROFILE+':policy:'+t['identity'],(('probability',p['policy']),('logs',p['log_policy']))):
        raise ValueError('Retained law changed')
    return p


def pullback(t,p,log_bar):
    validate_policy(p,t);checked(log_bar,(5,),'complete log-policy seed')
    value_bar=C.ETA*(log_bar-p['policy']*log_bar.sum())
    rawbar=value_bar[None,:]*old.VALUE_SPAN*q.sigmoid_derivative(t['raw'])
    fb=owned(rawbar@t['owner'].weight.T)
    return {'weight':owned(t['features'].T@rawbar),'bias':owned(rawbar.sum(axis=0)),
        'readout_features':owned(fb[:,:16]),'missing':owned(fb[:,16:20]),'budget':owned(fb[:,20:]),
        'value_seed':owned(value_bar),'log_seed':owned(log_bar),'support_and_temperature_fixed':True,
        'raw_state_omitted_from_critic_observation':True}
