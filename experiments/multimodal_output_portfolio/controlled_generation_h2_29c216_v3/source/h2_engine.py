"""Target-free current-parent H2 physical/raw generation.

Each nonroot trace starts at the actual parent400. Fixed16ticks then one
current readout/head produce a candidate; alpha1/2 blends selected RAW words.
Offline full support enumeration is separately priced/accounted from paths.
"""
import numpy as np
import qvi_batch as q
import natural400_adaptive_actor_core as core
import natural400_learned_composed as composed
import natural400_media as media
import modal_execution as old
import modal_actuators as actuator
from natural400_kernel import FrozenInnovationKernel
from natural400_common import owned,seal
from modal_recording import cost,codec_hooks
import h2_contract as C
import h2_raw as raw
import h2_budget as budget
import h2_critic as critic


def _node_id(n):
    meta=(C.PROFILE,n['base_identity'],n['actuator_identity'],n['packet_identity'],n['path'],
        n['parent_identity'],n['composed'].identity,n['raw']['identity'],
        None if n['trace'] is None else core.trace_id(n['trace']),
        None if n['candidate'] is None else n['candidate']['identity'],
        None if n['blend'] is None else n['blend']['identity'])
    arrays=(('encoded',n['encoded']),)+tuple(zip(('boundary','active','age','escape'),n['state'].arrays()))
    if n['routing'] is not None:
        r=n['routing'];s=r['signal'];meta+=(s.owner.source_id,r['action'],r['sign'],r['reference_clock_depth'],r['event_template'])
        arrays+=(('event_features',r['actor_features']),('event_raw',s.raw),('event_p',s.probability_plus))
        arrays+=tuple(('drive_'+k,r['driven'][k]) for k in ('raw','offset','driven'))
    return seal('h2-node:'+repr(meta),arrays)


def validate_node(base,owner,packet,n,parent=None):
    if type(n) is not dict or n.get('profile')!=C.PROFILE:raise TypeError('Explicit new H2 node')
    C.path(n['path']);base.validate();owner.validate();media.validate_packet(packet)
    n['state'].validate();raw.validate(n['raw']);composed.validate(base.head_owner,base.readout_weights,n['composed'])
    if (n['base_identity']!=base.identity or n['actuator_identity']!=owner.identity or n['packet_identity']!=packet.identity
        or n['raw']['base_identity']!=base.identity or n['raw']['actuator_identity']!=owner.identity
        or n['raw']['packet_identity']!=packet.identity or n['raw']['path']!=n['path'] or n['identity']!=_node_id(n)):
        raise ValueError('Actual current node/owner/raw binding')
    for key,value in zip(('boundary','active','age','escape'),n['state'].arrays()):
        core._same_words(value,getattr(n['composed'].readout_tape.state,key),'Current physical readout')
    if not n['path']:
        if any(n[k] is not None for k in ('parent_identity','trace','candidate','blend','routing')):
            raise ValueError('Root has only input/common preparation')
    else:
        r=n['routing'];trace=n['trace'];mode,sign=n['path'][-1]
        if (len(trace.steps)!=16 or r['action']!=mode or r['sign']!=sign
            or r['reference_clock_depth']!=len(n['path'])-1 or r['event_template']!=C.LAW_TEMPLATE[mode]
            or r['signal'].action!=C.LAW_TEMPLATE[mode]):raise ValueError('Actual current-parent16tick branch')
        r['signal'].owner.check();core._same_words(trace.parameters,base.body,'Frozen physical parameters')
        core._same_words(trace.inputs,np.broadcast_to(r['driven']['driven'],(16,1,5)),'Actual held drive')
        core._same_state(trace.state(16),n['state'],'Actual terminal physical state')
        actuator.validate_return(base,packet,n['composed'],n['candidate']);raw.validate_blend(n['blend'])
        if (n['blend']['output']['identity']!=n['raw']['identity']
            or n['candidate']['owner'].identity!=owner.identity
            or n['blend']['candidate_identity']!=n['candidate']['identity']
            or n['blend']['source_composed_identity']!=n['composed'].identity):
            raise ValueError('Actual current candidate and complete blend')
        if parent is not None:
            validate_node(base,owner,packet,parent)
            if (n['path'][:-1]!=parent['path'] or n['parent_identity']!=parent['identity']
                or n['blend']['parent_identity']!=parent['raw']['identity']):raise ValueError('Same actual parent raw/state')
            core._same_state(trace.initial,parent['state'],'Trace begins at THIS parent')
            core._same_words(n['encoded'],parent['encoded'],'Same input mapping')
            core._same_words(r['actor_features'][:,:8],parent['composed'].head_tape.features[:,:8],'Current kernel features')
            core._same_words(r['actor_features'][:,8:13],parent['encoded'],'Kernel input source')
    return n


def _node(base,owner,packet,path,parent,encoded,state,ct,output,trace=None,candidate=None,blend=None,routing=None):
    n={'profile':C.PROFILE,'base_identity':base.identity,'actuator_identity':owner.identity,
       'packet_identity':packet.identity,'path':path,'parent_identity':None if parent is None else parent['identity'],
       'encoded':encoded,'state':state,'composed':ct,'raw':output,'trace':trace,'candidate':candidate,'blend':blend,'routing':routing}
    n['identity']=_node_id(n)
    return n


def prepare_root(base,owner,embedding,packet,*,recorder):
    original=old.prepare_root(base,owner,embedding,packet,recorder=recorder)
    common=old.common_static(base,owner,packet,original,recorder=recorder)
    current=recorder.call('h2.raw_root',cost(),raw.root_from_actual,base,owner,packet,common);raw.validate(current)
    n=_node(base,owner,packet,(),None,original.encoded,original.state,original.composed_tape,current)
    receipt=recorder.snapshot('h2.complete_node',n);validate_node(base,owner,packet,n)
    value={'node':n,'original_root':original,'common':common,'node_receipt':receipt}
    reference=recorder.snapshot('h2.complete_root_bundle',value)
    return dict(value,root_return_receipt=reference)


def decision(base,owner,control,packet,kernel,node,slots,*,recorder):
    validate_node(base,owner,packet,node);C.path(node['path'],terminal=False)
    view=budget.view(node['path'],slots);allowed=budget.allowed(node['path'],slots)
    ct=recorder.call('h2.visible_critic',cost(critic=1,scalar_multiply=115,scalar_add=115,sigmoid=5),
                    critic.forward,base,owner,control,packet,node,view);critic.validate(ct)
    p=recorder.call('h2.routing_policy',cost(routing_policy=1),critic.policy,ct,allowed);critic.validate_policy(p,ct)
    f=node['composed'].head_tape.features
    actor=recorder.call('h2.kernel_reference_features',cost(actor=1),core.actor,base,f[:,:8],f[:,8:],
                        node['encoded'],len(node['path']),False)
    laws=tuple(recorder.call('h2.event_law.%d'%m,cost(kernel=1),kernel.evaluate,actor[0],C.LAW_TEMPLATE[m]) for m in C.MODES)
    result={'node_identity':node['identity'],'path':node['path'],'budget':view,'allowed':allowed,
        'critic':ct,'policy':p,'actor_return':actor,'signals':laws,'kernel_clock':'old-depth/2-and-remaining(depth)/CAP',
        'kernel_clock_is_not_actual_remaining_budget':True,'target_reads':0}
    receipt=recorder.snapshot('h2.complete_decision',result)
    return result,receipt


def child(base,owner,packet,parent,choice,mode,sign,*,recorder):
    validate_node(base,owner,packet,parent);C.path(parent['path'],terminal=False)
    path=parent['path']+((mode,sign),);C.path(path)
    if choice['node_identity']!=parent['identity'] or choice['path']!=parent['path']:raise ValueError('Same parent decision')
    signal=choice['signals'][mode]
    drive=recorder.call('h2.drive',cost(scalar_multiply=5,scalar_add=10,tanh=5),old._drive,
                        parent['encoded'],owner.drive_raw,mode,sign)
    state=parent['state'].copy();steps=[]
    for tick in range(16):
        step=recorder.call('h2.q_step.%d'%tick,cost(q_step=1),q.step,base.body,state,drive['driven'])
        steps.append(step);state=step.state;state.validate()
    trace=q.Rollout(owned(base.body),owned(np.broadcast_to(drive['driven'],(16,1,5))),parent['state'].copy(),steps)
    ct=old._compose_state(base,state,recorder);positions=actuator.selected_positions(packet,mode,0);n=len(positions)
    work=(cost(actuator=1,scalar_multiply=1598*n,scalar_add=1598*n) if mode==0 else
          cost(actuator=1,scalar_multiply=19*n,scalar_add=20*n,tanh=n))
    def produce(b,o,p,t,m):return raw.candidate(b,o,p,t,m,retain_partial=lambda v:recorder.snapshot('h2.candidate_partial',v))
    candidate=recorder.call('h2.current_candidate',work,produce,base,owner,packet,ct,mode)
    recorder.call('h2.candidate_validate',cost(),actuator.validate_return,base,packet,ct,candidate)
    width=94*n if mode==0 else n
    def combine(b,o,p,previous,t,c,path):
        return raw.blend(b,o,p,previous,t,c,path,retain_partial=lambda v:recorder.snapshot('h2.blend_partial',v))
    combined=recorder.call('h2.raw_blend',cost(scalar_multiply=width,scalar_add=2*width,tanh=0 if mode==0 else width),
                          combine,base,owner,packet,parent['raw'],ct,candidate,path);raw.validate(combined['output'])
    route={'signal':signal,'actor_features':choice['actor_return'][0],'action':mode,'sign':sign,'driven':drive,
        'reference_clock_depth':len(parent['path']),'event_template':C.LAW_TEMPLATE[mode]}
    node=_node(base,owner,packet,path,parent,parent['encoded'],state,ct,combined['output'],trace,candidate,combined,route)
    receipt=recorder.snapshot('h2.complete_node',node);validate_node(base,owner,packet,node,parent)
    return node,receipt


def emit(base,owner,packet,node,*,recorder):
    validate_node(base,owner,packet,node)
    with codec_hooks(recorder):result=recorder.call('h2.compose',cost(compose=1),media.compose,packet,node['raw']['outputs'])
    envelope={'node_identity':node['identity'],'path':node['path'],'output_identity':node['raw']['identity'],
              'emitted':result,'target_accesses':0,'hard_gradient':False}
    receipt=recorder.snapshot('h2.complete_hard_output',envelope)
    if result['observation_identity']!=packet.identity or result['target_accesses']!=0 or len(result['payloads'])!=4:
        raise ValueError('All four original codec returns')
    # Candidate TextTape predates blending; old verify_emitted cannot apply.
    return dict(envelope,receipt=receipt)


def generate_row(base,owner,control,embedding,packet,kernel,*,recorder,emit_all=True):
    if type(kernel) is not FrozenInnovationKernel:raise TypeError('Original fixed conditional kernel')
    kernel.check();slots=len(actuator.selected_positions(packet,0,0))
    if slots!=4 or recorder.limits!=budget.offline_limits(slots,emit=emit_all):raise ValueError('Prior complete per-row work')
    root=prepare_root(base,owner,embedding,packet,recorder=recorder)
    nodes={():root['node']};receipts={():root['node_receipt']};decisions={};decision_receipts={};emissions={}
    for path in C.all_paths():
        n=nodes[path]
        if emit_all:emissions[path]=emit(base,owner,packet,n,recorder=recorder)
        if len(path)==2:continue
        decisions[path],decision_receipts[path]=decision(base,owner,control,packet,kernel,n,slots,recorder=recorder)
        for mode in C.MODES:
            for sign in C.SIGNS:
                offspring,r=child(base,owner,packet,n,decisions[path],mode,sign,recorder=recorder)
                nodes[offspring['path']],receipts[offspring['path']]=offspring,r
    index={'profile':C.PROFILE,'packet_identity':packet.identity,'base_identity':base.identity,
        'actuator_identity':owner.identity,'critic_identity':control.identity,'kernel_source_id':kernel.source_id,
        'nodes':tuple((p,nodes[p]['identity'],receipts[p]) for p in C.all_paths()),
        'decisions':tuple((p,decisions[p]['critic']['identity'],decisions[p]['policy']['identity'],decision_receipts[p])
                          for p in C.all_paths() if len(p)<2),
        'root_bundle_reference':root['root_return_receipt'],
        'emissions':tuple((p,emissions[p]['receipt']) for p in C.all_paths()) if emit_all else (),
        'geometry':{'states':73,'paid_edges':72,'ticks':1152,'decisions':9,'C0_per_objective':36},
        'hard_emission_requested':emit_all,'target_reads':0,
        'return_layout':'private live row plus complete root/node/decision/emission graph references; no whole-tree re-encoding'}
    index['identity']=seal('h2-row-index:'+repr(index),());recorder.snapshot('h2.complete_row_index',index)
    if recorder.reserved!=recorder.limits or recorder.returned_work!=recorder.limits or recorder.failed:
        raise ValueError('Full actual work differs from its predeclared vector')
    return {'identity':index['identity'],'index':index,'packet':packet,'root':root,
            'nodes':nodes,'decisions':decisions,'emissions':emissions,'slots':slots}


def validate_graph(base,owner,control,row):
    if tuple(row['nodes'])!=C.all_paths() or len(row['decisions'])!=9:raise ValueError('Complete H2 breadth-first topology')
    index=row['index'];bare={k:v for k,v in index.items() if k!='identity'}
    if (row['identity']!=index['identity'] or index['identity']!=seal('h2-row-index:'+repr(bare),())
        or index['base_identity']!=base.identity or index['actuator_identity']!=owner.identity
        or index['critic_identity']!=control.identity or index['packet_identity']!=row['packet'].identity
        or tuple((p,row['nodes'][p]['identity']) for p in C.all_paths())!=tuple((p,ident) for p,ident,_ in index['nodes'])
        or tuple(row['decisions'])!=tuple(p for p in C.all_paths() if len(p)<2)
        or row['slots']!=4):raise ValueError('Complete current graph and original capture index')
    origin=row['root']['original_root'];common=row['root']['common'];root=row['nodes'][()]
    old.validate(base,owner,row['packet'],origin);origin.input_tape.validate();origin.initial_tape.validate()
    if common['root'] is not origin or common['frame'] is not common['steps'][-1]:raise ValueError('Actual common root chain')
    if root['raw']['origin']!=common['frame'].identity or root['composed'].identity!=origin.composed_tape.identity:
        raise ValueError('Original head/root residual binding')
    previous=origin
    if len(common['steps'])!=4:raise ValueError('Complete four-block root prefix')
    for mode,frame in enumerate(common['steps']):
        old.validate(base,owner,row['packet'],frame)
        if (frame.action!=mode+1 or frame.composed_tape is not origin.composed_tape
            or frame.actuator_tape['previous'].identity!=previous.output.identity
            or frame.input_tape is not origin.input_tape or frame.initial_tape is not origin.initial_tape):
            raise ValueError('Root prefix source and previous-output chain')
        core._same_state(frame.state,root['state'],'No physical drift hidden in the common root prefix')
        previous=frame
    core._same_state(root['state'],origin.state,'Root initial state');core._same_words(root['encoded'],origin.encoded,'Root encoded')
    core._same_words(origin.input_tape.output,origin.encoded,'Actual input return')
    core._same_words(origin.initial_tape.encoded,origin.encoded,'Actual initialization input')
    core._same_words(origin.initial_tape.body,base.body,'Initialization body')
    core._same_words(origin.initial_tape.adapter,base.adapter,'Initialization adapter')
    core._same_words(origin.initial_tape.embedding,origin.input_tape.embedding,'Same initial embedding')
    core._same_words(origin.initial_tape.missing,origin.input_tape.missing,'Same initial missing mask')
    core._same_state(origin.initial_tape.state,root['state'],'Original initialization output')
    for path in C.all_paths():
        parent=None if not path else row['nodes'][path[:-1]];validate_node(base,owner,row['packet'],row['nodes'][path],parent)
        if len(path)<2:
            choice=row['decisions'][path];critic.validate_policy(choice['policy'],choice['critic'])
            if choice['node_identity']!=row['nodes'][path]['identity'] or choice['critic']['owner'].identity!=control.identity:
                raise ValueError('Current shared critic binding')
            if (choice['path']!=path or choice['budget']!=budget.view(path,row['slots'])
                or choice['allowed']!=budget.allowed(path,row['slots'])
                or choice['critic']['node_identity']!=choice['node_identity']
                or choice['critic']['budget']!=choice['budget']
                or index['decisions'][tuple(row['decisions']).index(path)][:3]!=
                   (path,choice['critic']['identity'],choice['policy']['identity'])):
                raise ValueError('Same current decision and separate actual-budget tape')
            af=choice['actor_return'][0];current=row['nodes'][path]
            core._same_words(af[:,:8],current['composed'].head_tape.features[:,:8],'Current actor feature source')
            core._same_words(af[:,8:13],current['encoded'],'Fixed input feature source')
            core._same_words(af[:,13:],np.asarray([[len(path)/2,core.remaining(len(path))/core.CAP]],dtype='<f8'),
                             'Original reference clock, not actual resource balances')
            for mode in C.MODES:
                signal=choice['signals'][mode];signal.owner.check()
                if signal.owner.source_id!=index['kernel_source_id'] or signal.action!=C.LAW_TEMPLATE[mode]:
                    raise ValueError('Same original kernel and declared event template')
                for sign in C.SIGNS:
                    if row['nodes'][path+((mode,sign),)]['routing']['signal'] is not choice['signals'][mode]:
                        raise ValueError('Both signs use the same issued event-law tape')
    return row
