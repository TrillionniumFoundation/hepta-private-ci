"""GC five-column terminal for the new complete ASCII output-law family.

Library only. The next outer must admit actual full-family generation and
target release. The table is a real response path only for the declared
fixed-output 94-bias family; no argmax, codec or IEEE derivative is claimed.
"""
from fractions import Fraction
import math
import numpy as np
import gc_contract as C
import gc_cells
from natural400_common import owned
from ascii94_media import ASCII, PROFILE, _support

ETA = 4.0


def terminal(node, support, scores, definitions, source_sha, *, retain):
    _support(support, node)
    if type(definitions) is not tuple or len(definitions) != 5:
        raise ValueError('Five explicit new objective definitions')
    for item in definitions:
        C.sha(item, 'New definition')
    C.sha(source_sha, 'New source-only provider')
    score = scores['value']
    bare = {k: v for k, v in score.items() if k != 'identity'}
    if (score['schema'] != PROFILE + '.scores'
            or score['identity'] != C.value_identity('ascii94.scores', bare)
            or score['node_identity'] != node['identity']
            or score['packet_identity'] != node['packet_identity'] or score['key'] != node['key']
            or score['support_identity'] != support['identity']):
        raise ValueError('Same actual node, fixed support and full quality table')
    table = score['joint_table']
    if (table['ascii'] != ASCII or type(table['per_modality']) is not tuple
            or type(table['joint']) is not tuple
            or len(table['per_modality']) != 94 or len(table['joint']) != 94):
        raise ValueError('Complete ordered 94-row table')
    hard = []
    for quality, joint in zip(table['per_modality'], table['joint']):
        values = (joint, *quality)
        if (type(quality) is not tuple or len(quality) != 4
                or any(type(v) is not Fraction or not 0 <= v <= 1
                       or max(v.numerator.bit_length(), v.denominator.bit_length()) > 4096
                       for v in values)
                or joint != sum(quality, Fraction()) / 8 + min(quality) / 2):
            raise ValueError('The original exact mean/min quality definition')
        hard.append(values)
    if any(row[2:] != hard[0][2:] for row in hard):
        raise ValueError('The same original numeric payloads/targets have unchanged exact qualities')
    pos = support['position']
    logits = owned(np.asarray([node['outputs'][0][pos, c] for c in ASCII], dtype='<f8'))
    if any(not math.isfinite(float(x)) or abs(float(x)) > 256 for x in logits):
        raise ValueError('Fixed finite original 94-logit domain')
    values = []; boundaries = []; cells = []
    for column, name in enumerate(C.COLUMNS):
        exact = tuple(row[column] for row in hard)
        if all(v == exact[0] for v in exact):
            identity = {'kind': 'exact_equal_payoff_identity', 'eta': ETA,
                        'value': exact[0], 'all_original_payoffs': exact,
                        'logit_bar': (Fraction(),) * 94, 'CE_calls': 0}
            C.keep(retain, 'ascii94.equal_payoff.' + name, identity)
            values.append(exact[0]); cells.append(identity)
            boundaries.append(C.boundary(C.zeros_boundary()))
            continue
        words = owned(np.asarray([float(v) for v in exact], dtype='<f8'))
        cell = gc_cells.evaluate(logits, words, normalized=True, retain=retain,
                                 label='ascii94.ce.' + name)
        pb = C.call(retain, 'ascii94.local_logit_vjp.' + name, gc_cells.pullback, cell)
        boundary = C.zeros_boundary()
        boundary['output'][0][pos, 33:127] = pb['log_mass']
        boundaries.append(C.boundary(boundary)); cells.append(cell)
        result = float(cell['value'])
        if not math.isfinite(result) or not 0 <= result <= 1:
            raise ValueError('Retain and reject any CE box escape; no clipping')
        values.append(Fraction.from_float(result))
    value = {'node_identity': node['identity'], 'definitions': definitions,
             'provider_source_sha256': source_sha, 'values': tuple(values),
             'derivatives': tuple(boundaries), 'kinds': ('declared_smooth_terminal',) * 5,
             'hard_gradient': False,
             'scope': 'New normalized finite output law at complete retained payoff words; '
                      'probability VJP only. Exact equal-payoff identity. Full response-path '
                      'interpretation restricted to the declared invariant 94-bias family, '
                      'not argmax/codec/whole-IEEE differentiation.'}
    C.keep(retain, 'ascii94.terminal.complete_return', {
        'terminal': value, 'support': support, 'scores_receipt': scores['receipt'],
        'scores_identity': score['identity'], 'all_exact_hard_rows': tuple(hard),
        'CE_cells': tuple(cells), 'fees_added_here': Fraction(),
        'deployment_sampler_implemented': False,
        'equal_payoff_columns': tuple(c.get('kind') == 'exact_equal_payoff_identity' for c in cells)})
    return value
