"""Offline checks of the public release. Does not replay any private prediction."""
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RELEASE = '86052ba6ebe52f32f6a300a87a1660473ec9d46e'
LOCK = '2d636ab2bc340ae4b690c1bc3c44b29e412eeef8a18fabb72cade91101ab52c6'
PINS = {
    "r4q_check.json": "b69332a04996b36b4c7fac09600ba201df296edb01d35e577f020ebde282fe4d",
    "r4q_veto.json": "9547a9266606ffe2dc1a933a89c17a1217a1f0bd05d00396e4e9a5b44bf0cc98",
    "r4q_dev_seal.json": "cbdedb46f673d7634b3915bc54c081977114f6bd4960511f0d4b6efc3f67527f",
    "r4q_dev_score.json": "9f94636d4341a243435e05dace3f4d0754ac4a014ff491902bb49d414ec35ebf",
    "r4q_held_seal.json": "b12c640f1550ed7eec687872ce8cdbd195b4291bf49700bc13668ff2ccbf8326",
    "r4q_held_score.json": "5dec61ab66a756a2d2f3a4aa08adb13c865578784d14d3f62bdca3c901e0d492",
    "r4q_transfer_seal.json": "7a1fec97560ed0b82daf6e32bf8739d4c3031cf99bd240181d62fb9f0a5295f4",
    "r4q_transfer_score.json": "3404ce57e2d8a0130823148307ff535c38aa3abbdf6f8f8a79d9f07a0144919b",
    "r4q_calc_dev.json": "8f86f8906ce06aa51105143407b2bf989ee0b7bebc377dddd9dbbe28518e0e0c",
    "r4q_calc_typed.json": "87363a2819f7d12c469b0ea760fd7f7947fd0e43d535022061261d03b17e06a0",
    "r4q_office.py": "da670832b231e699f8cffee3593fe7894abb68b74c88d2def4db851ecd75fb91"
}
FILES = ('issued', 'joins', 'logical', 'executed_if_supported', 'denotation',
         'joint', 'two_plans', 'nonempty')
MASKS = ('all', 'kept', 'supported', 'single', 'join', 'composed', 'three_plus',
         'join_having', 'join_order', 'join_filter', 'join_group', 'multiple')

def require(x, label):
    if not x:
        raise ValueError(label)

def sha(name):
    require(Path(name).name == name, 'file location')
    return hashlib.sha256((ROOT / name).read_bytes()).hexdigest()

def obj(name):
    return json.loads((ROOT / name).read_bytes())

def manifest(m):
    for name, expected in m.items():
        require(sha(name) == expected, name)

def sign(group, total, arms):
    w, l, t = (group[k] for k in ('wins', 'losses', 'ties'))
    require(min(w, l, t) >= 0 and w+l+t == total, 'counts for sign test')
    n = w+l
    numerator = sum(math.comb(n, i) for i in range(l+1))
    require(group['p'] == numerator / 2**n, 'one-sided sign test')
    require(group['below_adjusted'] == (20*arms*numerator <= 2**n), 'multiplicity')

def check_packet(p, lock):
    require(p['before'] == p['undo'] == lock['rollback'] != p['after'] == lock['active'], 'field undo')
    require(p['shape'] == [35, 6] and p['edits'] == 184, 'field')
    require(len(p['rows']) == len(set(p['rows'])) == 35, 'addresses')
    require(p['channels'] == ['table','select','predicate','group','order','route'], 'channels')

def check_overview():
    require(sha('r4q_lock.json') == LOCK, 'protocol seal')
    manifest(PINS)
    lock = obj('r4q_lock.json')
    manifest(lock['files'])
    require(sha('r3q_release.json') == lock['parent'], 'parent')
    manifest(obj('r3q_release.json'))
    c = lock['controls']
    require(sha('r3q_packet.json') == c['patch'] and sha('r3q_facets.json') == c['facets'], 'parent patch')
    require(sha('r2q_lock.json') == c['parent'], 'previous source')
    manifest(obj('r2q_lock.json')['files'])
    manifest(c['sources'])
    check = obj('r4q_check.json')
    check_packet(check['packet'], lock)
    require(check['invalid'] == 7 and check['staged'] == 2, 'synthetic cases')
    veto = obj('r4q_veto.json')
    v = veto['counts']
    require(veto['protocol'] == LOCK and v['new'] == v['old'] + v['gain'] - v['loss'], 'development')
    for z in veto['probes']:
        f = z['writes']
        require(f['before'] == f['restored'] != f['after'] and f['rows'] <= z['total_classes'], 'sparse')
        require(z['rescued'] == v['loss'] and z['protected'] == v['new']+z['rescued']-z['lost_uplift'], 'veto')
    return lock, check, veto

def check_row(r, n):
    require(all(type(v) is int and 0 <= v <= n for v in r.values()), 'integer totals')
    require(r['nonempty'] <= r['joint'] <= r['logical'] <= r['issued'], 'logical match')
    require(r['two_plans'] <= r['joint'] <= r['denotation'] <= r['executed_if_supported'] <= r['issued'], 'execution')
    require(r['joins'] <= r['issued'], 'issued joins')

def split(k, db, clusters, lock, check, veto):
    prefix = 'r4q_' + k + '_'
    seal = obj(prefix + 'seal.json')
    result = obj(prefix + 'score.json')
    require(result['forecast'] == sha(prefix + 'seal.json'), 'seal')
    require(result['split'] == seal['split'] == k, 'partition')
    require(result['protocol'] == seal['protocol'] == LOCK and seal['policy'] == sha('r4q_veto.json'), 'binding')
    require(seal['release'] == (None if k == 'dev' else RELEASE), 'release')
    check_packet(seal['packet'], lock)
    require(seal['clock']['paired_members_checked'] == 2*seal['clock']['unique'], 'paired history')
    require(seal['votes']['hia_program'] == check['vm']['hia_program'], 'HIA')
    d = seal['data']['counts']
    require(d['database_overlap'] == 0 and d['databases'] == d['retained_databases'] == db, 'DB overlap')
    n, stats, rejected = result['counts'], result['stats'], result['unsupported']
    require(n['all'] == d['n'] and n['kept'] == d['kept'] == d['n'] - d['question_overlap'], 'coverage')
    require(n['supported'] == n['single'] + n['join'], 'support')
    require(set(n) == set(stats) == set(MASKS), 'subsets')
    require(n['supported'] == n['kept'] - sum(v for name, v in rejected.items() if name.startswith('kept_')), 'scope')
    require(max(n[x] for x in MASKS if x.startswith('join_')) <= n['composed'] <= n['join'], 'composition')
    all_supported = n['all'] - sum(v for name, v in rejected.items() if name.startswith('all_'))
    require(n['supported'] <= all_supported <= n['supported'] + d['question_overlap'], 'all support')
    comp, arms = lock['comparisons'], lock['arms']
    require(set(comp) == set(result['controlled']) == set(result['changes']) and len(comp) == 9, 'comparisons')
    for name in arms:
        require(stats['all'][name]['issued'] == seal['issued'][name], 'forecast count')
        for metric in stats['supported'][name]:
            require(stats['supported'][name][metric] == stats['single'][name][metric]+stats['join'][name][metric], 'partition')
            require(stats['all'][name][metric] >= stats['kept'][name][metric] >= stats['supported'][name][metric], 'nested')
            if metric not in ('joins', 'issued'):
                require(stats['kept'][name][metric] == stats['supported'][name][metric], 'outside scope')
    for tag, m in n.items():
        group = stats[tag]
        require(set(group) == set(arms), 'arms')
        for name, rec in group.items():
            check_row(rec, m)
            if name in comp:
                gain, loss = rec['main_gain'], rec['main_loss']
                require(rec['joint']+gain-loss == group['main']['joint'], 'paired gains')
                require(loss <= rec['joint'] <= m-gain, 'disjoint')
        require(all(group['parent'][i] == group['rollback'][i] for i in FILES), 'rollback')
    for name, tests in result['controlled'].items():
        sign(tests['group'], clusters, len(comp))
        sign(tests['database'], db, len(comp))
        r = stats['kept'][name]
        require(r['main_gain']+r['main_loss'] <= result['changes'][name] <= n['kept'], 'changed')
    x, ref = result['execution'], result['reference']
    require(x['n'] == n['supported'], 'support')
    for plan in ('direct_', 'staged_'):
        require(sum(v for name, v in ref.items() if name.startswith(plan)) == x['n'], 'execution count')
    require(x['both'] == x['direct_staged']+x['disagreement'] <= min(ref['direct_ok'], ref['staged_ok']), 'plans')
    require(x['limit_mismatch'] <= x['ordered_mismatch'] == x['disagreement'], 'order')
    require(x['sensitive'] <= x['disconnected'] == x['restored'] == x['stable'] == x['join_hits'], 'intervention')
    require(x['join_hits'] == stats['join']['main']['joint'] == stats['join']['main']['two_plans'], 'joined')
    # Main is always a selection from free and parent. On a repaired
    # case the free plan failed and the parent succeeded, and conversely
    # on an uplift lost by veto. Only public counts enter the bound.
    a, b = (stats['kept'][name] for name in ('parent','free'))
    lost_by_free = a['main_loss'] + b['main_gain']
    gained_by_free = a['main_gain'] + b['main_loss']
    require(a['joint'] + gained_by_free == b['joint'] + lost_by_free <= n['supported'], 'two-action union')
    if k == 'dev':
        require(veto['counts']['loss'] == lost_by_free and veto['counts']['gain'] == gained_by_free, 'loss recovery')
        require(veto['counts']['old'] == stats['kept']['parent']['joint'] and
                veto['counts']['new'] == stats['kept']['free']['joint'], 'calibration')
        require(veto['probes'][1]['protected'] == stats['kept']['main']['joint'], 'protected')
    print(k, stats['kept']['main']['joint'], '/', n['kept'], 'joined', x['join_hits'], '/', n['join'])

def office():
    results = []
    for version in ('dev', 'typed'):
        name = 'r4q_calc_' + version
        report = obj(name + '.json')
        require(report['development_only'] and report['source'] == sha('r4q_dev_seal.json'), 'dev')
        require(report['script'] == sha(name+'.py'), 'script')
        v = report['stats']
        results.append(v)
        require(v['proposals'] == v['replayed']+sum(report['declined'].values()), 'Calc denominator')
        require(v['exact_row_pairs'] <= v['replayed'] == v['empty'] == v['undo'], 'Calc rollback')
        require(v['complete_and_logical'] <= v['complete_execution'] <= v['complete'] == v['projection']+v['count'], 'Calc result')
        require(v['complete_and_logical'] <= v['logical'] and v['filtered_ok'] <= v['filtered'], 'Calc scope')
    first, last = results
    require(last['replayed'] == first['replayed']+last['extra'] == last['exact_row_pairs'], 'type fix')
    require(last['complete'] == first['complete']+last['extra_complete'] == last['complete_execution'], 'completed')

if __name__ == '__main__':
    state = check_overview()
    for args in [('dev',20,20),('held',40,37),('transfer',140,116)]:
        split(*args, *state)
    office()
    print('Public digests and aggregate identities verified')
