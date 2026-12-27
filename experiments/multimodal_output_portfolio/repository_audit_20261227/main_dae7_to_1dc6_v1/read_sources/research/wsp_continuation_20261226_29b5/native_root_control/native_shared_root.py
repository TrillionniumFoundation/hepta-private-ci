"""HIA request/select control around the frozen shared-forward implementation."""
import hashlib
import struct
from shared_root_forward import LABELS, RootGraph, need

def f64_word(value):
    return struct.unpack('<Q', struct.pack('<d', value))[0]

class NativeSharedRootGraph(RootGraph):
    def __init__(self, policies, helpers, scope_function, native_control):
        super().__init__(policies, 'shared', helpers, scope_function)
        self.native_control = native_control

    def forward(self, public, requested=LABELS):
        need(type(requested) is tuple and len(set(requested)) == len(requested)
             and all(x in LABELS for x in requested), 'FROZEN_WORKLOAD')
        self.p.interfaces.ctx.validate_public(public)
        state = self.p.interfaces.ctx.initial(public)
        need(state['tick'] == 0 and state['charges'] == 0. and state['history'] == []
             and state['terminal'] is False, 'ORIGINAL_INITIAL_STATE')
        mask = self.p.legal(public, state)
        parent, cache = self._call('e6', public, state)
        action = self.p.choose(parent, mask)
        predictions = {'e6': parent}
        sides = {label: action for label in requested}
        need(type(cache) is tuple and len(cache) == 4, 'CACHE_EXTENT')
        for x, n in zip(cache, (33, 9, 43, 48)):
            need(type(x) is self.p.np.ndarray and x.shape == (n,)
                 and x.dtype.str == '<f8' and x.flags.c_contiguous, 'CACHE_AXIS_AND_DTYPE')
        cache_before = tuple(x.tobytes(order='C') for x in cache)
        price_word = f64_word(public['read_price'][0])
        # Only the observed native request result controls candidate execution.
        requested_action = self.native_control.control_words(0, action, 1, price_word, 0, 0)
        self.counts['native_phase0_calls'] += 1
        need(requested_action == action or requested_action == 10, 'NATIVE_REQUEST_REJECTED')
        if requested_action == 10:
            for label in requested:
                value = self._call(label, public, state, cache)
                predictions[label] = value
                selected = self.native_control.control_words(1, action, 1, price_word,
                                                             f64_word(value['q'][4]), f64_word(value['q'][5]))
                self.counts['native_phase1_calls'] += 1
                need(selected in (4, 5), 'NATIVE_SELECTION_REJECTED')
                sides[label] = selected
        need(cache_before == tuple(x.tobytes(order='C') for x in cache), 'CACHE_WORDS_UNCHANGED_BY_CHILDREN')
        self.counts['graph_queries'] += 1
        self.counts['parent_SUBMIT_queries' if action in (4, 5) else 'parent_non_SUBMIT_queries'] += 1
        # This original predicate is output metadata, not the execution gate.
        scope = self.scope(public)
        return {'scope': scope, 'parent_action': action, 'sides': sides, 'predictions': predictions,
                'state': state, 'legal': [i for i, x in enumerate(mask) if x],
                'cache_identity': {'bytes': sum(map(len, cache_before)),
                                   'sha256': hashlib.sha256(b''.join(cache_before)).hexdigest()}}
