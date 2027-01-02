"""Twenty-seven explicitly priced plans for paired future outputs."""
from shared_capture_conditional_selector_v1.portfolio_catalog import (
    AXES, COSTS, HORIZON, PROFILE, PRICE_SPEC, PaidQuery)
from shared_capture_conditional_selector_v1.return_contract import digest

IMAGE_MODES = ('absent', 'learned', 'persistence')
VIDEO_OPTIONS = (('absent', 0),) + tuple(
    (mode, count) for mode in ('learned', 'persistence') for count in range(1, 5))
FULL_LIMITS = (2506240, 10, 476, 52288)
PROFILE_SPEC = {
    'schema': 'hepta.shared-future-portfolio-objective.v1',
    'horizon': 8, 'profile_F64': list(PROFILE),
    'past_frames': [0, 1, 2, 3], 'image_target_frame': 4,
    'video_target_frames': [4, 5, 6, 7],
    'image_delivery_slot': 1, 'video_delivery_slots': [1, 3, 5, 7],
    'missing_loss': 1, 'image_weight': '1/2', 'each_video_weight': '1/8',
    'catalog': '3 image modes x (omit,4 learned prefixes,4 persistence prefixes)',
    'mode_order': list(IMAGE_MODES), 'video_order': [list(v) for v in VIDEO_OPTIONS],
    'persistence_observation_frame': 3,
    'persistence_future_loss_is_not_preset_to_zero': True,
    'persistence_video_progress': 'one initialization then one readout per delivered frame; no advance kernel',
    'risk_reveal': 'same-capture paired future losses after all selected outputs and costs commit',
    'law': 'new train-only paired future-image and future-video atoms',
    'cleanup_and_close_fee': 'actual owner operations in final stage',
    'setup_fee': 'one common outer h after measured planning work',
    'host_time_is_measured_separately': True,
    'plan_once_then_execute': True,
    'true_conditional_error_bound': None,
}


def action_cost(image_mode, video_mode, kind, action):
    if image_mode not in IMAGE_MODES or video_mode not in ('absent', 'learned', 'persistence'):
        raise ValueError('explicit fixed image and video modes')
    if kind == 'image' and image_mode == 'persistence':
        if action != 'initialize':
            raise ValueError('image persistence has one actual delivery')
        return (0, 0, 0, 3136)
    if kind == 'video' and video_mode == 'persistence':
        if action not in ('initialize', 'readout'):
            raise ValueError('fixed-frame persistence has no neural advance')
        return (0, 0, 0, 12288 if action == 'readout' else 0)
    mode = image_mode if kind == 'image' else video_mode if kind == 'video' else None
    if mode != 'learned' or (kind, action) not in COSTS:
        raise ValueError('no physical generation for absent or unknown member')
    return COSTS[(kind, action)]


def all_plans():
    plans = []
    for image_mode in IMAGE_MODES:
        for video_mode, count in VIDEO_OPTIONS:
            steps, progress, spent, operations = [], (0, 0), (0, 0, 0, 0), 0
            for slot in range(HORIZON):
                actions = []
                if image_mode == 'learned' and slot < 2:
                    actions.append(('image', 'initialize' if slot == 0 else 'readout'))
                if image_mode == 'persistence' and slot == 1:
                    actions.append(('image', 'initialize'))
                if video_mode == 'learned' and slot < 2*count:
                    actions.append(('video', 'initialize' if slot == 0 else
                                    'readout' if slot % 2 else 'advance'))
                if video_mode == 'persistence' and slot < 2*count and (slot == 0 or slot % 2):
                    actions.append(('video', 'initialize' if slot == 0 else 'readout'))
                used = tuple(sum(action_cost(image_mode, video_mode, kind, action)[j]
                                 for kind, action in actions) for j in range(4))
                progress = tuple(progress[j] + int(any(k == kind for k, _ in actions))
                                 for j, kind in enumerate(('image', 'video')))
                spent = tuple(a+b for a, b in zip(spent, used))
                operations += 1+len(actions)
                fee = sum(a*b for a, b in zip(used, PRICE_SPEC['resource_ticks_per_unit']))
                fee += (1+len(actions))*PRICE_SPEC['owner_operation_ticks']
                steps.append(dict(slot=slot, actions=[list(a) for a in actions],
                    progress_after=list(progress), physical_cost=list(used),
                    cumulative_physical=list(spent), cumulative_owner_operations=operations,
                    fee_rate_ticks=fee))
            cleanup = 2 + int(image_mode == 'absent') + int(count < 4)
            steps[-1]['fee_rate_ticks'] += (cleanup+1)*PRICE_SPEC['owner_operation_ticks']
            plans.append(dict(key=image_mode+'_'+video_mode+'_video'+str(count),
                image_mode=image_mode, video_mode=video_mode, video=count,
                steps=steps, physical_cost=list(spent), generation_owner_operations=operations,
                cleanup_owner_operations=cleanup, close_owner_operations=1))
    return plans


def catalog(query):
    if type(query) is not PaidQuery:
        raise ValueError('original strict paid-query shape with a new objective binding')
    plans = [p for p in all_plans() if
        all(a <= b for a, b in zip(p['physical_cost'], query.remaining)) and
        query.used_operations_post_admit+p['generation_owner_operations']+
        p['cleanup_owner_operations']+p['close_owner_operations'] <= query.maximum_operations]
    if not plans:
        raise ValueError('no feasible future-output plan')
    return plans


def catalog_identity():
    return digest(dict(profile=PROFILE_SPEC, prices=PRICE_SPEC,
                       hard_limits=list(FULL_LIMITS), owner_limit=32, plans=all_plans()))
