"""Actual root/paid physics -> selected modal actuator -> original codecs.

First profile: N1, one continuation, four modalities, two retained branches.
This is a finite offline producer interface, not a sampled deployment policy.
No target or reward callback is accepted here. Old Tree/work gates stay intact.
"""
from dataclasses import dataclass
import numpy as np
import natural400_adaptive_actor_core as core
import natural400_input as inp
import initial_walsh_field as initial
import learned_mass_readout as readout
import natural400_learned_composed as composed
import natural400_heads as heads
import natural400_media as media
from natural400_kernel import FrozenInnovationKernel
import qvi_batch as q
import modal_actuators as act
from modal_recording import cost, codec_hooks
from natural400_common import checked,owned,seal,stable_tanh_derivative

PROFILE='natural400.modal-actuator.actual-state.source.v1'
TICKS=16
LAW_TEMPLATE=(1,1,2,2)  # explicit reuse of two old conditional-law templates


@dataclass(frozen=True)
class Frame:
    base_identity: str
    actuator_identity: str
    packet_identity: str
    encoded: np.ndarray
    input_tape: object
    initial_tape: object
    state: object
    composed_tape: object
    output: object
    kind: str
    action: int
    sign: int
    routing: object
    trace: object
    actuator_tape: object
    identity: str


def _id(f):
    metadata=(f.base_identity,f.actuator_identity,f.packet_identity,
        f.input_tape.identity,f.initial_tape.identity,f.composed_tape.identity,
        f.output.identity,f.kind,f.action,f.sign,
        None if f.actuator_tape is None else f.actuator_tape['identity'],
        None if f.trace is None else core.trace_id(f.trace))
    arrays=(('encoded',f.encoded),)+tuple(zip(('boundary','active','age','escape'),f.state.arrays()))
    if f.routing is not None:
        signal=f.routing['signal']
        metadata+=(signal.owner.source_id,signal.action,f.routing['raw_event_weight_words'],
                    f.routing['event_law_template'],f.routing['sign'])
        arrays+=tuple(('actor_'+str(i),a) for i,a in enumerate(f.routing['actor_return']))
        arrays+=(('kernel_raw',signal.raw),('kernel_p',signal.probability_plus))
        arrays+=tuple(('driven_'+k,f.routing['driven'][k]) for k in ('raw','offset','driven'))
    return seal(PROFILE+':frame:'+repr(metadata),arrays)


def validate(base,owner,packet,frame):
    if type(frame) is not Frame:raise TypeError('New modal Frame, not an old core.Tree')
    base.validate();owner.validate();media.validate_packet(packet)
    frame.state.validate();frame.output.validate()
    composed.validate(base.head_owner,base.readout_weights,frame.composed_tape)
    if frame.kind not in ('root','direct','static_subset','paid'):
        raise ValueError('Explicit frame computation role')
    if (type(frame.action) is not int or type(frame.sign) is not int
            or frame.kind=='root' and frame.action!=0
            or frame.kind in ('direct','paid') and frame.action not in (1,2,3,4)
            or frame.kind=='static_subset' and frame.action not in range(16)):
        raise ValueError('Exact action/index domain for the stated role')
    if (frame.base_identity!=base.identity or frame.actuator_identity!=owner.identity
            or frame.packet_identity!=packet.identity or frame.identity!=_id(frame)
            or frame.output.base_identity!=base.identity or frame.output.actuator_identity!=owner.identity
            or frame.output.packet_identity!=packet.identity):
        raise ValueError('Original owner/input/state/output provenance changed')
    for n,a in zip(('boundary','active','age','escape'),frame.state.arrays()):
        if getattr(frame.composed_tape.readout_tape.state,n).tobytes()!=a.tobytes():
            raise ValueError('Actual terminal state/readout mismatch')
    if frame.kind=='paid':
        if frame.trace is None or len(frame.trace.steps)!=16 or frame.routing is None or frame.sign not in (-1,1):
            raise ValueError('Complete actual16-step paid trace')
        frame.routing['signal'].owner.check()
        core._same_words(frame.trace.parameters,base.body,'Physical parameter binding')
        core._same_state(frame.trace.state(16),frame.state,'Physical terminal binding')
        if frame.routing['event_law_template']!=LAW_TEMPLATE[frame.action-1]:
            raise ValueError('Explicit event-law template changed')
    elif frame.trace is not None or frame.routing is not None or frame.sign!=0:
        raise ValueError('No hidden paid trace in a static computation')
    if frame.actuator_tape is not None:
        act.validate_return(base,packet,frame.composed_tape,frame.actuator_tape)
        if (frame.actuator_tape['owner'].identity!=owner.identity
                or frame.actuator_tape['output'].identity!=frame.output.identity
                or frame.actuator_tape['modality']!=frame.action-1):
            raise ValueError('This selected actuator must have produced this output')
    elif frame.kind in ('direct','paid'):
        raise ValueError('Actual actuator return required')
    return frame


def _frame(base,owner,packet,encoded,input_tape,initial_tape,state,tape,output,
           kind,action=0,sign=0,routing=None,trace=None,actuator_tape=None):
    f=Frame(base.identity,owner.identity,packet.identity,encoded,input_tape,initial_tape,
            state,tape,output,kind,action,sign,routing,trace,actuator_tape,'')
    object.__setattr__(f,'identity',_id(f))
    return f


def _compose_state(base,state,recorder):
    words=recorder.call('modal.state_words',cost(),readout.state_words,*state.arrays())
    return recorder.call('modal.composed',cost(readout=1,head4=1),composed.forward,
                         base.head_owner,base.readout_weights,words)


def prepare_root(base,owner,embedding,packet,*,recorder):
    """Shared root cost is actual; no foundation-encoder forward is called."""
    if type(base) is not core.Owner or type(owner) is not act.Owner:raise TypeError('Explicit owners')
    base.validate();owner.validate();media.validate_packet(packet)
    checked(embedding,(1,4,768),'Existing public embedding words')
    missing=recorder.call('modal.missing',cost(),media.missing_fraction,packet)
    encoded,it=recorder.call('modal.input',cost(input=1),inp.forward,
        base.input_weights,embedding,owned(missing[None,:]))
    state,init=recorder.call('modal.initial',cost(initial=1),initial.forward,
        base.initial_weights,base.body,encoded,base.adapter,it.embedding,it.missing,
        source_manifest_sha256=owner.source_manifest_sha256)
    ct=_compose_state(base,state,recorder)
    output=recorder.call('modal.initial_output',cost(),act.initial_output,base,owner,packet,ct)
    result=_frame(base,owner,packet,encoded,it,init,state,ct,output,'root')
    recorder.snapshot('modal.complete_root_return',result)
    return validate(base,owner,packet,result)


def _adopt(base,owner,packet,source,previous,modality,block_index,recorder):
    positions=act.selected_positions(packet,modality,block_index);n=len(positions)
    # Inner primitive work. Numeric stencil operations and all head/readout
    # work are separately reported; these are not total CPU instruction counts.
    work=(cost(actuator=1,scalar_multiply=1598*n,scalar_add=1598*n) if modality==0
          else cost(actuator=1,scalar_multiply=19*n,scalar_add=20*n,tanh=n))
    def operation(b,o,p,c,previous,m,index):
        return act.forward(b,o,p,c,previous,m,index,
            retain_partial=lambda value:recorder.snapshot('modal.actuator_partial',value))
    tape=recorder.call('modal.actuator',work,operation,
                      base,owner,packet,source,previous,modality,block_index)
    recorder.call('modal.actuator_validate',cost(),act.validate_return,base,packet,source,tape)
    return tape


def direct(base,owner,packet,root,modality,*,block_index=0,recorder):
    """Same module/weights/information. Saved root intermediate is shared.

    No actor/kernel/ticks/extra composed call; this is stronger than charging
    unused dynamic computation to Direct. An input budget is an upper bound.
    """
    validate(base,owner,packet,root)
    if root.kind not in ('root','direct') or root.trace is not None:
        raise ValueError('Direct reuses the actual root state, never a paid trace')
    bt=_adopt(base,owner,packet,root.composed_tape,root.output,modality,block_index,recorder)
    f=_frame(base,owner,packet,root.encoded,root.input_tape,root.initial_tape,root.state,
        root.composed_tape,bt['output'],'direct',modality+1,actuator_tape=bt)
    recorder.snapshot('modal.complete_direct_return',f)
    return validate(base,owner,packet,f)


def common_static(base,owner,packet,root,*,recorder):
    """Strong shared static: all four root blocks, fixed order, no selection.

    All new parameter blocks are simultaneously active. These actual costs
    are common sunk preparation if a later critic chooses to enter dynamics.
    Intermediate complete codecs are not rerun; final emit still returns all4.
    """
    validate(base,owner,packet,root)
    if root.kind!='root' or root.output.history:raise ValueError('Original common root only')
    steps=[];frame=root
    for modality in range(4):
        frame=direct(base,owner,packet,frame,modality,block_index=0,recorder=recorder)
        steps.append(frame)
    result={'root':root,'frame':frame,'steps':tuple(steps),
        'simultaneously_active_modalities':(0,1,2,3),'targets_used':False,
        'static_costs_are_not_free_or_a_legacy_single_leaf_tariff':True}
    recorder.snapshot('modal.complete_common_static_return',result)
    return result


def static_subsets(base,owner,packet,common,*,recorder):
    """All16 root subsets share actual per-mode returns, then fresh full codecs.

    Copies only; no duplicated head/actuator forward is claimed. Each subset
    must still pass emit() and actual joint hard scoring. Test mode is frozen
    before targets, never selected from the test payoff table.
    """
    root=common['root'];steps=common['steps']
    validate(base,owner,packet,root)
    if len(steps)!=4:raise ValueError('Four actual root actuators')
    for m,f in enumerate(steps):
        validate(base,owner,packet,f)
        if f.kind!='direct' or f.action!=m+1 or f.composed_tape is not root.composed_tape:
            raise ValueError('Same actual root/state/owner per modality')
    result={}
    for mask in range(16):
        rows=tuple(steps[m].output.rows[m] if mask&(1<<m) else root.output.rows[m] for m in range(4))
        history=tuple((m,0,root.composed_tape.identity) for m in range(4) if mask&(1<<m))
        output=act._new_output(base,owner,packet,rows,history).validate()
        f=_frame(base,owner,packet,root.encoded,root.input_tape,root.initial_tape,
            root.state,root.composed_tape,output,'static_subset',mask)
        recorder.snapshot('modal.static_subset_'+str(mask)+'_return',
            {'source_frame_ids':tuple(x.identity for x in steps),'frame':f,
             'new_head_or_actuator_computation':False})
        result[mask]=validate(base,owner,packet,f)
    return result


def _drive(encoded,raw,modality,sign):
    vector=owned(raw[modality]+sign*core.DELTA)
    offset=owned(core.OFFSET*np.tanh(vector))
    return {'raw':vector,'offset':offset,'driven':owned(encoded+offset[None,:])}


def paid_branch(base,owner,packet,root,kernel,modality,sign,*,block_index=0,recorder):
    """One real conditional branch, explicitly enumerated rather than sampled.

    The four new drive vectors and output actuators are distinct controls.
    The old two event-law templates are transparently reused, not relabelled
    as four newly learned event models. Each signed branch is separately paid.
    """
    validate(base,owner,packet,root)
    if (root.kind!='direct' or tuple(h[0] for h in root.output.history)!=(0,1,2,3)
            or root.trace is not None or type(modality) is not int or modality not in range(4)
            or type(sign) is not int or sign not in (-1,1)
            or type(kernel) is not FrozenInnovationKernel):
        raise ValueError('First-profile four-modality two-branch root continuation')
    kernel.check()
    features=root.composed_tape.head_tape.features
    actor=recorder.call('modal.kernel_features',cost(actor=1),core.actor,base,
        features[:,:8],features[:,8:],root.encoded,0,False)
    signal=recorder.call('modal.event_law',cost(kernel=1),kernel.evaluate,actor[0],LAW_TEMPLATE[modality])
    driven=recorder.call('modal.drive',cost(scalar_multiply=5,scalar_add=10,tanh=5),
        _drive,root.encoded,owner.drive_raw,modality,sign)
    state=root.state.copy();steps=[]
    for tick_index in range(TICKS):
        returned=recorder.call('modal.q_step.'+str(tick_index),cost(q_step=1),q.step,
            base.body,state,driven['driven'])
        steps.append(returned);state=returned.state
        state.validate()
    trace=q.Rollout(owned(base.body),owned(np.broadcast_to(driven['driven'],(16,1,5))),
                    root.state.copy(),steps)
    ct=_compose_state(base,state,recorder)
    bt=_adopt(base,owner,packet,ct,root.output,modality,block_index,recorder)
    p=float(signal.probability_plus[0])
    routing={'actor_return':actor,'actor_policy_used':False,'signal':signal,
        'event_law_template':LAW_TEMPLATE[modality],'raw_event_weight_words':(1.0-p,p),
        'sign':sign,'driven':driven,'enumerated_conditional_branch':True,
        'deployment_sampling_claimed':False}
    f=_frame(base,owner,packet,root.encoded,root.input_tape,root.initial_tape,state,ct,
        bt['output'],'paid',modality+1,sign,routing,trace,bt)
    recorder.snapshot('modal.complete_paid_return',f)
    return validate(base,owner,packet,f)


def emit(base,owner,packet,frame,*,recorder):
    """Complete canonical hard output, with all four codec inner returns."""
    validate(base,owner,packet,frame)
    with codec_hooks(recorder):
        result=recorder.call('modal.compose',cost(compose=1),media.compose,packet,frame.output.rows)
    if (result['observation_identity']!=packet.identity or result['target_accesses']!=0
            or len(result['payloads'])!=4):raise ValueError('Complete actual four-modality output')
    if frame.kind in ('direct','paid') and frame.action==1:
        # The frozen verifier consumes only the already returned decoder value.
        import text_block as text
        recorder.call('modal.text_hard_check',cost(),text.verify_emitted,
            packet,frame.actuator_tape['text_tape'],result)
    envelope={'frame_identity':frame.identity,'output_identity':frame.output.identity,
        'emitted':result,'target_release_authorized':False,'automatic_adoption':False}
    receipt=recorder.snapshot('modal.complete_hard_output_return',envelope)
    return dict(envelope,complete_return_receipt=receipt)


def pullback_paid_physics(base,owner,packet,frame,terminal_state_bar):
    """Continuous local physical reverse, no automatic initial/input pullback.

    The global caller sums sibling physical carries, current-state readout/
    critic/kernel/C0 bars and previous-output carries before one initial PB.
    Event-law and critic-law gradients are separate, not silently zeroed here.
    """
    validate(base,owner,packet,frame)
    if frame.kind!='paid':raise ValueError('Actual paid trace required')
    state_bar=q.State(*(terminal_state_bar[k] for k in ('boundary','active','age','escape')))
    body,input_bars,initial_bar=q.pullback(frame.trace,np.zeros((17,1,8),dtype='<f8'),terminal=state_bar)
    held=input_bars.sum(axis=0)
    drive_bar=np.zeros((4,5),dtype='<f8')
    drive_bar[frame.action-1]=held[0]*core.OFFSET*stable_tanh_derivative(frame.routing['driven']['raw'])
    return {'body':owned(body),'drive_raw':owned(drive_bar),'encoded':owned(held),
        'parent_state':initial_bar,'initial_pullbacks':0,'input_pullbacks':0,
        'event_probability_bar_included':False,'critic_or_C0_state_bar_included':False,
        'hard_codec_or_quality_derivative':False}


def pullback_common_static(base,owner,packet,common,output_bars):
    """Merge all4 simultaneous root residuals and the old-output carry once.

    The common root's same actual readout is differentiated exactly once.
    This returns root-state bars for the future global aggregate, and does
    not call initial/input pullbacks or differentiate the hard codec.
    """
    root=common['root'];steps=common['steps']
    validate(base,owner,packet,root)
    if (type(steps) is not tuple or len(steps)!=4 or root.kind!='root'
            or common['frame'] is not steps[-1]):raise ValueError('Complete common-static chain')
    previous=root
    for m,f in enumerate(steps):
        validate(base,owner,packet,f)
        if (f.kind!='direct' or f.action!=m+1 or f.composed_tape is not root.composed_tape
                or f.actuator_tape['previous'].identity!=previous.output.identity):
            raise ValueError('Shared-root simultaneous generator path differs')
        previous=f
    bars=output_bars
    fw=np.zeros((1,16),dtype='<f8')
    hw=[np.zeros_like(w) for w in base.head_owner.weights]
    hb=[np.zeros_like(b) for b in base.head_owner.biases]
    tw=np.zeros_like(owner.text_owner.weight);tb=np.zeros_like(owner.text_owner.bias)
    nw=[np.zeros_like(w) for w in owner.weights];nb=[np.zeros_like(b) for b in owner.biases]
    local=[]
    for f in reversed(steps):
        p=act.pullback_continuous(base,packet,root.composed_tape,f.actuator_tape,bars,apply_readout=False)
        local.append(p);bars=p['previous_outputs'];fw+=p['feature_bar']
        tw+=p['text_weight'];tb+=p['text_bias']
        for m in range(4):hw[m]+=p['head_weights'][m];hb[m]+=p['head_biases'][m]
        for m in range(3):nw[m]+=p['numeric_weights'][m];nb[m]+=p['numeric_biases'][m]
    original=heads.pullback(base.head_owner,root.composed_tape.head_tape,
                            tuple(b[None,...] for b in bars))
    fw+=original['features']
    for m in range(4):hw[m]+=original['weights'][m];hb[m]+=original['biases'][m]
    rp=readout.pullback(root.composed_tape.readout_tape,fw)
    return {'head_weights':tuple(owned(x) for x in hw),'head_biases':tuple(owned(x) for x in hb),
        'text_weight':owned(tw),'text_bias':owned(tb),'numeric_weights':tuple(owned(x) for x in nw),
        'numeric_biases':tuple(owned(x) for x in nb),'readout_weights':rp['weights'],
        'state':rp['state'],'feature_bar':owned(fw),'local_returns':tuple(local),
        'root_readout_pullbacks':1,'initial_pullbacks':0,'input_pullbacks':0,
        'hard_reward_derivative':False}
