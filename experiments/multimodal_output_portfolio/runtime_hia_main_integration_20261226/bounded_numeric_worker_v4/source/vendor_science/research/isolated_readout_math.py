"""Two separately resolved readout directions for the fixed continuous NDU.

Directions use the new base gradient once, solely for numerical qualification.
They are not proposals selected by hard quality, training, or held-out scores.
All non-readout words and the structural initial-field mode remain fixed.
"""
import math
import numpy as np
import walsh_readout_parameters as parameters
from natural400_common import owned

BLOCKS = ('readout_mix', 'readout_potentials')
STEPS = (2.0**-4, 2.0**-5)
ATOL, RTOL, MIN_SIGNAL_RATIO = 2e-13, 1e-4, 100.0

def directions(flat):
    parameters.admit(flat, bounded=False)
    out={}
    for name in BLOCKS:
        g=flat[name]
        norm=math.sqrt(math.fsum(float(x)*float(x) for x in g.ravel()))
        if not math.isfinite(norm) or norm < 1e-10:
            raise ValueError('Readout direction lacks preregistered signal: '+name)
        d=owned(g/norm)
        pairing=math.fsum(float(x)*float(y) for x,y in zip(g.ravel(),d.ravel()))
        if not math.isfinite(pairing) or pairing <= 0:
            raise ValueError('Positive isolated gradient pairing: '+name)
        out[name]={'direction':d,'analytic':pairing,'gradient_norm_f64':norm,
                   'nonzero_coordinates':int(np.count_nonzero(g)),
                   'qualification_only_not_training':True}
    return out

def shifted(fixture, selected, name, delta):
    if name not in BLOCKS or not math.isfinite(delta) or abs(delta)>STEPS[0]:
        raise ValueError('One fixed readout block and bounded signed step')
    base=fixture['owner'];base.validate()
    values=parameters.from_owner(base)
    values[name]=owned(values[name]+delta*selected['direction'])
    parameters.admit(values)
    # This extension retains the original twenty blocks AND initial-field mode.
    # Generic make_owner would rewrite the mode and is deliberately not used.
    return parameters.extend_owner(fixture['walsh_owner'],
        values['readout_potentials'],values['readout_mix'])

def frozen_graph(base, trial, selected):
    base.validate();trial.validate()
    if selected not in BLOCKS or base.static or trial.static:
        raise ValueError('Same complete dynamic graph and one readout block')
    rows=[]
    def same(label,a,b):
        ok=(a.dtype==b.dtype and a.shape==b.shape and a.tobytes(order='C')==b.tobytes(order='C'))
        rows.append({'label':label,'words':int(a.size),'word_equal':ok})
    before,after=parameters.from_owner(base.owner),parameters.from_owner(trial.owner)
    for name in parameters.NAMES:
        if name!=selected:same('fixed_owner/'+name,before[name],after[name])
    same('embedding',base.input_tape.embedding,trial.input_tape.embedding)
    same('missing',base.input_tape.missing,trial.input_tape.missing)
    same('input5',base.input_tape.output,trial.input_tape.output)
    mode_same=base.owner.initial_weights.mode==trial.owner.initial_weights.mode
    components_same=(base.owner.input_weights is trial.owner.input_weights and
        base.owner.head_owner is trial.owner.head_owner and
        base.owner.initial_weights is trial.owner.initial_weights)
    kernel_same=base.kernel is trial.kernel
    if set(base.nodes)!=set(trial.nodes) or len(base.nodes)!=21:
        raise ValueError('The complete original twenty-one paths')
    changed_head_words=0
    for path in sorted(base.nodes,key=lambda x:(len(x),x)):
        a,b=base.nodes[path],trial.nodes[path]
        for label,x,y in zip(('boundary','active','age','escape'),a.state.arrays(),b.state.arrays()):
            same(repr(path)+':'+label,x,y)
        for label in ('actor_features','actor_logits','soft_policy','policy','log_policy','log_reach'):
            same(repr(path)+':'+label,getattr(a,label),getattr(b,label))
        if set(a.signals)!=set(b.signals):raise ValueError('Same conditional action law')
        for action in a.signals:
            for label in ('raw','probability_plus'):
                same(repr(path)+':'+str(action)+':'+label,getattr(a.signals[action],label),getattr(b.signals[action],label))
        for x,y in zip(a.head_tape.outputs,b.head_tape.outputs):
            if x.dtype!=y.dtype or x.shape!=y.shape:raise ValueError('Identical head output layout')
            changed_head_words+=int(np.count_nonzero(x.view(np.uint64)!=y.view(np.uint64)))
    return {'passed':all(x['word_equal'] for x in rows) and mode_same and components_same and kernel_same and changed_head_words>0,
        'selected_block':selected,'checks':tuple(rows),'initial_mode_same':mode_same,
        'original_components_reused':components_same,'kernel_object_same':kernel_same,
        'changed_head_words':changed_head_words,
        'no_immutable_tape_or_native_handle_reused':True}

def finite_difference(plus,minus,analytic,h,name):
    if name not in BLOCKS or h not in STEPS:raise ValueError('Frozen direction/step pair')
    central=(float(plus)-float(minus))/(2*h)
    error=abs(central-float(analytic))
    bound=ATOL+RTOL*max(abs(central),abs(float(analytic)))
    finite=all(math.isfinite(x) for x in (central,error,bound,analytic))
    resolved=finite and abs(analytic)>=MIN_SIGNAL_RATIO*bound and abs(central)>=MIN_SIGNAL_RATIO*bound
    return {'block':name,'plus':float(plus),'minus':float(minus),'h':h,
        'central':central,'analytic':float(analytic),'absolute_error':error,'bound':bound,
        'minimum_signal_ratio':MIN_SIGNAL_RATIO,'signal_resolved':resolved,
        'passed':finite and resolved and error<=bound,
        'scope':'One isolated smooth readout direction; real-expression VJP versus floating finite differences, no derivative of IEEE rounding or hard codec.'}
