"""Narrow Q147 derivation from the verified R3 parent; Python reference only.

The original ParentBundle identity is preserved. A derived candidate is accepted
only through exact Q words and whole protected-body equality, never by a supplied
candidate SHA alone. No model inference occurs during artifact preparation.
"""
import gzip
import hashlib
import json
import math
import struct
from artifact_binding import ParentBundle,one_gzip
from semantic_policy import parent_reference_code,verify_loaded_program
from semantic_taps import parse_json
from exact_f32_round import lift_f32_word_to_f64

PROGRAM='9504b90af0e78a8972dc3d5948e1ade93d733e38467fa2e1d40e3f9248559e29'

def need(ok,why):
    if not ok:raise ValueError(why)

def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def check_shape(model):
    need(type(model) is dict and type(model.get('network')) is dict,'original model schema')
    n=model['network']
    need(type(n['w2']) is list and len(n['w2'])==4 and
         all(type(row) is list and len(row)==48 for row in n['w2'])
         and type(n['b2']) is list and len(n['b2'])==4,'original 4x48+bias head')
    return n

def protected_bytes(model):
    n=check_shape(model);copy=dict(model);network=dict(n)
    network['w2']=[None,None,None,n['w2'][3]]
    network['b2']=[None,None,None,n['b2'][3]]
    copy['network']=network
    return encoded(copy)

def qwords(raw):
    need(type(raw) is bytes and len(raw)==588,'one whole147 F32 word vector')
    words=struct.unpack('<147I',raw)
    need(all((w>>23)&255!=255 for w in words),'finite Q147 words')
    return words

def patch_exact_q(bundle,raw_q):
    need(type(bundle) is ParentBundle,'exact source and whole original R3 parent')
    original=parse_json(one_gzip(bundle.model_gzip,1<<20))
    protected=protected_bytes(original);n=check_shape(original);words=qwords(raw_q)
    for block in range(3):
        for j in range(48):
            n['w2'][block][j]=struct.unpack('<f',struct.pack('<I',words[49*block+j]))[0]
        n['b2'][block]=struct.unpack('<f',struct.pack('<I',words[49*block+48]))[0]
    need(protected_bytes(original)==protected,'complete protected model unchanged')
    plain=encoded(original);need(len(plain)<=1<<20,'bounded derived model')
    packed=gzip.compress(plain,compresslevel=6,mtime=0)
    need(one_gzip(packed,1<<20)==plain,'derived gzip complete byte equality')
    validate_derived(bundle,packed,raw_q)
    return packed

def validate_derived(bundle,candidate_gzip,raw_q):
    need(type(bundle) is ParentBundle,'the original whole model remains bound')
    original=parse_json(one_gzip(bundle.model_gzip,1<<20))
    candidate=parse_json(one_gzip(candidate_gzip,1<<20));n=check_shape(candidate);words=qwords(raw_q)
    need(protected_bytes(original)==protected_bytes(candidate),'all non-Q fields and B49 exact identity')
    for block in range(3):
        for j in range(49):
            value=n['w2'][block][j] if j<48 else n['b2'][block]
            need(type(value) is float and math.isfinite(value),'actual JSON finite Q word')
            actual=struct.unpack('<Q',struct.pack('<d',value))[0]
            need(actual==lift_f32_word_to_f64(words[49*block+j]),'exact signed F32 word lifted to parent F64')
    return candidate,{'original_parent':pin(bundle.model_gzip),'derived_parent':pin(candidate_gzip),
        'source_sha256':bundle.source_sha256,'Q147_F32':pin(raw_q),
        'protected_non_Q':pin(protected_bytes(candidate)),'Q_coordinates_checked':147,
        'B49_original_bits_preserved':True,'whole_network_converted_to_F32':False,
        'actual_execution_dtype':'original NumPy F64','new_Q_parameter_grid':'F32',
        'native_owner_verified':False}

def build_actual_joint_reference(np,bundle,candidate_gzip,raw_q):
    """B only: instantiate the original source with the uniquely derived model."""
    verify_loaded_program(PROGRAM)
    model,receipt=validate_derived(bundle,candidate_gzip,raw_q)
    code=parent_reference_code(bundle)
    legacy={'np':np,'__name__':'q147_joint_reference_legacy'};exec(code[0],legacy)
    joint={'np':np,'legacy_public_features':legacy['public_features'],'__name__':'q147_joint_reference_task'}
    exec(code[1],joint)
    deploy={'np':np,'public_features':joint['public_features'],'__name__':'q147_joint_reference_deploy'}
    exec(code[2],deploy)
    policy=deploy['NumpyPolicy'](model)
    return policy,receipt
