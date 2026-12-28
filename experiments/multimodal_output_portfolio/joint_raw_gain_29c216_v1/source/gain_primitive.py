"""Four actual MM4 candidates plus raw-gain flow; no compute-rate discount."""
import math
import numpy as np
import modal_actuators as act
import learned_mass_readout as readout
from natural400_common import checked, owned, seal, stable_tanh_derivative
from h2_calls import call, keep
import h2_raw
import gain_contract as C
import gain_parent as parent_api


def _selected(packet, m):
    positions = act.selected_positions(packet, m, 0)
    if len(positions) != C.SELECTED_COUNTS[m]:
        raise ValueError('Fixed two-row original missing-region widths')
    return tuple((j, k) for j in positions for k in range(33, 127)) if m == 0 else positions


def _exponential(gain, duration):
    z = -gain * duration
    return {'argument': z, 'exp': math.exp(z), 'negative_expm1': -math.expm1(z)}


def _failure(retain, label, value, primary):
    try: keep(retain, label, value)
    except BaseException as secondary: primary.add_note('Failure prefix retention also failed: '+repr(secondary))


def _identity(tape):
    meta = (C.PROFILE, tape['parent_identity'], tape['base_identity'], tape['owner_identity'],
        tape['packet_identity'], tape['state_identity'], tape['cache_identity'],
        tape['duration'].hex(), tuple((x['mode'], x['candidate_identity']) for x in tape['flows']),
        tuple(sorted(tape['remaining_before'].items())), tuple(sorted(tape['charge'].items())),
        tuple(sorted(tape['remaining_after'].items())))
    arrays = [('gains', tape['gains'])]
    for m, row in enumerate(tape['flows']):
        meta += (row['indices'], row['alpha'].hex(), row['decay'].hex())
        arrays += [('m%d_%s' % (m, n), row[n]) for n in
                   ('candidate_raw', 'parent_raw', 'delta', 'scaled', 'selected_raw', 'activated')]
    arrays += [('raw%d' % m, a) for m, a in enumerate(tape['output']['raws'])]
    arrays += [('out%d' % m, a) for m, a in enumerate(tape['output']['outputs'])]
    return seal('joint-raw-gain-forward:' + repr(meta), tuple(arrays))


class JointStepPrimitive:
    """One live context; candidate return references prevent a duplicate graph.

    Every candidate's full original return is separately retained. The private
    live context is consumed once by VJP or explicitly released. Physical400
    is carried unchanged; derived cache words are bound to that same state.
    """
    def __init__(self, base, packet, *, retain):
        if not callable(retain): raise TypeError('Durable original-return sink')
        self.base, self.packet, self.retain = base, packet, retain
        self.context = None
        self.forwards = self.reverses = self.candidate_calls = self.candidate_reverse_calls = 0

    def forward(self, owner, parent, gains, duration, remaining, *, keep_live):
        if self.context is not None: raise RuntimeError('Release or reverse previous live context')
        parent_api.validate(self.base, self.packet, parent); owner.validate()
        if owner.base_identity != self.base.identity: raise ValueError('Same frozen base')
        checked(gains, (4,), 'four raw-flow gains')
        if (np.any(gains < 0) or np.any(gains > 1) or type(duration) is not float or
            not math.isfinite(duration) or not .5 <= duration <= 2 or type(keep_live) is not bool):
            raise ValueError('Fixed gain [0,1] and duration [.5,2] domain')
        charge = C.forward_work(); after = C.reserve(remaining, charge)
        keep(self.retain, 'gain.forward.reservation', {'parent_identity': parent['identity'],
            'owner_identity': owner.identity, 'gains': gains, 'duration': duration,
            'remaining_before': remaining, 'charge': charge, 'remaining_after': after,
            'gain_zero_still_calls_all_candidates': True})
        raws = [np.array(a, copy=True) for a in parent['raws']]
        outputs = [np.array(a, copy=True) for a in parent['outputs']]
        flows, candidates, references = [], [], []
        try:
            for m in range(4):
                indices = _selected(self.packet, m)
                def produce():
                    return h2_raw.candidate(self.base, owner, self.packet, parent['composed'], m,
                        retain_partial=lambda v: keep(self.retain, 'gain.candidate.%d.partial' % m, v))
                label = 'gain.candidate.%d' % m
                keep(self.retain, label + '.request', {'base_identity': self.base.identity,
                    'owner_identity': owner.identity, 'packet_identity': self.packet.identity,
                    'composed_identity': parent['composed'].identity, 'mode': m, 'block': 0})
                self.candidate_calls += 1
                candidate = produce()
                receipt = keep(self.retain, label + '.return', candidate)
                act.validate_return(self.base, self.packet, parent['composed'], candidate)
                candidates.append(candidate); references.append({'mode': m,
                    'identity': candidate['identity'], 'receipt': receipt})
                ex = call(self.retain, 'gain.exponential.%d' % m, _exponential, float(gains[m]), duration)
                alpha, decay = ex['negative_expm1'], ex['exp']
                if not (0 <= alpha <= 1 and 0 < decay <= 1): raise ValueError('Returned exponential domain')
                proposed = (owned([candidate['text_tape'].text_output[j] for j in indices])
                            if m == 0 else candidate['new_raw'])
                previous = owned([parent['raws'][m][j] for j in indices])
                delta = np.zeros(len(indices), dtype='<f8'); scaled = np.zeros_like(delta)
                updated = np.zeros_like(delta); activated = np.zeros_like(delta); completed = 0
                try:
                    for k, index in enumerate(indices):
                        delta[k] = float(proposed[k]) - float(previous[k])
                        scaled[k] = alpha * float(delta[k])
                        updated[k] = float(previous[k]) + float(scaled[k])
                        activated[k] = float(updated[k]) if m == 0 else float(np.tanh(updated[k]))
                        # Zero gain preserves old words, but all arithmetic above is still counted.
                        if float(gains[m]) != 0.0:
                            raws[m][index] = updated[k]; outputs[m][index] = activated[k]
                        completed += 1
                except BaseException as exc:
                    _failure(self.retain, 'gain.flow.failed_prefix', {'mode': m, 'completed': completed,
                        'indices': indices, 'candidate_raw': proposed, 'parent_raw': previous,
                        'delta': delta, 'scaled': scaled, 'selected_raw': updated, 'activated': activated,
                        'raws': tuple(raws), 'outputs': tuple(outputs), 'error': repr(exc),
                        'remaining_zero_slots_are_placeholders': True}, exc)
                    raise
                row = {'mode': m, 'indices': indices, 'candidate_identity': candidate['identity'],
                    'candidate_receipt': receipt, 'exponential_return': ex, 'alpha': alpha, 'decay': decay,
                    'candidate_raw': owned(proposed), 'parent_raw': previous, 'delta': owned(delta),
                    'scaled': owned(scaled), 'selected_raw': owned(updated), 'activated': owned(activated)}
                keep(self.retain, 'gain.flow.%d.return' % m, row); flows.append(row)
            output = {'state': parent['state'], 'raws': tuple(owned(a) for a in raws),
                      'outputs': tuple(owned(a) for a in outputs)}
            tape = {'profile': C.PROFILE, 'parent_identity': parent['identity'],
                'base_identity': self.base.identity, 'owner_identity': owner.identity,
                'packet_identity': self.packet.identity, 'state_identity': parent['state'].identity,
                'cache_identity': parent['composed'].identity, 'gains': owned(gains), 'duration': duration,
                'flows': tuple(flows), 'candidate_returns': tuple(references), 'output': output,
                'remaining_before': dict(remaining), 'charge': charge, 'remaining_after': after,
                'all_four_candidate_blocks_computed': True, 'physical_state_carried_unchanged': True,
                'cache_is_derived_not_an_independent_trainable_input': True,
                'new_encoder_forward': False, 'native_C0': False, 'hard_gradient_claimed': False}
            tape['identity'] = _identity(tape)
            self.last_forward_receipt = keep(self.retain, 'gain.complete_forward.return', tape)
            self.validate(tape, owner, parent)
            self.forwards += 1
            if keep_live:
                self.context = {'identity': tape['identity'], 'tape': tape, 'owner': owner,
                                'parent': parent, 'candidates': tuple(candidates)}
            return tape
        except BaseException as exc:
            _failure(self.retain, 'gain.forward.failure', {'completed_modes': len(flows),
                'candidate_returns': tuple(references), 'remaining_after_reservation': after,
                'error': {'type': type(exc).__name__, 'message': str(exc)}}, exc)
            raise

    def validate(self, tape, owner, parent):
        parent_api.validate(self.base, self.packet, parent)
        if (tape['profile'] != C.PROFILE or tape['identity'] != _identity(tape) or
            tape['owner_identity'] != owner.identity or tape['parent_identity'] != parent['identity'] or
            tape['packet_identity'] != self.packet.identity or len(tape['flows']) != 4 or
            tape['state_identity'] != parent['state'].identity or
            tape['cache_identity'] != parent['composed'].identity):
            raise ValueError('Exact complete forward source/word binding')
        if tape['charge'] != C.forward_work() or tape['remaining_after'] != C.reserve(tape['remaining_before'],tape['charge']):
            raise ValueError('Same full predeclared cost, independent of gain')
        for name in C.STATE_NAMES:
            parent_api.same(getattr(tape['output']['state'], name), getattr(parent['state'], name), 'Physical carry')
        for m, shape in enumerate(C.SHAPES):
            checked(tape['output']['raws'][m], shape, 'returned persistent raw')
            checked(tape['output']['outputs'][m], shape, 'returned persistent output')
            if np.any(np.abs(tape['output']['raws'][m]) > 256): raise ValueError('Returned raw box')
            if m and np.any(np.abs(tape['output']['outputs'][m]) > 1): raise ValueError('Returned unit output')
            if tape['flows'][m]['indices'] != _selected(self.packet, m): raise ValueError('Exact original support')
            selected = np.zeros(shape, dtype=bool)
            for index in tape['flows'][m]['indices']: selected[index] = True
            for role in ('raws', 'outputs'):
                if tape['output'][role][m][~selected].tobytes() != parent[role][m][~selected].tobytes():
                    raise ValueError('Nonselected original raw/output words must carry unchanged')
        return tape

    def vjp(self, tape, output_bar, raw_bar, state_bar):
        live = self.context
        if live is None or live['identity'] != tape['identity']: raise ValueError('One exact actual live forward context')
        parent, owner = live['parent'], live['owner']; self.validate(tape, owner, parent)
        if type(output_bar) is not tuple or type(raw_bar) is not tuple or len(output_bar) != 4 or len(raw_bar) != 4:
            raise TypeError('Separate fresh output and already-raw future cotangents')
        if type(state_bar) is not dict or set(state_bar) != set(C.STATE_NAMES): raise TypeError('Complete physical carry seed')
        remaining = C.reserve(tape['remaining_after'], C.reverse_work())
        keep(self.retain, 'gain.reverse.request', {'forward_identity': tape['identity'],
            'output_bar': output_bar, 'raw_bar': raw_bar, 'state_bar': state_bar,
            'charge': C.reverse_work(), 'remaining_after': remaining})
        try:
            merged = []
            for m, shape in enumerate(C.SHAPES):
                checked(output_bar[m], shape, 'fresh output seed'); checked(raw_bar[m], shape, 'raw carry seed')
                fresh = output_bar[m] if m == 0 else output_bar[m] * stable_tanh_derivative(tape['output']['raws'][m])
                merged.append(owned(fresh + raw_bar[m]))
            previous = [np.array(a, copy=True) for a in merged]
            features = np.zeros((1, 16), dtype='<f8'); locals_ = []; gain_bar = np.zeros(4, dtype='<f8'); duration_terms = []
            for m, flow in enumerate(tape['flows']):
                candidate_bar = np.zeros(C.SHAPES[m], dtype='<f8'); terms = []
                for k, j in enumerate(flow['indices']):
                    candidate_bar[j] = flow['alpha'] * merged[m][j]
                    previous[m][j] = (1.0 - flow['alpha']) * merged[m][j]
                    terms.append(float(flow['delta'][k]) * float(merged[m][j]))
                dot = math.fsum(terms)
                gain_bar[m] = tape['duration'] * flow['decay'] * dot
                duration_terms.append(float(tape['gains'][m]) * flow['decay'] * dot)
                keep(self.retain, 'gain.reverse.split.%d' % m, {'candidate_raw_bar': owned(candidate_bar),
                    'parent_raw_bar': owned(previous[m]), 'dot_terms': tuple(terms), 'dot': dot,
                    'gain_bar': float(gain_bar[m]), 'duration_term': duration_terms[-1]})
                self.candidate_reverse_calls += 1
                def reverse_candidate():
                    return h2_raw.candidate_raw_pullback(self.base, self.packet, parent['composed'],
                        live['candidates'][m], owned(candidate_bar), retain=self.retain)
                local = call(self.retain, 'gain.candidate_raw_vjp.%d' % m, reverse_candidate)
                locals_.append(local); features += local['features']
            rp = call(self.retain, 'gain.once_readout_vjp', readout.pullback, parent['composed'].readout_tape, owned(features))
            full_state = {}
            for name, shape in zip(C.STATE_NAMES, C.STATE_SHAPES):
                checked(state_bar[name], shape, 'physical carry cotangent')
                full_state[name] = owned(state_bar[name] + rp['state'][name])
            parameters = {'text_weight': owned(sum((v['text_weight'] for v in locals_), np.zeros_like(owner.text_owner.weight))),
                'text_bias': owned(sum((v['text_bias'] for v in locals_), np.zeros_like(owner.text_owner.bias))),
                'numeric_weights': tuple(owned(sum((v['numeric_weights'][m] for v in locals_), np.zeros_like(owner.weights[m]))) for m in range(3)),
                'numeric_biases': tuple(owned(sum((v['numeric_biases'][m] for v in locals_), np.zeros_like(owner.biases[m]))) for m in range(3))}
            result = {'profile': C.PROFILE, 'forward_identity': tape['identity'], 'parameters': parameters,
                'parent_raw': tuple(owned(v) for v in previous), 'parent_physical': full_state,
                'gain': owned(gain_bar), 'duration': math.fsum(duration_terms), 'feature_bar': owned(features),
                'fixed_readout_parameter_diagnostic': rp['weights'], 'remaining_after': remaining,
                'drive_and_critic_not_consumed': True, 'encoder_backprop_implemented': False,
                'already_raw_seed_not_reactivated': True, 'cache_pullback_applied_once': True,
                'scope': 'real smooth raw-flow expression; not IEEE rounding, admission, or hard codec derivative'}
            self.last_reverse_receipt = keep(self.retain, 'gain.complete_reverse.return', result)
            self.reverses += 1
            return result
        except BaseException as exc:
            _failure(self.retain, 'gain.reverse.failure', {'forward_identity': tape['identity'],
                'error': {'type': type(exc).__name__, 'message': str(exc)}}, exc)
            raise
        finally:
            self.context = None

    def successor(self, owner, parent, tape):
        """Source-only composition port; this fixed qualification does not add a second flow step."""
        self.validate(tape,owner,parent)
        result=dict(parent,origin_owner_identity=owner.identity,
            origin_node_identity=tape['identity'],kind='retained-joint-raw-gain-successor',
            state=tape['output']['state'],raws=tape['output']['raws'],outputs=tape['output']['outputs'])
        # Physical state did not move, so the same derived readout/head cache is exact.
        # origin_path remains the historical physical warmup path, not a new H2 event.
        result['identity']=parent_api.identity(result)
        keep(self.retain,'gain.complete_successor.return',result)
        return parent_api.validate(self.base,self.packet,result)

    def release(self):
        if self.context is not None:
            keep(self.retain, 'gain.release_live_context', {'forward_identity': self.context['identity'], 'without_reverse': True})
            self.context = None
