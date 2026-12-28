"""Load only pinned exposed inputs. No world, model evaluation, or compile on import."""
from fractions import Fraction as F
from bound_io import need, load_json, load_npz, canonical, read_pin

CHANNELS = ('q', 'actions', 'belief', 'logit', 'mass', 'bank')
LAWS = ('independent', 'learned')


def fraction_hex(value):
    need(type(value) is list and len(value) == 2 and all(type(v) is str for v in value),
         'saved rational hexadecimal pair')
    a, b = map(lambda v: int(v, 16), value)
    need(b > 0, 'positive saved rational denominator')
    return F(a, b)


def world_shape(np, value):
    need(type(value) is dict and set(value) == {'masks', 'public', 'raw_laws', 'root', 'states'},
         'complete original saved world')
    n = len(value['states'])
    need(0 < n <= 5461 and len(value['masks']) == n and value['root'] == 0,
         'fixed finite world extent and original root')
    need(set(value['raw_laws']) == set(LAWS), 'two unchanged raw laws')
    need(all(type(row) is list and len(row) == 6 and all(type(v) is bool for v in row)
             and any(row) for row in value['masks']), 'explicit legal boolean masks')
    return n, np.asarray(value['masks'], dtype=bool)


def forward(np, pin, n, masks, fresh, cost):
    keys = CHANNELS+('legal_masks',) if fresh else CHANNELS
    a = load_npz(np, pin, keys)
    shapes = {'q': (n, 6), 'actions': (n,), 'belief': (n,), 'logit': (n,),
              'mass': (n, 33), 'bank': (n, 9)}
    for k in CHANNELS:
        need(a[k].shape == shapes[k] and a[k].dtype.str == ('<i8' if k == 'actions' else '<f8'),
             'original saved forward extent/type: '+k)
        need(np.isfinite(a[k]).all(), 'finite original saved output: '+k)
    if fresh:
        need(a['legal_masks'].dtype.str == '|b1' and np.array_equal(a['legal_masks'], masks),
             'saved forward legal masks match world')
    computed = np.where(masks, a['q'], -np.inf).argmax(1)
    need(np.array_equal(a['actions'], computed), 'saved first-legal-maximum actions match saved scores')
    cost['saved_action_argmax_checks'] += n
    cost['saved_forward_npz_loads'] += 1
    return a


def fixed_non_Q(model, base):
    import copy
    probe = copy.deepcopy(model)
    probe['network']['w2'][:3] = copy.deepcopy(base['network']['w2'][:3])
    probe['network']['b2'][:3] = copy.deepcopy(base['network']['b2'][:3])
    need(canonical(probe) == canonical(base), 'saved 576 differs from R3 only in Q147 literal fields')


def load_all(np, protocol, catalog, inherited_context, cost):
    from pathlib import Path
    pins = load_json(protocol['input_manifest_pin'])['files']
    def get(name):
        return load_json(pins[name])
    need(catalog['schema'] == 'wsp.fresh5-q147-lp.input-catalog.v1', 'input catalog schema')
    base = inherited_context['base']
    model576 = get('model576')
    fixed_non_Q(model576, base)
    cost['additional_complete_model_artifact_reads'] += 1
    need(get('old576_result')['accepted'] is True and get('oldF64_result')['accepted'] is True,
         'retained admitted baseline outcomes')
    fresh_result = get('fresh5_result')
    outer, supervisor = get('fresh5_outer'), get('fresh5_supervisor')
    need(fresh_result['status'] == 'COMPLETE_WORKER_PENDING_SUPERVISOR_ACCOUNTING'
         and outer['status'] == supervisor['status'] == 'COMPLETE'
         and outer['exit_code'] == supervisor['exit_code'] == 0
         and outer['identity_error'] is None and supervisor['identity_recheck_error'] is None
         and supervisor['worker_result_sha256'] == pins['fresh5_result']['sha256']
         and outer['protocol_sha256'] == supervisor['protocol_sha256'] == fresh_result['protocol_sha256'],
         'original worker plus actual complete outer accounting')
    # Same full source closure was used for both domains. Do not infer this from a title.
    source_pins = get('original_source_pins')
    for name, oldpin in source_pins.items():
        freshpin = pins['fresh_original/'+name]
        need({k: freshpin[k] for k in ('bytes', 'sha256')} == {k: oldpin[k] for k in ('bytes', 'sha256')},
             'old and Fresh5 original source closure identical: '+name)
        read_pin(freshpin)
    need(pins['old_value_core']['sha256'] == pins['fresh_value_core']['sha256'],
         'exact value core bytes same in both original events')
    prior = get('old_design_receipt')
    need(len(prior['inputs']) == 33 and prior['states'] == 13452, 'unchanged old design')
    old_worlds, fresh_worlds = [], []
    for wi, rec in enumerate(catalog['old_worlds']):
        item = prior['inputs'][wi]
        need((rec['phase'], rec['index']) == (item['phase'], item['index']), 'fixed old world order')
        raw = get(rec['world'])
        n, masks = world_shape(np, raw)
        baseline = forward(np, pins[rec['r3_forward']], n, masks, False, cost)
        f32 = forward(np, pins[rec['f32_forward']], n, masks, False, cost)
        vr3, v576, vf64 = (get(rec[k]) for k in ('r3_values', 'f32_values', 'f64_values'))
        values = {}
        for law in LAWS:
            values[law] = {k: list(map(F, vr3[law][k])) for k in ('parent', 'reference', 'v1')}
            values[law].update(r3=list(map(F, vr3[law]['candidate'])),
                               f32_576=list(map(F, v576[law]['candidate'])),
                               f64_326b=list(map(F, vf64[law]['candidate'])))
            need(values[law]['r3'] == values[law]['reference'], 'old R3 retained reference values')
            need(all(len(v) == n for v in values[law].values()), 'all old saved baseline extents')
        old_worlds.append({'domain': 'old33', 'world': wi, 'phase': rec['phase'], 'index': rec['index'],
            'name': rec['name'], 'n': n, 'raw': raw, 'masks': masks, 'baseline': baseline,
            'f32_baseline': f32, 'values': values, 'root': raw['root']})
    tail = load_npz(np, pins['fresh_H49'], ('H', 'masks', 'world_offsets'))
    need(tail['H'].dtype.str == '<f8' and tail['H'].shape == (7140, 49)
         and tail['masks'].shape == (7140, 6) and tail['masks'].dtype.str == '|b1'
         and tail['world_offsets'].shape == (17,), 'saved qualified H49 extent')
    offset = 0
    for wi, rec in enumerate(catalog['fresh_worlds']):
        need(wi == rec['world'] and rec['split'] == ('iid' if wi < 8 else 'ood'), 'original 8 IID plus8 OOD order')
        raw = get(rec['world_input'])
        n, masks = world_shape(np, raw)
        need(int(tail['world_offsets'][wi]) == offset and int(tail['world_offsets'][wi+1]) == offset+n,
             'saved hidden offsets match original worlds')
        need(np.array_equal(tail['masks'][offset:offset+n], masks), 'hidden capture mask words')
        baseline = forward(np, pins[rec['r3_forward']], n, masks, True, cost)
        f32 = forward(np, pins[rec['f32_forward']], n, masks, True, cost)
        saved = get(rec['all_values'])
        need(saved['encoding'] == 'signed numerator hex, positive denominator hex', 'original exact encoding')
        values = {}
        for law in LAWS:
            rename = {'r3': 'r3', 'f32_q147': 'f32_576', 'accepted_lp': 'f64_326b',
                      'parent': 'parent', 'reference': 'reference'}
            need(set(saved['values'][law]) == set(rename), 'all five pre-existing baselines')
            values[law] = {rename[k]: [fraction_hex(v) for v in row]
                           for k, row in saved['values'][law].items()}
            need(all(len(v) == n for v in values[law].values()), 'all fresh saved baseline extents')
        fresh_worlds.append({'domain': 'fresh5_exposed16', 'world': wi, 'split': rec['split'],
            'name': f'fresh5_{wi:02d}', 'n': n, 'raw': raw, 'masks': masks,
            'baseline': baseline, 'f32_baseline': f32, 'values': values,
            'H': tail['H'][offset:offset+n], 'root': raw['root']})
        offset += n
    need(len(old_worlds) == 33 and sum(w['n'] for w in old_worlds) == 13452
         and len(fresh_worlds) == 16 and offset == 7140, 'all fixed49 worlds and20592 states')
    groups, selected = get('alias_groups'), get('alias_selected')
    need(len(groups) == 12650 and get('alias_result')['status'] == 'COMPLETE', 'completed alias necessary check')
    s = selected['selected']
    need((s['rank'], s['world'], s['state'], s['target_action']) == (2, 1, 86, 2)
         and s['all_necessary_conditions_pass'], 'fixed pre-selected target')
    target_rows = get('original_reachable_targets')
    targets = [r for r in target_rows if (r['world'], r['state'], r['target_action']) == (1, 86, 2)]
    need(len(target_rows) == 44 and len(targets) == 1, 'read selected target only; no new ranking')
    target = targets[0]
    for law in LAWS:
        path = target['laws'][law]['path_to_preserve']
        need([(x['state'], x['action'], x['child']) for x in path] ==
             [(0, 1, 4), (4, 1, 12), (12, 1, 37), (37, 1, 86)], 'fixed original four-edge path')
    cost['loaded_old_worlds'] = 33
    cost['loaded_exposed_fresh_worlds'] = 16
    cost['saved_H49_container_loads'] += 1
    return {'old': old_worlds, 'fresh': fresh_worlds, 'groups': groups, 'selected': selected,
            'target': target, 'original_source_pins': source_pins,
            'original_source_root': Path(catalog['old_original_source_root'])}
