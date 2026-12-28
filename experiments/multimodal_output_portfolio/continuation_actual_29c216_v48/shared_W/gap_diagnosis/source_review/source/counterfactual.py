"""Three exact-word-real corners, never a generated or adopted candidate.

The actual endpoint parser stays intact. Only this explicitly new mathematical
wrapper mixes trial controls with baseline hard atoms. All originals are saved.
No native handle, target body, model or codec is loaded or reconstructed here.
"""
import hashlib
from fractions import Fraction
from kernel_load import load, KERNEL_SHA

BASELINE_SOURCE = '58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353'
BASELINE_LITERAL = (12530, 'b3c8001c7a548eb4360294384cc88f3747ab8ad943b3c10965cd6facd71d86a0')
TRIAL_SOURCE = 'c5553365f1729a9258c71330e3a0d35027c75d36849156cb47e02e81aa89d076'
CORNERS = ('baseline', 'trial_control_baseline_hard', 'trial_actual')
SCHEMA = 'ndu.shared-W.saved-counterfactual.literal5.v1'


def _fees(row):
    return {k: v for k, v in row['fees'].items() if k != 'source_sha256'}


def _pair(k, baseline_raw, trial_raw):
    if (len(baseline_raw), hashlib.sha256(baseline_raw).hexdigest()) != BASELINE_LITERAL:
        raise ValueError('Exact actual joint82 baseline literal original')
    admit, encoded = k['contract'].admit, k['records'].encoded
    left, right = admit(baseline_raw), admit(trial_raw)
    if (left['binding']['producer_manifest_sha256'] != BASELINE_SOURCE
            or right['binding']['producer_manifest_sha256'] != TRIAL_SOURCE):
        raise ValueError('Only the already observed baseline and J-priority trial')
    for data in (left, right):
        if (data['terminal_mode'], data['support_size'], data['payoff_semantics'], data['a_definition']) != (
                'literal5', 1, 'retained_numeric_atoms', 'rn64_one_plus_rho'):
            raise ValueError('Fixed literal-hard and derived RN64 coefficient definition')
        if any(type(x) is not Fraction for row in data['rows']
               for node in row['terminals'] for x in node['values']):
            raise ValueError('Original exact hard Fraction atoms, not substituted rounded terminal words')
    if (tuple(r['packet_id'] for r in left['rows']) != tuple(r['packet_id'] for r in right['rows'])
            or left['binding']['cohort_sha256'] != right['binding']['cohort_sha256']
            or left['binding']['data_definition_sha256'] != right['binding']['data_definition_sha256']
            or encoded(left['context_logs']) != encoded(right['context_logs'])):
        raise ValueError('The same ordered N2 observations and context log words')
    for a, b in zip(left['rows'], right['rows']):
        if encoded(_fees(a)) != encoded(_fees(b)):
            raise ValueError('Every original fee value and placement remains identical')
        if tuple(x['key'] for x in a['terminals']) != tuple(x['key'] for x in b['terminals']):
            raise ValueError('Complete ordered Stop and eight paid terminal nodes')
    # Full source/normal/typed/target-law admission belongs to the caller. The
    # strings above bind inputs but cannot independently establish their origin.
    return left, right


def evaluate_corner(baseline_raw, trial_raw, corner, *, retain, guard):
    """One bounded new mathematical call; caller supplies hard deadline + ACK.

    The old kernel's public result/adoption schema is not forged. Its original
    row/CE routines are used under this new, explicitly counterfactual namespace.
    All three corners use a new recorder, a new Math and complete original inputs.
    """
    if corner not in CORNERS or not callable(guard) or not callable(retain):
        raise TypeError('One declared corner and caller-owned deadline/durable sink')
    guard()
    k = load()
    Recorder, Math = k['records'].Recorder, k['dyadic'].Math
    rec = Recorder(retain)
    math = None
    try:
        rec.raw('baseline.input.original.json', baseline_raw, k['profile'].INPUT_CAP)
        rec.raw('trial.input.original.json', trial_raw, k['profile'].INPUT_CAP)
        left, right = _pair(k, baseline_raw, trial_raw)
        origin = {'schema': SCHEMA, 'corner': corner, 'kernel_manifest_sha256': KERNEL_SHA,
            'baseline_input_sha256': hashlib.sha256(baseline_raw).hexdigest(),
            'trial_input_sha256': hashlib.sha256(trial_raw).hexdigest(),
            'control_source': 'baseline' if corner == 'baseline' else 'trial',
            'hard_atom_source': 'trial' if corner == 'trial_actual' else 'baseline',
            'candidate_generation_claimed': False, 'target_bodies_read': 0,
            'independent_origin_admission_here': False,
            'all_original_source_bindings': (left['binding'], right['binding']),
            'old_endpoint_acceptance_changed': False}
        rec.emit('corner.definition', origin)
        selected = left if corner == 'baseline' else right
        data = dict(selected)
        if corner == 'trial_control_baseline_hard':
            data['rows'] = tuple(dict(b, terminals=a['terminals'])
                                 for a, b in zip(left['rows'], right['rows']))

        class GuardedMath(Math):
            def bump(self, name=None, n=1):
                if self.ops % 128 == 0:
                    guard()
                super().bump(name, n)

        math = GuardedMath()
        rec.call('ln2', {'precision_bits': 192, 'terms': 128}, math.initialize_ln2)
        rows = []
        for index, row in enumerate(data['rows']):
            guard()
            rows.append(k['evaluate']._row(math, rec, row, data, index))
        columns = {}
        for column, name in enumerate(k['profile'].COLUMNS):
            guard(); math.bump('endpoint_contexts')
            value = k['evaluate']._ce(math, rec, 'context.' + name, data['context_logs'],
                                      tuple(row[column] for row in rows))
            columns[name] = value['raw' if name == 'J_raw' else 'normalized']
        if math.counts != k['evaluate'].expected_counts(data):
            raise ArithmeticError('Unchanged full literal5 mathematical topology')
        # Original evaluation has136 records; two original inputs plus a corner
        # definition replace its one input, so this wrapper has138 complete records.
        if rec.sequence != 137:
            raise ArithmeticError('Exactly137 complete prefix records before final result')
        result = dict(origin, evaluation_completed=True, values=columns, counts=dict(math.counts),
            arithmetic_operations=math.ops, records_including_result=138,
            state_rows_from_original_endpoint=True,
            mixed_terminal_references_are_explicit_counterfactual=(corner == CORNERS[1]),
            no_new_model_native_codec_target_calls=True,
            real_generator_gradient_or_curvature_certificate=False,
            actual_endpoint_or_model_adoption=False)
        guard(); rec.emit('corner.result', result)
        return result
    except BaseException as primary:
        try:
            rec.emit('corner.failure', {'corner': corner, 'type': type(primary).__name__,
                'message': str(primary)[:2048], 'records': rec.sequence,
                'counts': None if math is None else dict(math.counts),
                'no_actual_candidate_or_adoption': True})
        except BaseException as secondary:
            primary.add_note('Failure-prefix retention failed: ' + repr(secondary))
        raise
