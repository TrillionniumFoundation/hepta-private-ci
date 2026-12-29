"""The complete original Actor callback, independent of law and exact fee."""
import actor_check
import selection_contract as original
from domain import LABELS, need, pin, wire


class ActualPolicy:
    def __init__(self, actors, original_legal, original_action, candidate_pin,
                 fenv, controls, counts, emit, budget):
        need(type(actors) is dict and set(actors) == set(LABELS), 'TWO_COMPLETE_ORIGINAL_ACTORS')
        self.actors, self.legal, self.choose = actors, original_legal, original_action
        self.candidate_pin, self.fenv, self.controls = candidate_pin, fenv, controls
        self.counts, self.emit, self.budget = counts, emit, budget
        self.rows = []

    def __call__(self, label, public, state, mask, state_key):
        need(label in LABELS and type(mask) is list and len(mask) == 6
             and all(type(v) is bool for v in mask) and any(mask)
             and self.legal(public, state) == mask and wire(state) == state_key,
             'ORIGINAL_POLICY_INPUT_AND_MASK')
        actor = self.actors[label]
        expected = original.PARENT_BIAS_PIN if label == 'e6' else self.candidate_pin
        need(pin(actor.network['b2'].tobytes(order='C')) == expected, 'FIXED_ACTUAL_MODEL_BIAS')
        public_raw, state_raw = wire(public), wire(state)
        before = self.fenv.observe()
        need(before['controls'] == self.controls, 'ACTOR_FLOAT_CONTROLS_BEFORE')
        self.emit({'phase': 'ACTUAL_FULL_ACTOR_INTENT', 'arm': label,
                   'world_id': public['id'], 'public': pin(public_raw), 'state': pin(state_raw)})
        self.counts[label+'_full_Actor_predict_attempts'] += 1
        self.budget(self.counts)
        prediction = actor.predict(public, state)
        self.counts[label+'_full_Actor_predict_returns'] += 1
        after = self.fenv.observe()
        need(after['controls'] == self.controls, 'ACTOR_FLOAT_CONTROLS_AFTER')
        raw = actor_check.prediction_bytes(prediction)
        legal = tuple(i for i, v in enumerate(mask) if v)
        self.counts[label+'_original_argmax_attempts'] += 1
        action = self.choose(prediction, mask)
        self.counts[label+'_original_argmax_returns'] += 1
        exact = original.exact_argmax(original.words(raw['q6'], 6), legal)
        need(type(action) is int and action == exact and mask[action], 'ACTUAL_LOW_INDEX_TIE')
        need(wire(public) == public_raw and wire(state) == state_raw, 'MODEL_INPUTS_UNCHANGED')
        row = {'arm': label, 'state': pin(state_raw), 'public': pin(public_raw),
               'legal': list(legal), 'action': action, 'out4_f64le_hex': raw['out4'].hex(),
               'q6_f64le_hex': raw['q6'].hex(), 'belief_f64le_hex': raw['belief'].hex(),
               'original_full_predict': True, 'no_evaluation_law_or_exact_fee_model_input': True}
        self.rows.append(row)
        self.emit({'phase': 'ACTUAL_FULL_ACTOR_RETURN', **row})
        return action

    def take_world_rows(self):
        value, self.rows = self.rows, []
        return value
