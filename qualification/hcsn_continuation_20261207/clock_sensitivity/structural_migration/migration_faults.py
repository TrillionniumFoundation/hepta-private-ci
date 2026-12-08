"""Migration-specific failures; distinct from the frozen cold-state faults module."""
import copy
import numpy as np
from capsule import save,write,sha

FAULTS={
    'missing_matched':'missing_required_state_or_parameter',
    'untied_input':'untied_input_drive',
    'untied_basis':'untied_feedback',
    'untied_head':'untied_head',
    'untied_normalizer':'untied_normalizer',
    'half_mass':'probability_or_eligibility_mass',
    'changed_geometry':'common_geometry_identity_changed',
}


def variant(contract,arrays,destination,name):
    contract=copy.deepcopy(contract);arrays={n:v.copy() for n,v in arrays.items()}
    first=next(m for m in contract['models'] if m['backend']=='hcsn');prefix=first['id']+'__'
    if name=='missing_matched':del arrays[prefix+'fast.matched']
    elif name=='untied_input':arrays[prefix+'params.input'][1,0]+=.01
    elif name=='untied_basis':
        arrays[prefix+'params.basis'][0,1,0]+=.01
        arrays[prefix+'params.recurrent']=arrays[prefix+'params.base_recurrent']+np.tensordot(
            arrays[prefix+'params.eta'],arrays[prefix+'params.basis'],axes=1)
    elif name=='untied_head':arrays[prefix+'head.weights'][0,0]+=.01
    elif name=='untied_normalizer':arrays[prefix+'head.scale'][0]*=2
    elif name=='half_mass':arrays[prefix+'fast.real'][:,:2]*=.5
    elif name=='changed_geometry':arrays[prefix+'geo.dx']*=1.01
    else:raise ValueError(name)
    anchor=save(destination/'capsule',contract,arrays);write(destination/'ANCHOR.json',anchor)
    return {'name':name,'expected_reason':FAULTS[name],'fresh_self_consistent_anchor_sha256':sha(destination/'ANCHOR.json')}
