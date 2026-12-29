"""Fixed public synthetic rows; validation is constructed only after owner freeze."""
import contract as C
import model
from records import Vector

def training_spec():
    return tuple((pattern, prefix) for pattern in range(16)
                 if pattern.bit_count() % 2 == 0 for prefix in range(6))

def validation_spec():
    return tuple((pattern, index, counts) for pattern in C.VALIDATION_PATTERNS
                 for index, counts in enumerate(C.VALIDATION_COUNTS))

def training_ids():
    return tuple(f'x{p:02d}.p{k}' for p, k in training_spec())

def validation_ids():
    return tuple(f'x{p:02d}.v{k}' for p, k, _ in validation_spec())

def make_validation(pattern, index, counts):
    if (pattern, index, counts) not in validation_spec():
        raise ValueError('Only the preregistered 48 progress rows')
    x = tuple(1.0 if (pattern >> i) & 1 else -1.0 for i in range(4))
    raw = (0.0,) * 4
    trajectory = list(raw)
    actions = []
    for mode, count in enumerate(counts):
        for _ in range(count):
            raw = model.refine(raw, x, mode)
            actions.append(mode)
            trajectory.extend(raw)
    quality, payload = model.hard_quality(raw, x)
    return {'row_id': f'x{pattern:02d}.v{index}', 'pattern': pattern,
            'prefix': index, 'split': 'new_progress_validation',
            'input': Vector(x), 'raw': Vector(raw), 'warmup': tuple(actions),
            'warmup_trajectory': Vector(tuple(trajectory)), 'warmup_n': len(actions),
            'quality': quality, 'payload': payload,
            'target': bytes(255 if z > 0 else 0 for z in x),
            'progress_counts': counts, 'input_bit_pattern_previously_seen': True,
            'some_successors_may_equal_old_terminal_raw': True,
            'counts': {'warmup_refinements': len(actions)}}

def preregistration():
    return {'train_ids': training_ids(), 'validation_ids': validation_ids(),
            'train_spec': training_spec(), 'validation_spec': validation_spec(),
            'fixed_before_any_new_rollout': True,
            'initial_progress_separation_scope': 'old 96-row H<=2 graph only',
            'new_cohort_global_registry_check_required_by_operator': True,
            'natural_or_participant_generalization_claim': False}
