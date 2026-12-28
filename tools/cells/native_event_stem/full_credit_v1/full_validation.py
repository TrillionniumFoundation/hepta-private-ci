"""Whole-output equality and preregistered full-gradient numerical qualification."""
import math
import numpy as np
from full_contract import *


def expected_words(result,n):
    words=[0]*FULL_OUTPUT_WORDS
    words[:HEADER_WORDS]=[FULL_VERSION,n,D,L,INPUT,HEADS,PARAMETERS,40]
    for t,event in enumerate(result['trace']):
        at=HEADER_WORDS+t*TRACE_WORDS
        flat=[v for station in event[0] for v in station]+event[1]+event[2]
        if len(flat)!=TRACE_WORDS:raise ValueError('trace extent mismatch')
        words[at:at+TRACE_WORDS]=flat
    words[OUTPUT_WORDS-STATE_WORDS:OUTPUT_WORDS]=result['state']
    words[FULL_GRAD_START:INITIAL_ADJOINT_START]=result['gradient']
    words[INITIAL_ADJOINT_START:INPUT_ADJOINT_START]=result['initial_adjoint']
    flat=[v for row in result['input_adjoint'] for v in row]
    words[INPUT_ADJOINT_START:INPUT_ADJOINT_START+len(flat)]=flat
    words[FULL_LOSS_AT]=result['loss']
    return words


def compare_full(got,integer,real,n,scope,ordinary):
    expected=expected_words(integer,n)
    for i,(left,right) in enumerate(zip(expected,got['words'])):
        if left!=right:raise AssertionError(f'bit mismatch at output word {i}: expected={left},actual={right}')
    checks={}
    for name in ('gradient','initial_adjoint','input_adjoint'):
        native=np.asarray(got[name],dtype=np.float64)/Q
        ref=np.asarray(real[name],dtype=np.float64)
        error=np.abs(native-ref);bound=FULL_GRAD_ABS+FULL_GRAD_REL*np.abs(ref)
        ratio=float(np.max(error/bound))
        checks[name]={'maximum_absolute_error':float(np.max(error)),
                      'maximum_acceptance_ratio':ratio,'coordinates':int(ref.size)}
        if ratio>1:raise AssertionError(f'{name} native/continuous tolerance exceeded: {ratio}')
    blocks={};g=np.asarray(got['gradient'],dtype=np.float64)/Q;r=np.asarray(real['gradient'],dtype=np.float64)
    for name,spec in parameter_blocks().items():
        start=spec['start'];stop=start+spec['words'];norm=float(np.linalg.norm(r[start:stop]))
        native_norm=float(np.linalg.norm(g[start:stop]));absolute=float(np.linalg.norm(g[start:stop]-r[start:stop]))
        relative=absolute/norm if norm else None
        selected=scope=='all' or name.startswith('head.')
        apply=bool(ordinary and selected and norm>NONTRIVIAL_BLOCK_NORM)
        blocks[name]={'reference_l2':norm,'native_l2':native_norm,'absolute_l2':absolute,
                      'relative_l2':relative,'nontriviality_gate_applied':apply}
        if apply and (native_norm==0 or relative>BLOCK_REL_L2):
            raise AssertionError(f'nontrivial full-gradient block {name} failed: {blocks[name]}')
        if not selected and (native_norm!=0 or norm!=0):raise AssertionError('head slice produced non-head gradient')
    if scope=='heads':
        if any(got['initial_adjoint']) or any(v for row in got['input_adjoint'] for v in row):
            raise AssertionError('head slice published state or feature adjoints')
    return {'bitexact_scalar_checks':FULL_OUTPUT_WORDS,'continuous_checks':checks,
            'blocks':blocks,'native_loss_q40_decimal':str(got['loss']),
            'continuous_loss':float(real['loss']),'integer_domain_maxima_q40_decimal':{
                k:str(v) for k,v in integer['maxima_q40'].items()}}


def derivative(result,direction,raw=False):
    convert=(lambda x:float(x)/Q) if raw else float
    kind=direction['kind']
    if kind=='parameter_coordinate':return convert(result['gradient'][direction['parameter_index']])
    if kind=='state_coordinate':return convert(result['initial_adjoint'][direction['index']])
    if kind=='feature_coordinate':return convert(result['input_adjoint'][direction['event']][direction['index']])
    if kind!='parameter_direction':raise ValueError('unknown finite-difference direction')
    bits=bytes.fromhex(direction['positive_bits_little_endian_hex']);start=direction['start']
    return math.fsum(convert(result['gradient'][start+j])*(1 if (bits[j//8]>>(j%8))&1 else -1)
                     for j in range(direction['count']))/direction['normalization']
