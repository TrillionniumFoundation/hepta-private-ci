"""Visible-state five-action critic; no target/reward/table input at inference.

It predicts values, not certified confidence intervals. Training fit alone
does not supply the uniform error required by modal_error_contract.
"""
from dataclasses import dataclass
import numpy as np
import qvi_batch as q
import natural400_media as media
import modal_execution as execution
from natural400_common import checked,owned,seal,finite_all

PROFILE='natural400.visible-modal-critic.source.v1'
FEATURES,ACTIONS,PARAMETER_WORDS=22,5,115
VALUE_LOWER,VALUE_SPAN=-.35,1.35


@dataclass(frozen=True)
class Owner:
    base_identity:str
    actuator_identity:str
    weight:np.ndarray
    bias:np.ndarray
    identity:str

    def validate(self):
        checked(self.weight,(22,5),'critic weights');checked(self.bias,(5,),'critic biases')
        if np.any(np.abs(self.weight)>4) or np.any(np.abs(self.bias)>4):
            raise ValueError('Critic parameter box [-4,4]')
        if _id(self)!=self.identity:raise ValueError('Critic owner changed')
        return self


def _id(o):
    return seal(PROFILE+':owner:'+o.base_identity+':'+o.actuator_identity,
                (('weight',o.weight),('bias',o.bias)))


def make_owner(base,actuator,weight,bias):
    base.validate();actuator.validate()
    if actuator.base_identity!=base.identity:raise ValueError('Generator owner binding')
    o=Owner(base.identity,actuator.identity,owned(weight),owned(bias),'')
    object.__setattr__(o,'identity',_id(o))
    return o.validate()


def zero_owner(base,actuator):
    return make_owner(base,actuator,np.zeros((22,5),dtype='<f8'),np.zeros(5,dtype='<f8'))


def forward(base,actuator,owner,packet,frame,budget_view):
    """Root features are already paid by the common static preparation.

    budget_view is a retained PRE-critic resource state; action admissibility
    must separately reserve the critic and chosen action before computation.
    The state itself is not claimed to be fully observed by these22 features.
    """
    execution.validate(base,actuator,packet,frame);owner.validate()
    if owner.base_identity!=base.identity or owner.actuator_identity!=actuator.identity:
        raise ValueError('Critic for this exact generator/actuator only')
    if type(budget_view) is not dict or budget_view.get('failed') is not False:
        raise ValueError('Actual successful prefix budget')
    balances=[]
    for name in ('q_step','scalar_multiply'):
        limit=budget_view['limits'][name];used=budget_view['reserved'][name]
        if type(limit) is not int or type(used) is not int or not 0<=used<=limit or limit<=0:
            raise ValueError('Explicit finite resource balance')
        balances.append((limit-used)/limit)
    missing=media.missing_fraction(packet)
    features=owned(np.concatenate((frame.composed_tape.head_tape.features[0],missing,balances))[None,:])
    checked(features,(1,22),'visible critic features')
    raw=owned(features@owner.weight+owner.bias)
    sigmoid=owned(q.sigmoid(raw))
    values=owned(VALUE_LOWER+VALUE_SPAN*sigmoid)
    identity=seal(PROFILE+':tape:'+owner.identity+':'+frame.identity+':'+repr(budget_view),
                  (('features',features),('raw',raw),('sigmoid',sigmoid),('values',values)))
    return {'profile':PROFILE,'owner':owner,'frame_identity':frame.identity,
        'budget_before_critic':budget_view,'features':features,'raw':raw,'sigmoid':sigmoid,
        'values':values,'identity':identity,'target_reads':0,'uniform_error_proved':False,
        'gradient_of_actual_hard_quality':False}


def validate_return(tape):
    if type(tape) is not dict or tape.get('profile')!=PROFILE:raise TypeError('Actual critic tape')
    o=tape['owner'];o.validate()
    for key,shape in (('features',(1,22)),('raw',(1,5)),('sigmoid',(1,5)),('values',(1,5))):
        checked(tape[key],shape,'returned critic '+key)
    expected=seal(PROFILE+':tape:'+o.identity+':'+tape['frame_identity']+':'+repr(tape['budget_before_critic']),
        tuple((k,tape[k]) for k in ('features','raw','sigmoid','values')))
    if expected!=tape['identity']:raise ValueError('Retained critic words changed')
    return {'passed':True,'uniform_error_proved':False,'target_free_inference':True}


def pullback(tape,value_bar):
    """Real-expression VJP of critic approximation only, not hard payoff."""
    validate_return(tape);checked(value_bar,(1,5),'critic value seeds')
    if np.any(np.abs(value_bar)>2**20):raise ValueError('Bounded critic seed')
    rawbar=value_bar*VALUE_SPAN*q.sigmoid_derivative(tape['raw'])
    wb=owned(tape['features'].T@rawbar);bb=owned(rawbar.sum(axis=0))
    fb=owned(rawbar@tape['owner'].weight.T)
    finite_all((wb,bb,fb))
    return {'weight':wb,'bias':bb,'readout_features':owned(fb[:,:16]),
        'missing_descriptor':owned(fb[:,16:20]),'budget_features':owned(fb[:,20:]),
        'readout_pullbacks':0,'initial_pullbacks':0,'input_pullbacks':0,
        'missing_mask_and_integer_budget_differentiated':False}


def work():
    return {'critic':1,'scalar_multiply':115,'scalar_add':115,'sigmoid':5,
            'new_parameter_words':115,'hardware_time_calibrated':False,
            'old_dynamic_entry_fee_not_charged_by_this_function':True}


def soft_policy(tape,allowed,*,inverse_temperature):
    """Optional full-simplex training policy, separate from robust hard Stop.

    Event support is a different law. No legacy routing floor is inherited.
    Actual deployment sampling and its precision contract are not implemented.
    """
    validate_return(tape)
    if (type(allowed) is not tuple or len(allowed)!=5 or not allowed[0]
            or any(type(x) is not bool for x in allowed)
            or type(inverse_temperature) is not float or not 0<inverse_temperature<=4):
        raise ValueError('Finite temperature, exact admissible actions, feasible Stop')
    active=np.asarray(allowed,dtype=bool)
    raw=inverse_temperature*tape['values'][0]
    weights=np.zeros(5,dtype='<f8');weights[active]=np.exp(raw[active]-raw[active].max())
    policy=weights/weights.sum()
    logs=np.full(5,-np.inf,dtype='<f8');logs[active]=np.log(policy[active])
    returned={'critic_identity':tape['identity'],'allowed':allowed,'policy':owned(policy),
        'log_policy':owned(logs),'inverse_temperature':inverse_temperature,
        'routing_floor':0,'event_probability_floor_is_unchanged_and_separate':True,
        'deployment_sampler_implemented':False}
    returned['identity']=_policy_id(returned)
    return returned


def _policy_id(result):
    return seal(PROFILE+':policy:'+repr((result['critic_identity'],result['allowed'],
        result['inverse_temperature'].hex())),
        (('policy',result['policy']),('log_policy',result['log_policy'])))


def validate_policy(result,critic_identity):
    """Validate saved words and support; this does not recompute the policy."""
    if (type(result) is not dict or result.get('critic_identity')!=critic_identity
            or type(result.get('allowed')) is not tuple or len(result['allowed'])!=5
            or any(type(x) is not bool for x in result['allowed']) or not result['allowed'][0]
            or type(result.get('inverse_temperature')) is not float
            or not 0<result['inverse_temperature']<=4):
        raise ValueError('Exact retained visible policy and fixed support')
    checked(result['policy'],(5,),'returned policy')
    logs=result['log_policy'];active=np.asarray(result['allowed'],dtype=bool)
    if (type(logs) is not np.ndarray or logs.dtype.str!='<f8' or logs.shape!=(5,)
            or not np.isfinite(logs[active]).all() or not np.isneginf(logs[~active]).all()
            or np.any(result['policy'][active]<=0) or np.any(result['policy'][~active]!=0)
            or result.get('routing_floor')!=0 or result.get('identity')!=_policy_id(result)):
        raise ValueError('Retained policy/log words or support changed')
    return result


def pullback_log_policy(tape,policy_return,log_policy_bar):
    """Real-expression routing VJP, evaluated in F64, for a fixed generator.

    This is not the derivative of IEEE rounding or a certified real gradient.
    It never differentiates hard-codec quality with respect to a generator.
    """
    validate_return(tape);checked(log_policy_bar,(5,),'log policy seed')
    validate_policy(policy_return,tape['identity'])
    p=policy_return['policy']
    active=np.asarray(policy_return['allowed'],dtype=bool)
    if np.any(log_policy_bar[~active]!=0):raise ValueError('No derivative on absent actions')
    # d log softmax / d unnormalised logit; finite support held fixed.
    bar=policy_return['inverse_temperature']*(log_policy_bar-p*log_policy_bar.sum())
    return pullback(tape,bar[None,:])
