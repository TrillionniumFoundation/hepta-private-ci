"""Complete-input singleton selection and original active-row order binding."""
import struct


def selected_groups(records, masks, expected):
    groups = records['groups']
    if len(masks) != len(groups):
        raise ValueError('one full safe mask per complete input group required')
    selected = []
    for gid, (group, allowed) in enumerate(zip(groups, masks)):
        legal = sum(int(bool(x)) << a for a, x in enumerate(group['key'][384:390]))
        if not 0 < allowed < 64 or allowed & legal != allowed:
            raise ValueError('nonempty legal full safe action set required')
        if group['target'] != group['e6'] and allowed.bit_count() == 1:
            if allowed != 1 << group['target'] or group['target'] != group['old']:
                raise ValueError('singleton target must equal original fixed-table/R3 action')
            selected.append(gid)
    if len(selected) != expected:
        raise ValueError('frozen singleton count changed')
    return selected


def bind_original_mapping(records, selected, raw_mapping, expected_active, expected_constant):
    if len(raw_mapping) != 16*expected_active:
        raise ValueError('complete original active identity words required')
    mapping = list(struct.iter_unpack('<4I', raw_mapping))
    chosen = set(selected)
    per_group = {gid: [] for gid in selected}
    cursor, constants = 0, 0
    for gid, group in enumerate(records['groups']):
        target = group['target']
        for competitor, legal in enumerate(group['key'][384:390]):
            if not legal or competitor == target:
                continue
            strict = competitor < target
            fixed = target in (0, 4, 5) and competitor in (0, 4, 5)
            active_index = None
            if fixed:
                constants += 1
            else:
                expected = (gid, target, competitor, int(strict))
                if cursor >= len(mapping) or mapping[cursor] != expected:
                    raise ValueError('original full active row order/strict identity changed')
                active_index = cursor
                cursor += 1
            if gid in chosen:
                per_group[gid].append(dict(group=gid, target=target, competitor=competitor,
                                          strict=strict, active_index=active_index))
    if cursor != expected_active or constants != expected_constant:
        raise ValueError('original complete comparison coverage changed')
    if any(len(rows) != sum(records['groups'][gid]['key'][384:390])-1 for gid, rows in per_group.items()):
        raise ValueError('selected group comparison coverage incomplete')
    return per_group, dict(original_active_mapping_rows=cursor, original_constant_mapping_rows=constants,
                           selected_comparisons=sum(map(len, per_group.values())))
