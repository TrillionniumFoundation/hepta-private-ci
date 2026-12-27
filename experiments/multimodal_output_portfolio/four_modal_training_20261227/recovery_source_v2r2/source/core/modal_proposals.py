"""One bounded simultaneous proposal; adoption requires a NEW full hard table.

Directions may come from a labelled continuous surrogate or an explicitly
finite hard-output search. Neither is silently declared the hard NDU gradient.
No target reader, optimizer, sampling, model call or automatic adoption lives
here. All old23 blocks, beta, masks and preference mapping stay fixed.
"""
import math
import numpy as np
import text_block as text
import modal_actuators as actuator
import visible_modal_critic as critic
from natural400_common import checked,owned,seal

PROVENANCE=('continuous_surrogate_VJP','preregistered_finite_direction')
NAMES=('T_weight','T_bias','I_weight','I_bias','A_weight','A_bias',
       'V_weight','V_bias','modal_drive','critic_weight','critic_bias')


def arrays(owner,control):
    owner.validate();control.validate()
    if control.actuator_identity!=owner.identity:raise ValueError('One joint current owner')
    return dict(zip(NAMES,(owner.text_owner.weight,owner.text_owner.bias,
        owner.weights[0],owner.biases[0],owner.weights[1],owner.biases[1],
        owner.weights[2],owner.biases[2],owner.drive_raw,control.weight,control.bias)))


def propose(base,owner,control,directions,*,step,proposal_source,proposal_source_sha256,retain):
    """Project every new block together, preserving the original solver inputs.

    One fixed step, no adaptive retry/line search. Direction entries are
    bounded by1; box clipping is part of the proposed algorithm and reported.
    Full hard generation must be repeated even for apparently disjoint edits.
    """
    base.validate();current=arrays(owner,control)
    if (type(directions) is not dict or set(directions)!=set(NAMES)
            or type(step) is not float or not math.isfinite(step) or not 0<step<=1/16
            or proposal_source not in PROVENANCE or not callable(retain)
            or type(proposal_source_sha256) is not str or len(proposal_source_sha256)!=64
            or any(c not in '0123456789abcdef' for c in proposal_source_sha256)):
        raise ValueError('Preregistered finite complete direction/source/step')
    result={};changes=[]
    for name in NAMES:
        direction=directions[name];checked(direction,current[name].shape,name+' direction')
        if np.any(np.abs(direction)>1):raise ValueError('Fixed bounded direction domain')
        bound=16.0 if name=='modal_drive' else 4.0
        raw=owned(current[name]+step*direction)
        receipt=retain({'phase':'raw_joint_block_proposal','name':name,'old':current[name],
            'direction':direction,'step':step,'raw_return':raw,'bound':bound})
        if type(receipt) is not dict or receipt.get('durable') is not True:
            raise ValueError('Actual raw proposal return must be retained before projection')
        projected=owned(np.clip(raw,-bound,bound));result[name]=projected
        projection_receipt=retain({'phase':'projected_joint_block_return','name':name,'projected':projected})
        if type(projection_receipt) is not dict or projection_receipt.get('durable') is not True:
            raise ValueError('Actual projected return must be durably retained')
        changes.append({'name':name,'clipped_words':int(np.count_nonzero(raw.view(np.uint64)!=projected.view(np.uint64))),
            'changed_words':int(np.count_nonzero(current[name].view(np.uint64)!=projected.view(np.uint64)))})
    t=text.make_owner(base,result['T_weight'],result['T_bias'],beta=owner.beta,
                      source_manifest_sha256=owner.source_manifest_sha256)
    new=actuator.make_owner(base,t,tuple(result[x+'_weight'] for x in ('I','A','V')),
        tuple(result[x+'_bias'] for x in ('I','A','V')),result['modal_drive'],
        source_manifest_sha256=owner.source_manifest_sha256,beta=owner.beta)
    new_control=critic.make_owner(base,new,result['critic_weight'],result['critic_bias'])
    returned={'old_actuator_identity':owner.identity,'old_critic_identity':control.identity,
        'actuator':new,'critic':new_control,'step':step,'proposal_source':proposal_source,
        'proposal_source_sha256':proposal_source_sha256,'changes':tuple(changes),
        'direction_identity':seal('ndu.modal4.proposal.direction.v1',tuple((n,directions[n]) for n in NAMES)),
        'full_new_hard_generation_required':True,'old_hard_G_M_cache_reusable':False,
        'hard_NDU_gradient_claimed':False,'automatic_adoption':False,
        'source_only_no_scientific_success_claim':True}
    final_receipt=retain({'phase':'complete_simultaneous_proposal','returned':returned})
    if type(final_receipt) is not dict or final_receipt.get('durable') is not True:
        raise ValueError('No completed proposal without a durable complete return')
    return returned
