"""Preregistered symmetric directions; no gain, objective, or evaluation search."""
import math
import numpy as np
import modal_proposals as proposals
import modal_actuators as act
from natural400_common import owned, seal
from h2_calls import call, keep
import gain_contract as C


def build(owner, control, parents, packets):
    arrays = proposals.arrays(owner, control); direction = {}; masks = {}
    for n, name in enumerate(proposals.NAMES):
        a = arrays[name]
        d = (np.where(np.arange(a.size).reshape(a.shape) % 2 == 0, 1., -1.) * C.DIRECTION_SCALE
             if n < 8 else np.zeros_like(a))
        bound = 16. if name == 'modal_drive' else 4.
        mask = (a-C.STEP*np.abs(d) < -bound) | (a+C.STEP*np.abs(d) > bound)
        d = np.where(mask, 0., d); direction[name] = owned(d); masks[name] = owned(mask.astype('<u1'))
    rows = []
    for parent, packet in zip(parents, packets):
        physical = np.where(np.arange(8).reshape(1,8) % 2 == 0, 1., -1.) * C.DIRECTION_SCALE
        b = parent['state'].boundary
        mask = (b-C.STEP*np.abs(physical) < -.45) | (b+C.STEP*np.abs(physical) > -.05)
        physical = owned(np.where(mask, 0., physical))
        raw = []
        for m, shape in enumerate(C.SHAPES):
            d = np.zeros(shape, dtype='<f8'); positions = act.selected_positions(packet, m, 0)
            indices = tuple((j,k) for j in positions for k in range(33,127)) if m == 0 else positions
            for k, j in enumerate(indices): d[j] = C.DIRECTION_SCALE if k % 2 == 0 else -C.DIRECTION_SCALE
            mask_raw = (parent['raws'][m]-C.STEP*np.abs(d) < -256) | (parent['raws'][m]+C.STEP*np.abs(d) > 256)
            raw.append(owned(np.where(mask_raw, 0., d)))
        rows.append({'physical': physical, 'physical_fixed_edge_mask': owned(mask.astype('<u1')),
                     'raw': tuple(raw), 'parent_identity': parent['identity']})
    gains = owned(np.array([C.DIRECTION_SCALE, -C.DIRECTION_SCALE, C.DIRECTION_SCALE, -C.DIRECTION_SCALE], dtype='<f8'))
    result = {'generator': direction, 'generator_fixed_edge_masks': masks, 'gain': gains,
        'rows': tuple(rows), 'step': C.STEP,
        'selection': 'fixed index parity and original admission boxes only; no target or returned objective'}
    result['identity'] = seal('joint-raw-gain-fixed-directions', tuple(direction.items())+
        (('gain',gains),)+tuple(('physical%d'%i,x['physical']) for i,x in enumerate(rows))+
        tuple(('raw%d_%d'%(i,m),a) for i,x in enumerate(rows) for m,a in enumerate(x['raw'])))
    return result


def perturb_owner(base, owner, control, definition, sign, source_sha, retain):
    if type(sign) is not int or sign not in (-1,1): raise ValueError('Fixed symmetric endpoint')
    direction = {n: owned(sign*a) for n,a in definition['generator'].items()}
    def proposal():
        return proposals.propose(base, owner, control, direction, step=C.STEP,
            proposal_source='preregistered_finite_direction', proposal_source_sha256=source_sha,
            retain=lambda x: keep(retain, 'gain.owner_endpoint.partial', x))
    result = call(retain, 'gain.owner_endpoint.complete', proposal)
    if any(row['clipped_words'] for row in result['changes']):
        raise ValueError('Fixed FD endpoint clipped; no replacement or retry')
    for row in result['changes'][8:]:
        if row['changed_words'] != 0: raise ValueError('Unconsumed control blocks must stay byte-identical')
    return result


def parameter_arrays(bars):
    return dict(zip(C.GENERATOR_NAMES, (bars['text_weight'], bars['text_bias'],
        bars['numeric_weights'][0],bars['numeric_biases'][0],bars['numeric_weights'][1],bars['numeric_biases'][1],
        bars['numeric_weights'][2],bars['numeric_biases'][2])))


def dot(a,b):
    return math.fsum(float(x)*float(y) for x,y in zip(a.flat,b.flat))


def directional(reverse, definitions, row):
    parameters = parameter_arrays(reverse['parameters'])
    return {'generator': math.fsum(dot(parameters[n],definitions['generator'][n]) for n in C.GENERATOR_NAMES),
        'gain': dot(reverse['gain'],definitions['gain']),
        'physical': dot(reverse['parent_physical']['boundary'],definitions['rows'][row]['physical']),
        'raw': math.fsum(dot(reverse['parent_raw'][m],definitions['rows'][row]['raw'][m]) for m in range(4))}


def compare(plus, minus, analytic):
    fd=(plus-minus)/(2*C.STEP); error=abs(fd-analytic)
    tolerance=C.FD_ATOL+C.FD_RTOL*max(abs(fd),abs(analytic))
    return {'plus':plus,'minus':minus,'step':C.STEP,'analytic':analytic,'finite_difference':fd,
        'absolute_error':error,'tolerance':tolerance,'atol':C.FD_ATOL,'rtol':C.FD_RTOL,
        'analytic_signal':abs(analytic), 'relative_claim_when_signal_tiny':False,
        'passed':bool(all(math.isfinite(v) for v in (fd,analytic,error,tolerance)) and error<=tolerance),
        'scope':'four fixed ambient directions; empirical F64 agreement, not a uniform derivative or hard-quality theorem'}
