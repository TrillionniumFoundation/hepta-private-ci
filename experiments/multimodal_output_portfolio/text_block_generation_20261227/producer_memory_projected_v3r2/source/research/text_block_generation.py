"""Actual root or one paid physical segment -> shared T -> four hard payloads.

Source-only primitive implementation, not a science runner, controller search,
new target gate or C0 objective. Direct and paid modes share the exact same
terminal composed/BlockOwner/compose path. No saved tree, head or feature can be
supplied at this entry; each call computes its own initialization and state.
"""
import re
import numpy as np
import natural400_adaptive_actor_core as core
import natural400_input as inp
import initial_walsh_field as initial
import learned_mass_readout as readout
import natural400_heads as heads
import natural400_learned_composed as composed
import natural400_media as media
import neural_media_codecs as codec
import qvi_batch as q
from natural400_common import checked, owned, finite_all
from natural400_kernel import FrozenInnovationKernel
from prefix_output_control import choose_cdf, _driven
import text_block as block
from text_block_budget import Budget, DIMENSIONS, cost

PROFILE = "natural400.one-segment-shared-text-generation.source-candidate.v1"
MODES = ("direct_T", "paid_state_T")
TICKS = 16
LABELS = ("missing", "input", "initial", "routing_state", "routing_readout",
    "kernel_actor_features", "innovation", "event_cdf", "driven", "physical_tick",
    "terminal_state", "terminal_composed", "block_forward", "block_validate",
    "compose", "hard_check")
PULLBACK_LABELS = ("block_pullback", "head_pullback", "feature_bar_sum", "readout_pullback")


def pure_operation_names():
    return tuple("T_"+mode+"_"+label for mode in MODES for label in LABELS+PULLBACK_LABELS)


def _specification(packet, mode):
    if mode not in MODES:
        raise ValueError("One separately reported direct/paid mode")
    selected = block.positions(packet)
    twork = block.work_for_positions(selected)
    spec = {
        'missing': cost(named_calls=1),
        'input': cost(named_calls=1,input_calls=1),
        'initial': cost(named_calls=1,initial_calls=1),
        'routing_state': cost(named_calls=1,state_word_calls=1),
        'routing_readout': cost(named_calls=1,readout_calls=1),
        'kernel_actor_features': cost(named_calls=1,actor_calls=1),
        'innovation': cost(named_calls=1,kernel_calls=1),
        'event_cdf': cost(named_calls=1,cdf_calls=1),
        'driven': cost(named_calls=1,driver_calls=1),
        'physical_tick': cost(named_calls=1,q_step_calls=1),
        'terminal_state': cost(named_calls=1,state_word_calls=1),
        'terminal_composed': cost(named_calls=1,readout_calls=1,four_head_calls=1),
        'block_forward': cost(named_calls=1,**{k:v for k,v in twork.items() if k in DIMENSIONS}),
        'block_validate': cost(named_calls=1,verification_calls=1),
        # The inherited codec enforces PAYLOAD_CAP on each returned payload.
        # Reserve its complete upper bound before composition, then record
        # actual bytes only after the full return has been retained.
        'compose': cost(named_calls=1,compose_calls=1,serialize_calls=4,decode_calls=4,
                        payload_bytes=4*codec.PAYLOAD_CAP),
        'hard_check': cost(named_calls=1,verification_calls=1),
    }
    order = ['missing','input','initial']
    if mode == 'paid_state_T':
        order += ['routing_state','routing_readout','kernel_actor_features',
                  'innovation','event_cdf','driven'] + ['physical_tick']*TICKS
    order += ['terminal_state','terminal_composed','block_forward','block_validate','compose','hard_check']
    required = cost()
    for label in order:
        for key in DIMENSIONS:
            required[key] += spec[label][key]
    return selected, spec, tuple(order), required


def plan(packet, *, mode):
    """Finite input-only operation inventory, not an actual work receipt."""
    selected, spec, order, required = _specification(packet,mode)
    return {'profile':PROFILE,'mode':mode,'selected_positions':selected,
        'ordered_primitive_labels':order,'per_primitive_reservations':spec,
        'required_resource_upper_bound':required,
        'new_calls_if_success':9 if mode=='direct_T' else 31,
        'payload_bytes_are_a_pre_entry_capacity_reservation':True,
        'actor_policy_is_not_consumed_for_action_selection':True,
        'whole_call_units_do_not_expand_all_machine_operations':True,
        'tariff_or_target_release_authorized':False}


def _same(a,b,label):
    if (type(a) is not np.ndarray or type(b) is not np.ndarray or a.dtype!=b.dtype
            or a.shape!=b.shape or a.tobytes(order='C')!=b.tobytes(order='C')):
        raise ValueError(label+' actual words changed')


def _matching_state(state, words):
    for name in ('boundary','active','age','escape'):
        _same(getattr(state,name),getattr(words,name),'Actual state/readout '+name)


def generate(base_owner, block_owner, embedding, packet, kernel, *, mode,
             physical_action, event_uniform, source_manifest_sha256, budget_caps, meter):
    """Exactly one new state-to-hard-output invocation, with no target input.

    paid_state_T consumes one PREDECLARED A/B action and one supplied F64 event
    draw. It is not the old floored-actor routing policy or an optimization loop.
    The actual old actor is called to obtain its unchanged kernel features;
    all its returned values and cost are retained even though its policy is not
    used. Its clock is the old reference feature, never the new budget balance.
    """
    if type(base_owner) is not core.Owner or type(block_owner) is not block.BlockOwner:
        raise TypeError('Frozen base owner plus independent shared block owner')
    base_owner.validate();block_owner.validate();media.validate_packet(packet)
    checked(embedding,(1,4,768),'Actual N=1 public encoder words')
    if type(kernel) is not FrozenInnovationKernel:
        raise TypeError('Exact fixed innovation kernel')
    kernel.check()
    if (type(source_manifest_sha256) is not str or
            re.fullmatch(r'[0-9a-f]{64}',source_manifest_sha256) is None
            or block_owner.source_manifest_sha256!=source_manifest_sha256
            or block_owner.base_owner_identity!=base_owner.identity):
        raise ValueError('Complete new profile and old owner binding')
    if mode=='direct_T':
        if physical_action is not None or event_uniform is not None:
            raise ValueError('Direct cannot consume or inherit a paid branch decision')
    elif mode=='paid_state_T':
        if (type(physical_action) is not int or physical_action not in (1,2)
                or type(event_uniform) is not float or not np.isfinite(event_uniform)
                or not 0<=event_uniform<1):
            raise ValueError('One explicit predeclared physical action and original draw')
    else:
        raise ValueError('Explicit independently computed comparison mode')
    selected,spec,order,required=_specification(packet,mode)
    budget=Budget(budget_caps);budget.preflight(required)
    delivered=[]

    def call(label,fn,*args,**kwargs):
        try:
            budget.begin(label,spec[label])
            meter.snapshot('T_'+mode+'_budget_before',budget.record())
            value=meter.call('T_'+mode+'_'+label,fn,*args,**kwargs)
            # Meter has retained the COMPLETE actual function return first.
            actual=None
            if label=='compose':
                actual=dict(spec[label])
                actual['payload_bytes']=sum(len(v) for v in value['payloads'])
            budget.complete(actual)
            delivered.append(label)
            meter.snapshot('T_'+mode+'_budget_after',budget.record())
            return value
        except BaseException as error:
            if not budget.failed:
                budget.fail({'type':type(error).__name__,'message':str(error)})
            meter.snapshot('T_'+mode+'_budget_failed_prefix',budget.record())
            raise

    partial=lambda row:meter.snapshot('T_'+mode+'_internal_partial',row)
    missing_row=call('missing',media.missing_fraction,packet)
    missing=owned(np.stack((missing_row,)))
    encoded,input_tape=call('input',inp.forward,base_owner.input_weights,embedding,missing)
    state,initial_tape=call('initial',initial.forward,base_owner.initial_weights,
        base_owner.body,encoded,base_owner.adapter,input_tape.embedding,input_tape.missing,
        source_manifest_sha256=source_manifest_sha256)
    origin_state=state
    routing=None;ticks=[]
    if mode=='paid_state_T':
        words=call('routing_state',readout.state_words,*state.arrays())
        features,rt=call('routing_readout',readout.forward,base_owner.readout_weights,words)
        _matching_state(state,words)
        actor=call('kernel_actor_features',core.actor,base_owner,features[:,:8],
                   features[:,8:],encoded,0,False)
        signal=call('innovation',kernel.evaluate,actor[0],physical_action)
        p=float(signal.probability_plus[0])
        selection=call('event_cdf',choose_cdf,(1.0-p,p),event_uniform)
        sign=-1 if selection['chosen']==0 else 1
        driven=call('driven',_driven,encoded,base_owner.driver_raw,physical_action,sign)
        for _ in range(TICKS):
            tick=call('physical_tick',q.step,base_owner.body,state,driven['driven'])
            ticks.append(tick);state=tick.state
            state.validate()
        routing={'readout':rt,'actor_return':actor,'signal':signal,'event':selection,
            'action':physical_action,'sign':sign,'driven':driven,
            'actor_policy_used_to_select_action':False,
            'reference_clock_is_not_actual_resource_budget':True}
    words=call('terminal_state',readout.state_words,*state.arrays())
    _matching_state(state,words)
    terminal=call('terminal_composed',composed.forward,base_owner.head_owner,
                  base_owner.readout_weights,words)
    # A closure keeps the retainer function itself out of generic request args.
    # Complete actual base owner, new weights, packet and composed tape remain
    # explicit arguments; no important scientific input is hidden in a path.
    def run_block(o,b,p,t):
        return block.forward(o,b,p,t,retain_partial=partial)
    bt=call('block_forward',run_block,base_owner,block_owner,packet,terminal)
    block_check=call('block_validate',block.validate_return,base_owner,packet,terminal,bt)
    outputs=(bt.text_output,)+tuple(a[0] for a in terminal.head_tape.outputs[1:])
    for m in range(1,4):
        _same(outputs[m],terminal.head_tape.outputs[m][0],'Nontext head '+str(m))
    emitted=call('compose',media.compose,packet,outputs)
    hard_check=call('hard_check',block.verify_emitted,packet,bt,emitted)
    result={'profile':PROFILE,'mode':mode,'source_manifest_sha256':source_manifest_sha256,
        'base_owner_identity':base_owner.identity,'block_owner_identity':block_owner.identity,
        'kernel_identity':kernel.source_id,'packet':packet,'embedding':input_tape.embedding,
        'input_tape':input_tape,'initial_tape':initial_tape,'initial_state':origin_state,
        'routing':routing,'physical_steps':tuple(ticks),'terminal_state':state,
        'terminal_composed':terminal,'block_tape':bt,'block_validation':block_check,
        'outputs':outputs,'emitted':emitted,'hard_check':hard_check,
        'budget':budget.record(),'ordered_delivered_operations':tuple(delivered),
        'expected_plan':{'order':order,'resource_upper_bound':required},
        'new_C0_VJP_FD_target_encoder_calls':0,'new_foundation_encoder_calls':0,
        'ordinary_input_bridge_was_computed':True,
        'old_core_Tree_or_work_used':False,'tariff_admitted':False,
        'actual_cohort_complete_and_durable_claimed':False,'target_release_authorized':False,
        'quality_or_adoption_claimed':False}
    meter.snapshot('T_'+mode+'_complete_actual_return',result)
    if tuple(delivered)!=order or len(ticks)!=(TICKS if mode=='paid_state_T' else 0):
        raise ValueError('Actual complete primitive matrix differs from fixed plan')
    base_owner.validate();block_owner.validate();kernel.check();media.validate_packet(packet)
    return result


def pullback_terminal_continuous(base_owner, packet, generated, output_bars, *, meter):
    """Local continuous VJP: new residual+base heads, then ONE readout pullback.

    It returns the four complete terminal-state bars for an existing physical
    reverse chain. Initial/input aggregation, action-law bars, C0 and hard-risk
    training are deliberately NOT implemented or certified by this helper.
    """
    if type(generated) is not dict or generated.get('profile')!=PROFILE:
        raise ValueError('Actual new generation return, never an old Tree')
    mode=generated['mode'];tape=generated['terminal_composed'];bt=generated['block_tape']
    block.validate_return(base_owner,packet,tape,bt)
    if type(output_bars) is not tuple or len(output_bars)!=4:
        raise ValueError('Complete four-head continuous cotangents')
    for m,d in enumerate(heads.DIMENSIONS):
        checked(output_bars[m],(1,64,257) if m==0 else (1,d),'Continuous head cotangent')
        if np.any(np.abs(output_bars[m]) > 2.0**20):
            raise ValueError('Explicit bounded research cotangent domain')
    prefix='T_'+mode+'_'
    extra=meter.call(prefix+'block_pullback',block.pullback_affine,bt,output_bars[0])
    hp=meter.call(prefix+'head_pullback',heads.pullback,base_owner.head_owner,tape.head_tape,output_bars)
    def combine(a,b):
        checked(a,(1,16),'Base head feature bar');checked(b,(1,16),'Residual feature bar')
        result=owned(a+b);finite_all((result,));return result
    feature_bar=meter.call(prefix+'feature_bar_sum',combine,hp['features'],extra['additional_features'])
    rp=meter.call(prefix+'readout_pullback',readout.pullback,tape.readout_tape,feature_bar)
    return {'base_head_weights':hp['weights'],'base_head_biases':hp['biases'],
        'block_weight':extra['weight'],'block_bias':extra['bias'],
        'readout_weights':rp['weights'],'terminal_state':rp['state'],
        'base_feature_bar':hp['features'],'additional_feature_bar':extra['additional_features'],
        'combined_feature_bar':feature_bar,'readout_pullbacks':1,
        'full_global_NDU_gradient_claimed':False,'hard_codec_gradient_claimed':False,
        'forward_budget_does_not_include_this_separate_reverse_work':True}
