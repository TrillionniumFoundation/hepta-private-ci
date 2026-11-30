"""Complete two-parent DEV barrier and deterministic prespecified selections."""
import hashlib
import json
import math

ARMS = ('full', 'noprice')
DIRECT = ('KEEP', 'CENTER', 'HEAD', 'JOINT', 'JOINT_MINIMUM_GAUGE',
          'SHUFFLE_0', 'RANDOM_0', 'SHUFFLE_1', 'RANDOM_1', 'SHUFFLE_2', 'RANDOM_2')
GROUPS = ('centers_only', 'heads_only', 'centers_and_heads')
HEAD_STEPS = (0, 32, 128, 512)
FULL_STEPS = (0, 32, 128)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def head_id(group, seed, step):
    return 'HEAD/%s/%d/%d' % (group, seed, step)


def full_id(seed, step):
    return 'FULL/%d/%d' % (seed, step)


def expected():
    return ['DIRECT/' + x for x in DIRECT] + [head_id(g, s, t) for g in GROUPS
        for s in range(3) for t in HEAD_STEPS] + [full_id(s, t) for s in range(3) for t in FULL_STEPS]


def choices(records):
    if type(records) is not dict or set(records) != set(expected()):
        raise ValueError('all56 prespecified DEV records required; no missing or additional arm')
    for key, row in records.items():
        if (row.get('id') != key or row.get('status') != 'COMPLETED' or row.get('panel') != 'DEV'
                or type(row.get('mean_r10')) not in (int, float)
                or not math.isfinite(row['mean_r10']) or not 0 <= row['mean_r10'] <= 1
                or len(row.get('candidate_sha256', '')) != 64 or len(row.get('metric_sha256', '')) != 64
                or row.get('all_state_restored') is not True):
            raise ValueError('complete restored candidate and original DEV metric commitments')
    def best(ids):
        result = ids[0]
        for key in ids[1:]:
            if records[key]['mean_r10'] > records[result]['mean_r10']:
                result = key
        return result
    selected = {'DIRECT/' + x: 'DIRECT/' + x for x in DIRECT}
    for group in GROUPS:
        for seed in range(3):
            selected['HEAD/%s/%d' % (group, seed)] = best([head_id(group, seed, t) for t in HEAD_STEPS])
    for seed in range(3):
        selected['FULL/%d' % seed] = best([full_id(seed, t) for t in FULL_STEPS])
    return selected


def seal(arm, records, bindings, work):
    if arm not in ARMS or bindings.get('arm') != arm:
        raise ValueError('one fixed original parent')
    for field in ('protocol_sha256', 'source_closure_sha256', 'science_profile_sha256',
                  'checkpoint_sha256', 'panels_sha256'):
        value = bindings.get(field)
        if type(value) is not str or len(value) != 64 or any(c not in '0123456789abcdef' for c in value):
            raise ValueError('complete lowercase whole commitment: ' + field)
    selected = choices(records)
    if work.get('all_trials_completed') is not True or work.get('whole_model_restored') is not True:
        raise ValueError('no failed, partial, or unresolved trial may enter HELD')
    value = dict(schema='hepta-scalenet-all-dev-parent-v1', status='COMPLETED', arm=arm,
        bindings=bindings, records=records, selected=selected,
        selection='maximum original DEV mean_r10 within each fixed family/seed; exact ties use earliest step',
        primary_direct='DIRECT/JOINT', primary_head_group='centers_and_heads',
        all_three_seeds_reported=True, no_held_forward_or_metric_before_this_seal=True,
        work=work, production_adoption=False)
    # Live cost counters and candidate dictionaries continue to be used while
    # the seal is written and packaged. The seal freezes their current values.
    return json.loads(canonical(value))


def global_seal(parents):
    if type(parents) is not dict or set(parents) != set(ARMS):
        raise ValueError('both original parents must finish allDEV before anyHELD')
    shared = ('protocol_sha256', 'source_closure_sha256', 'science_profile_sha256', 'panels_sha256')
    for arm, value in parents.items():
        if (value.get('schema') != 'hepta-scalenet-all-dev-parent-v1'
                or value.get('status') != 'COMPLETED' or value.get('arm') != arm
                or value.get('no_held_forward_or_metric_before_this_seal') is not True):
            raise ValueError('complete original parent DEV seal')
        rebuilt = seal(arm, value['records'], value['bindings'], value['work'])
        if rebuilt != value:
            raise ValueError('parent selection seal was changed after DEV')
    if any(parents['full']['bindings'][k] != parents['noprice']['bindings'][k] for k in shared):
        raise ValueError('same protocol, sources, numerical profile and panels across both parents')
    if parents['full']['bindings']['checkpoint_sha256'] == parents['noprice']['bindings']['checkpoint_sha256']:
        raise ValueError('two distinct original parents required')
    return dict(schema='hepta-scalenet-global-dev-barrier-v1',
        parent_seals={k: digest(v) for k, v in parents.items()},
        selected={k: v['selected'] for k, v in parents.items()},
        shared={k: parents['full']['bindings'][k] for k in shared},
        complete_records_per_parent=56, prespecified_held_records_per_parent=23,
        historical_held_only=True, no_post_held_reselection=True,
        external_owner_and_complete_artifact_readback_authenticated_here=False)
