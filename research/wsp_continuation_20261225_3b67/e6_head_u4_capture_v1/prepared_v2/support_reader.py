"""Read the same frozen positive-support table; no action selection or propagation."""
from fractions import Fraction as F
import gzip
import io
import json
from evidence_io import require


def canonical_fraction(value, low, high, label):
    require(type(value) is str and 0 < len(value) <= 100000, label + '_TEXT')
    number = F(value)
    require(str(number) == value and low <= number <= high, label + '_CANONICAL_RANGE')
    return number


def positive_support(raw, world, counts):
    require(type(raw) is bytes and len(raw) <= 16 << 20 and type(world) is str
            and len(world) == 4 and world.isascii() and world.isdigit()
            and 0 <= int(world) < 128, 'FROZEN_WORLD_AND_CHOICE_EXTENT')
    with gzip.GzipFile(fileobj=io.BytesIO(raw), mode='rb') as source:
        expanded = source.read((16 << 20) + 1)
    require(len(expanded) <= 16 << 20, 'CHOICE_EXPANSION_CAP')
    lines = expanded.splitlines()
    require(2 <= len(lines) <= 1387 and all(len(line) <= 1 << 20 for line in lines),
            'SAVED_POSITIVE_CHOICE_LINES')
    records = [json.loads(line) for line in lines]
    require(type(records[0]) is dict and records[0]['world'] == world, 'CHOICE_WORLD_IDENTITY')
    result, previous = {}, -1
    for row in records[1:]:
        require(type(row) is dict, 'SUPPORT_ROW_OBJECT')
        i, k, tick = row['physical_id'], row['augmented_id'], row['tick']
        require(type(i) is int and 0 <= i < 5461 and type(k) is int
                and previous < k < 32768 and type(tick) is int and 0 <= tick <= 6,
                'POSITIVE_PHYSICAL_AUGMENTED_TICK_IDENTITIES')
        previous = k
        reach = canonical_fraction(row['reach'], F(), F(1), 'REACH')
        require(reach > 0, 'ORIGINAL_STRICT_POSITIVE_SUPPORT')
        canonical_fraction(row['fee'], F(), F(2), 'EXACT_FEE_ALIAS')
        alternatives = row['alternatives']
        require(type(alternatives) is list and 1 <= len(alternatives) <= 6
                and all(type(a) is dict for a in alternatives), 'SAVED_ACTION_MENU')
        legal = [a['action'] for a in alternatives]
        require(all(type(a) is int and 0 <= a <= 5 for a in legal)
                and legal == sorted(set(legal)), 'ORIGINAL_LEGAL_ACTION_ORDER')
        parent = row['parent_action']
        require(type(parent) is int and parent in legal, 'ORIGINAL_CACHED_ACTION')
        alias = {'augmented_id': k, 'exact_fee': row['fee'], 'original_occupancy': row['reach']}
        if i in result:
            require(result[i]['tick'] == tick and result[i]['legal'] == legal
                    and result[i]['parent_action'] == parent, 'PHYSICAL_ALIAS_CONTRACT')
            result[i]['fee_aliases'].append(alias)
        else:
            result[i] = {'world': world, 'physical_id': i, 'tick': tick,
                         'legal': legal, 'parent_action': parent, 'fee_aliases': [alias]}
        counts['positive_augmented_support_rows'] += 1
        counts['positive_rows_tick_' + str(tick)] += 1
    counts['support_tables_completed'] += 1
    counts['positive_physical_support_rows'] += len(result)
    return result
