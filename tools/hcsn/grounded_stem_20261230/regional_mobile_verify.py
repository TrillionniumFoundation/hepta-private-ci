"""Independent, offline receipt reader. No JVM or regional_mobile import."""
import copy
import hashlib
import json
from pathlib import Path
import sys

NAMES = 'AF AS EU NA OC SA'.split()
ORDERS = ['AS EU NA OC AF SA', 'EU NA AS OC SA AF', 'EU NA OC SA AF AS',
          'OC SA AF AS EU NA', 'SA AF AS OC EU NA', 'AF SA AS EU NA OC']
SOURCE = '70676f8dcf4e9d6bc3c6e8d85df8fd0d989e0b6b'


def require(x):
    if not x:
        raise ValueError('regional evidence mismatch')


def h(raw):
    return hashlib.sha256(raw).hexdigest()


def validate(raw, r):
    rows = json.loads(raw.decode('ascii'))
    require(len(raw) <= 4096 and type(rows) is list and len(rows) == 6)
    require(all(type(x) is list and len(x) == 3 for x in rows))
    require(sorted(x[0] for x in rows) == NAMES)
    initial, goals = {}, {}
    for k,x,y in rows:
        require(type(x) is type(y) is int and 0 < x < y < 1000 and (y-x) % 10 == 0)
        initial[k], goals[k] = x, y
    require(sum(goals.values()) - sum(initial.values()) == 260)
    require(set(r) == set('schema source input planned ok removed stage junit saved restored cases'.split()))
    require(r['schema'] == 'regional.mobile.v1' and r['source'] == SOURCE and r['input'] == h(raw))
    require(all(type(r[k]) is int and r[k] == 6 for k in ('saved','restored','planned')))
    require(r['ok'] is True and r['removed'] is True and r['stage'] == 'complete')
    require(r['junit'] == ['save','revoke'] and type(r['cases']) is list and len(r['cases']) == 6)
    for i,c in enumerate(r['cases']):
        require(set(c) == set(('region file initial open typed slot before_save saved restart '
                               'loaded undo final restored').split()))
        order = ORDERS[i].split()
        k = NAMES[i]
        require(type(c['file']) is int and c['file'] == i and c['region'] == k)
        require(type(c['slot']) is int and c['slot'] == order.index(k))
        after = dict(initial)
        after[k] = goals[k]
        def snapshot(changed):
            stock = after if changed else initial
            lines = [f'{s}\t{stock[s]}\t{11+NAMES.index(s)}\t{initial[s] if changed else 0}\n'
                     for s in order]
            return h(''.join(lines).encode('ascii'))
        require(c['initial'] == c['before_save'] == c['undo'] == c['restored'] == snapshot(False))
        require(c['saved'] == c['restart'] == snapshot(True) != c['initial'])
        for state in ('open','typed','loaded','final'):
            nodes = c[state]
            edited = state == 'loaded'
            values = after if state in ('typed','loaded') else initial
            require(type(nodes) is list and len(nodes) == 8)
            for j,node in enumerate(nodes):
                require(type(node) is dict)
                rect = node['rect']
                require(type(rect) is list and len(rect) == 4 and all(type(v) is int for v in rect))
                require(rect[2] > rect[0] and rect[3] > rect[1])
                expect_enabled = edited if j == 7 else not edited
                require(node['enabled'] is expect_enabled and type(node['clickable']) is bool)
                common = {'label','kind','enabled','clickable','rect'}
                if j >= 6:
                    require(set(node) == common and node['kind'] == 'Button')
                    require(node['label'] == ('Save' if j == 6 else 'Undo'))
                else:
                    require(set(node) == common | {'stock','reserve','sum'})
                    s = order[j]
                    reserve = 11 + NAMES.index(s)
                    total = (after if edited else initial)[s] + reserve
                    require(node['kind'] == 'EditText' and node['label'] == s)
                    require(all(type(node[t]) is int for t in ('stock','reserve','sum')))
                    require((node['stock'],node['reserve'],node['sum']) == (values[s],reserve,total))
            chosen = {'open':c['slot'],'typed':6,'loaded':7}.get(state)
            if chosen is not None:
                require(nodes[chosen]['clickable'] is True and nodes[chosen]['enabled'] is True)
    return True


def controls(raw, r):
    rejected = []
    def reject(name, change):
        bad = copy.deepcopy(r)
        change(bad)
        try:
            validate(raw, bad)
        except (ValueError, TypeError, KeyError, IndexError):
            rejected.append(name)
        else:
            raise AssertionError(name)
    def exchange(z):
        # Preserve the grand total while putting the increment on the wrong line.
        case = z['cases'][0]
        v = case['loaded']
        i = case['slot']
        j = (i+1) % 6
        amount = v[i]['stock'] - case['open'][i]['stock']
        for name in ('stock','sum'):
            v[i][name] -= amount
            v[j][name] += amount
    reject('wrong_row_same_total', exchange)
    reject('skipped', lambda z: z['cases'].pop())
    reject('replayed', lambda z: z['cases'].__setitem__(3, z['cases'][2]))
    reject('stale_restart', lambda z: z['cases'][1].update(restart=z['cases'][1]['initial']))
    reject('repeat_undo', lambda z: z['cases'][2]['final'][7].update(enabled=True))
    reject('lost_journal', lambda z: z['cases'][3].update(saved=z['cases'][3]['initial']))
    reject('changed_restore', lambda z: z['cases'][4].update(restored=z['cases'][4]['saved']))
    reject('input_binding', lambda z: z.update(input=''))
    reject('one_process', lambda z: z.update(junit=['save']))
    reject('stale_sum', lambda z: z['cases'][5]['loaded'][1].update(sum=-1))
    return rejected


if __name__ == '__main__':
    require(len(sys.argv) == 3)
    raw = Path(sys.argv[1]).read_bytes()
    report = json.loads(Path(sys.argv[2]).read_bytes())
    validate(raw, report)
    print(json.dumps(dict(verified=True, input=h(raw), cases=6, saves=6, undos=6,
                          fresh_activities=18, views=24, controls=controls(raw, report)), sort_keys=True))
