BATCH_SIZE = 2
MAX_STEPS = 16
MAX_TRAINING_ROWS = BATCH_SIZE * MAX_STEPS
MIN_TRAINING_ROWS = 16
SCHEMA = 'heptatrader.laya-price-calibration.v3'
OUTPUT = 'FROZEN_SAME_PRICE_TRAIN_ROWS_CENTERED_BRIER_V3'
CHILD_SCOPE = 'ACTUAL_FINAL_CHILD_PRICE_TRAINING_FORWARD_PASSES'
PARENT_SCOPE = 'ACTUAL_FROZEN_PARENT_SAME_PRICE_TRAINING_FORWARD_PASSES'
SPEC = {'method': 'LAPLACE_TRAIN_PRIOR_PLUS_CENTERED_RAW_CHILD', 'fit_population': 'SAME_UNIQUE_PRICE_TRAINING_ROWS_AS_CHILD_AND_BASELINES', 'loss': 'MEAN_MULTICLASS_BRIER', 'optimizer': 'FLOAT64_CLOSED_FORM_BOUNDED_QUADRATIC_MINIMUM', 'centering': 'NORMALIZED_FINAL_CHILD_TRAINING_PROBABILITY_MEAN', 'model_weight_upper_bound': 'MIN_ONE_AND_PRIOR_OVER_POSITIVE_TRAINING_MEAN', 'simplex_bound_roundoff': 'NEXTAFTER_TOWARD_ZERO_MAX_8_ONLY_IF_NEGATIVE_INTERCEPT', 'constant_training_probabilities': 'EXACT_FIRST_ROW_MEAN_ZERO_COVARIANCE_AND_VARIANCE', 'constant_training_labels': 'EXACT_ZERO_COVARIANCE_WITH_REAL_VARIANCE_RETAINED', 'zero_denominator_model_weight': 0.0, 'laplace_pseudocount_per_class': 1.0, 'raw_probability_handling': 'NORMALIZE_ROUNDOFF_ONLY_NO_FLOOR', 'output_probability_handling': 'NONNEGATIVE_INTERCEPT_NO_CLIP_NORMALIZE_ROUNDOFF', 'zero_weight_output': 'EXACT_REQUIRED_TRAIN_PRIOR', 'checkpoint_selection': 'FIXED_SOLUTION_NO_FUTURE_SELECTION'}
PARENT_SPEC = {**SPEC, 'method': 'LAPLACE_TRAIN_PRIOR_PLUS_CENTERED_RAW_PARENT', 'centering': 'NORMALIZED_FROZEN_PARENT_TRAINING_PROBABILITY_MEAN'}
_SHA = re.compile('^[0-9a-f]{64}$')

def _need(ok, reason):
    if not ok:
        raise ContractError(reason)

def _probabilities(values):
    _need(isinstance(values, list) and len(values) == 7 and all((type(p) in (int, float) and math.isfinite(p) and (0 <= p <= 1) for p in values)) and (abs(sum(values) - 1) <= 1e-05), 'PRICE_CALIBRATION_RAW_PROBABILITIES')
    total = sum(values)
    return [float(p) / total for p in values]

def _maximum_weight(prior, mean):
    maximum = min([1.0] + [p / m for p, m in zip(prior, mean) if m > p])
    for _ in range(8):
        if all((p - maximum * m >= 0 for p, m in zip(prior, mean))):
            return maximum
        maximum = math.nextafter(maximum, 0.0)
    raise ContractError('PRICE_CALIBRATION_V3_SIMPLEX_BOUND_ROUNDOFF')

def validate(profile):
    _need(isinstance(profile, dict) and profile.get('schema') == SCHEMA and (profile.get('output_profile') == OUTPUT) and (profile.get('fit_spec') == (PARENT_SPEC if profile.get('raw_logits_scope') == PARENT_SCOPE else SPEC)) and (profile.get('raw_logits_scope') in (CHILD_SCOPE, PARENT_SCOPE)) and (profile.get('calibration_is_train_only') is True) and (profile.get('future_value_proven') is False) and (profile.get('additional_independent_training_rows') == 0) and (profile.get('model_or_trading_authority') is False), 'PRICE_CALIBRATION_V3_FROZEN_PROFILE')
    for key in ('parent_id', 'adapter_sha256', 'training_row_ids_digest', 'price_baseline_profile_id', 'raw_probability_receipt_digest'):
        _need(isinstance(profile.get(key), str) and _SHA.fullmatch(profile[key]) is not None, 'PRICE_CALIBRATION_CONTEXT_DIGEST')
    n, counts = (profile.get('training_rows'), profile.get('real_target_class_counts'))
    _need(type(n) is int and MIN_TRAINING_ROWS <= n <= MAX_TRAINING_ROWS and isinstance(counts, list) and (len(counts) == 7) and all((type(k) is int and k >= 0 for k in counts)) and (sum(counts) == n) and (type(profile.get('training_cutoff_ms')) is int) and (profile['training_cutoff_ms'] >= 0), 'PRICE_CALIBRATION_COUNTS')
    prior = [(k + 1) / (n + 7) for k in counts]
    _need(profile.get('train_prior_probs') == prior, 'PRICE_CALIBRATION_V3_PRIOR_CHANGED')
    mean = profile.get('mean_training_raw_probs')
    _need(isinstance(mean, list) and len(mean) == 7 and all((type(v) in (int, float) and math.isfinite(v) and (0 <= v <= 1) for v in mean)) and (abs(sum(mean) - 1) <= 1e-12), 'PRICE_CALIBRATION_V3_TRAINING_MEAN')
    a, b = (profile.get('quadratic_numerator'), profile.get('quadratic_denominator'))
    weight, maximum = (profile.get('model_weight'), profile.get('model_weight_max'))
    _need(all((type(v) in (int, float) and math.isfinite(v) for v in (a, b, weight, maximum))) and b >= 0 and (0 <= weight <= maximum <= 1), 'PRICE_CALIBRATION_V3_PARAMETERS')
    _need(maximum == _maximum_weight(prior, mean), 'PRICE_CALIBRATION_V3_BOUND_CHANGED')
    expected = min(maximum, max(0.0, a / b)) if b > 0 else 0.0
    _need(weight == expected and (b != 0 or a == 0), 'PRICE_CALIBRATION_V3_SOLUTION_CHANGED')
    _need(sum((k > 0 for k in counts)) != 1 or a == 0.0, 'PRICE_CALIBRATION_V3_CONSTANT_LABEL_COVARIANCE')
    _need(profile.get('profile_id') == digest({k: v for k, v in profile.items() if k != 'profile_id'}), 'PRICE_CALIBRATION_V3_FROZEN_PROFILE')
    return profile

def apply(profile, raw_probabilities):
    p = validate(profile)
    raw = _probabilities(raw_probabilities)
    weight = p['model_weight']
    if weight == 0:
        return p['train_prior_probs'][:]
    values = [prior - weight * mean + weight * value for prior, mean, value in zip(p['train_prior_probs'], p['mean_training_raw_probs'], raw)]
    total = sum(values)
    _need(all((math.isfinite(v) and v >= 0 for v in values)) and abs(total - 1) <= 1e-05, 'PRICE_CALIBRATION_V3_OUTPUT_PROBABILITIES')
    return [v / total for v in values]

def _autocast_enabled(device_type: str) -> bool:
    """Whether an autocast scope covers `device_type`.

    `torch.is_autocast_enabled` only accepted a `device_type` from torch 2.4; before that it
    reported CUDA alone and CPU and MPS had no autocast to report. This package declares
    `torch>=2.0.0`, so call the device-aware form where it exists and fall back otherwise,
    using torch's separate CPU predicate.
    """
    try:
        return torch.is_autocast_enabled(device_type)
    except TypeError:
        if device_type == 'cpu':
            return torch.is_autocast_cpu_enabled()
        return torch.is_autocast_enabled()

def fixed_ACT_tail(self, h, logits, marker_mask):
    p = torch.softmax(logits.detach(), -1)
    k = marker_mask.sum(-1).clamp(min=2).float()
    ent = -(p * torch.log(p.clamp_min(1e-09))).sum(-1) / torch.log(k)
    if p.size(-1) >= 2:
        top2 = p.topk(2, -1).values
    else:
        top1 = p.topk(1, -1).values
        top2 = torch.cat([top1, torch.zeros_like(top1)], dim=-1)
    feats = torch.stack([top2[:, 0], top2[:, 0] - top2[:, 1], ent, k / 255.0], -1)
    pooled = h[:, 0].float()
    act_input = torch.cat([pooled, feats], -1)
    if not _autocast_enabled(h.device.type):
        act_input = act_input.to(self.act_head[0].weight.dtype)
    act_logits = self.act_head(act_input)
    return (logits, act_logits)
