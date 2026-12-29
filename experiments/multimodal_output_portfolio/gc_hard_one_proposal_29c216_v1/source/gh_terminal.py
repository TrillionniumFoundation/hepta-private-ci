"""Actual hard values versus an explicitly separate output-only SSE proposal."""
from fractions import Fraction
import numpy as np
from natural400_common import owned, seal
import gc_contract as C

def definitions(kind, source_sha, law_identity):
    return tuple(seal('gc-hard:' + kind + ':' + c + ':' + source_sha + ':' + law_identity, ())
                 for c in C.COLUMNS)

def hard_provider(scores, definitions, source_sha, retain):
    def provider(row_index, key, node):
        saved = scores[row_index][key]
        if (saved['node_identity'] != node['identity']
                or C.value_identity('gc-hard.actual-output', node['outputs']) != saved['output_identity']):
            raise ValueError('Hard provider must use its exact emitted generated output')
        C.keep(retain, 'gh.hard_provider.source_join', {'row': row_index, 'key': key,
            'node_identity': node['identity'], 'hard_receipt': saved['receipt'],
            'output_identity': saved['output_identity']})
        hard = saved['hard']
        return {'node_identity': node['identity'], 'definitions': definitions,
            'provider_source_sha256': source_sha, 'values': (hard['joint'], *hard['per_modality']),
            'derivatives': (None,) * 5, 'kinds': ('retained_hard_constant',) * 5,
            'hard_gradient': False,
            'scope': 'Actual emitted bytes and exact original rewards; no hard generator gradient'}
    return provider

def surrogate_provider(terminal, definitions, source_sha, retain):
    def provider(row_index, key, node):
        output_id = C.value_identity('gc-hard.actual-output', node['outputs'])
        value = C.call(retain, 'gh.surrogate_terminal', terminal.evaluate,
            row_index, node['outputs'], packet_identity=node['packet_identity'], output_identity=output_id)
        if (value['output_identity'] != output_id or value['packet_identity'] != node['packet_identity']
                or value['terminal_definition_identity'] != terminal.identity
                or value['kind'] != 'declared_smooth_terminal' or value['hard_gradient'] is not False
                or value['quality_gradient'].shape != (4,)
                or not np.isfinite(value['quality_gradient']).all()
                or np.any(value['quality_gradient'] < 0.125)):
            raise ValueError('Exact inherited smooth terminal and strictly positive joint factors')
        joint = C.zeros_boundary(); joint['output'] = tuple(owned(x) for x in value['output_gradient'])
        partials = []
        for m in range(4):
            b = C.zeros_boundary()
            # The inherited joint depends on one quality per disjoint output modality.
            # This isolates d q_m / d output_m; it is a surrogate expression, not codec VJP.
            b['output'] = tuple(owned(value['output_gradient'][m] / float(value['quality_gradient'][m]))
                                if j == m else b['output'][j] for j in range(4))
            partials.append(b)
        result = {'node_identity': node['identity'], 'definitions': definitions,
            'provider_source_sha256': source_sha,
            'values': (value['value'], *(Fraction.from_float(float(x)) for x in value['qualities'])),
            'derivatives': (joint, *partials), 'kinds': ('declared_smooth_terminal',) * 5,
            'hard_gradient': False,
            'scope': 'Frozen supervised SSE/softmin proposal on actual GC outputs; hard acceptance separate'}
        C.keep(retain, 'gh.surrogate_boundary', {'row': row_index, 'key': key,
            'node_identity': node['identity'], 'output_identity': output_id,
            'inherited_terminal': value, 'boundary': result})
        return result
    return provider
