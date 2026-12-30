"""Prespecified shared root exposure: exact dyadic parameters, never a trained head."""
from fractions import Fraction as F
from hashlib import sha256
import json
PROFILE = 'ndu.fixed-W.root-exposure.TAIV.sparse-two-flow.v1'
SCHEMA = PROFILE + '.root-exposure-input'
FIELDS = {'schema','parameterization','modal_order','denominator','numerators',
          'shared_across_both_rows','chosen_before_current_target_release','parameter_updates_here'}

def parameters(value):
    if type(value) is not dict or set(value) != FIELDS:
        raise ValueError('Exact root exposure input schema')
    if (value['schema'] != SCHEMA or value['parameterization'] != 'prespecified-shared-dyadic-simplex'
        or value['modal_order'] != ['text','audio','image','video']
        or value['shared_across_both_rows'] is not True
        or value['chosen_before_current_target_release'] is not True
        or type(value['parameter_updates_here']) is not int or value['parameter_updates_here'] != 0):
        raise ValueError('Explicit shared, target-free prespecified root parameters; no update')
    d, ns = value['denominator'], value['numerators']
    if (type(d) is not int or not 16 <= d <= 1 << 20 or d & (d-1)
        or type(ns) is not list or len(ns) != 4
        or any(type(n) is not int or n < d//16 or n > d for n in ns) or sum(ns) != d):
        raise ValueError('Interior common dyadic simplex, each alpha >= 1/16; finite input')
    return tuple(F(n,d) for n in ns)

def source_identity(value):
    parameters(value)
    return sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()+b'\n').hexdigest()

def record(value):
    return {'schema':PROFILE+'.root-exposure-record','input':value,
            'source_sha256':source_identity(value),'portfolio':parameters(value),
            'root_action':'ROOT','continuation_actions':('U','TA','IV'),
            'fixed_external_mu':(F(1,2),F(1,2)),
            'new_dynamic_reverse_calls':0,'nonzero_gradient_actual':None,
            'frozen_BFD_last_flow_quality_seed_zero_not_reclassified':True}
