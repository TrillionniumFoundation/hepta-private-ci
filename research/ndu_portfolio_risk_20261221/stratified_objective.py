import torch


def partition_bounds(family_sizes, leaf_count):
    if not family_sizes or any(isinstance(size, bool) or not isinstance(size, int) or size <= 0
                               for size in family_sizes) or sum(family_sizes) != leaf_count:
        raise ValueError("Positive family sizes must partition every leaf exactly once")
    bounds = []
    start = 0
    for size in family_sizes:
        bounds.append((start, start + size))
        start += size
    return bounds


def validate_mass(mass):
    if mass.ndim != 2 or not mass.is_floating_point() or not bool(torch.isfinite(mass).all()):
        raise ValueError("A finite two-dimensional floating point law is required")
    if bool((mass < 0).any()) or not torch.allclose(mass.sum(-1), torch.ones_like(mass[:, 0])):
        raise ValueError("Each input must have a nonnegative normalized law")


def stratified_draws(mass, family_sizes, generator):
    validate_mass(mass)
    indices = []
    weights = []
    for start, end in partition_bounds(family_sizes, mass.shape[-1]):
        local_mass = mass.detach()[:, start:end]
        family_mass = local_mass.sum(-1, keepdim=True)
        conditional = local_mass / torch.where(family_mass > 0, family_mass, torch.ones_like(family_mass))
        fallback = torch.zeros_like(conditional)
        fallback[:, 0] = 1
        conditional = torch.where(family_mass > 0, conditional, fallback)
        indices.append(torch.multinomial(conditional, 1, replacement=True, generator=generator) + start)
        weights.append(family_mass)
    return torch.cat(indices, -1), torch.cat(weights, -1)


def loss_from_selection(mass, reward, critic, risk_aversion, selected, draw_weights):
    if risk_aversion <= 0 or mass.ndim != 2 or mass.shape != reward.shape:
        raise ValueError("Positive risk and matching two-dimensional law and reward are required")
    if critic.shape != mass.shape[:1] or selected.shape != draw_weights.shape:
        raise ValueError("Conditional critic and selection dimensions must match")
    if selected.ndim != 2 or selected.shape[0] != mass.shape[0]:
        raise ValueError("Each input needs its own selected leaves")
    selected_mass = mass.gather(-1, selected)
    selected_reward = reward.gather(-1, selected)
    safe_mass = torch.where(selected_mass > 0, selected_mass, torch.ones_like(selected_mass))
    exponent = -risk_aversion * (selected_reward.detach() - critic.detach()[:, None])
    path_weight = exponent.exp()
    score_weight = -exponent.expm1() / risk_aversion
    weights = draw_weights.detach()
    surrogate = weights * (path_weight * selected_reward + score_weight * safe_mass.log())
    critic_value = critic[:, None] - (
        -risk_aversion * (selected_reward.detach() - critic[:, None])).expm1() / risk_aversion
    return -surrogate.sum(-1).mean(), -(weights * critic_value).sum(-1).mean()


def estimator_variances(mass, values, family_sizes):
    validate_mass(mass)
    if values.shape != mass.shape or not bool(torch.isfinite(values).all()):
        raise ValueError("Finite scalar contributions must match the law")
    bounds = partition_bounds(family_sizes, mass.shape[-1])
    mean = (mass * values).sum(-1)
    iid = ((mass * values.square()).sum(-1) - mean.square()).clamp_min(0) / len(bounds)
    stratified = torch.zeros_like(mean)
    for start, end in bounds:
        local_mass = mass[:, start:end]
        family_mass = local_mass.sum(-1)
        first_moment = (local_mass * values[:, start:end]).sum(-1)
        second_moment = (local_mass * values[:, start:end].square()).sum(-1)
        stratified = stratified + (family_mass * second_moment - first_moment.square()).clamp_min(0)
    return iid, stratified
