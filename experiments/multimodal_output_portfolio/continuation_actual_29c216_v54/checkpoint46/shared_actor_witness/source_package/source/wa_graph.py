"""Exact finite metadata contracts, no risk solver or producer import."""
from fractions import Fraction as F
import wa_contract as C
from wa_io import need, fields, digest, raw_json


def bounded(x):
    need(type(x) is F and abs(x.numerator).bit_length() <= 16384
         and x.denominator.bit_length() <= 16384, 'Exact rational bit bound')
    return x


def decimal(s):
    need(type(s) is str and 1 <= len(s) <= 5000, 'Bounded decimal integer')
    minus = s.startswith('-'); ds = s[1:] if minus else s
    need(ds and all('0' <= c <= '9' for c in ds) and (len(ds) == 1 or ds[0] != '0')
         and not (minus and ds == '0'), 'Canonical decimal integer')
    n = 0
    for at in range(0, len(ds), 9):
        t = ds[at:at + 9]; n = n * 10 ** len(t) + int(t)
        need(n.bit_length() <= 16384, 'Integer bit cap')
    return -n if minus else n


def text(n):
    if n == 0: return '0'
    sign, n = ('-', -n) if n < 0 else ('', n); parts = []
    while n: n, r = divmod(n, 10 ** 9); parts.append(r)
    return sign + str(parts[-1]) + ''.join('%09d' % p for p in reversed(parts[:-1]))


def rat(v):
    fields(v, ('n', 'd'), 'Exact n,d rational')
    n, d = decimal(v['n']), decimal(v['d']); need(d > 0, 'Positive denominator')
    x = bounded(F(n, d)); need(x.numerator == n and x.denominator == d, 'Reduced rational')
    return x


def wire(v):
    v = bounded(v); return {'n': text(v.numerator), 'd': text(v.denominator)}


def iv(v):
    fields(v, ('lo', 'hi'), 'Exact interval fields')
    a, b = rat(v['lo']), rat(v['hi']); need(a <= b, 'Ordered interval'); return a, b


def ivwire(v):
    return {'lo': wire(v[0]), 'hi': wire(v[1])}


def atom(i):
    return [2 * ((i >> (3 - j)) & 1) - 1 for j in range(4)]


def legal(node, fees):
    t, k, history = node['remaining_flows'], node['remaining_resets'], node['history']
    cash, entry = rat(node['cash']), node['entry_paid']
    need(type(t) is int and t in (0, 1, 2) and type(k) is int and k in (0, 1)
         and type(entry) is bool and 0 <= cash <= C.CASH and type(history) is list
         and len(history) <= 3, 'Current finite resources and complete history')
    for item in history:
        need(type(item) is list and len(item) in (1, 4), 'Typed original history entry')
        if len(item) == 1: need(item == ['reset'], 'Reset token')
        else:
            need(item[0] == 'flow' and item[1] in C.SHARES and type(item[2]) is int
                 and 0 <= item[2] < 16 and type(item[3]) is list
                 and all(type(x) is int for x in item[3]) and item[3] == atom(item[2]),
                 'Actual ordered 16-atom four-sign transition')
    first = [['flow', 'U', i, atom(i)] for i in (0, 15)]
    root = node['key'] == 'root' and history == [] and (t, k) == (2, 1)
    second = (t, k) == (1, 1) and len(history) == 1 and history[0] in first
    after = (t, k) == (1, 0) and len(history) == 2 and history[0] in first and history[1] == ['reset']
    d = C.P if t else F(0); e = F(0) if entry else C.P
    need(cash - d >= fees['emit'], 'Original affordable Stop retained')
    shares = ('U',) if root else C.SHARES if second or after else ()
    if not (t and cash - d - fees['flow'] - e >= (C.P if t == 2 else F(0)) + fees['emit']): shares = ()
    acts = ['stop'] + ['flow:' + s for s in shares]
    if second and cash - d - C.P >= C.P + fees['emit']: acts.append('reset')
    return tuple(acts)


NODE_FIELDS = ('key', 'identity', 'history', 'remaining_flows', 'remaining_resets',
    'cash', 'entry_paid', 'physical_ticks', 'hard', 'children', 'p')


def graph_check(rows):
    need(type(rows) is list and len(rows) == 2, 'Both complete actual rows')
    total_nodes = total_actions = total_flows = 0
    result = []
    for index, row in enumerate(rows):
        fields(row, ('index', 'fees', 'nodes'), 'Complete normalized row')
        need(type(row['index']) is int and row['index'] == index, 'Fixed row order')
        fields(row['fees'], ('root', 'emit', 'refine', 'flow'), 'Complete tariff')
        fees = {k: rat(x) for k, x in row['fees'].items()}
        need(all(0 <= x <= C.CASH for x in fees.values()) and fees['emit'] > 0 and fees['refine'] > 0
             and fees['flow'] == fees['refine'] + 4 * C.P, 'Same ordinary costs and four actuators')
        need(type(row['nodes']) is list and 1 <= len(row['nodes']) <= 211, 'Complete per-row cap')
        nodes = {}; acts = {}; incoming = {}
        for n in row['nodes']:
            fields(n, NODE_FIELDS, 'Normalized graph node has no hidden target inputs')
            need(type(n['key']) is str and 0 < len(n['key'].encode('utf8')) <= 512
                 and n['key'] not in nodes, 'Unique finite key')
            digest(n['identity']); need(0 <= rat(n['hard']) <= 1, 'Original rational hard reward')
            nodes[n['key']] = n
        root = nodes.get('root'); need(root is not None and root['history'] == []
            and (root['remaining_flows'], root['remaining_resets'], root['entry_paid']) == (2, 1, False)
            and rat(root['cash']) == C.CASH - fees['root'], 'Original root and paid common fee')
        for key, n in nodes.items():
            aa = legal(n, fees); acts[key] = aa
            fields(n['children'], [a for a in aa if a != 'stop'], 'All and only legal action children')
            need(type(n['physical_ticks']) is int and n['physical_ticks'] == 16 * (2 - n['remaining_flows']),
                 'Physical clock is not reset by a reset')
            flows = [a for a in aa if a.startswith('flow:')]
            if flows:
                need(type(n['p']) is list and len(n['p']) == 16, 'Full conditional law')
                p = tuple(rat(x) for x in n['p'])
                need(sum(p) == 1 and min(p) >= C.PMIN, 'Actual positive normalized 16-atom law')
            else: need(n['p'] is None, 'No unused law at a Stop-only node')
            for a in aa[1:]:
                kids = n['children'][a]; flow = a.startswith('flow:')
                need(type(kids) is list and len(kids) == (16 if flow else 1)
                     and len(set(kids)) == len(kids), 'Complete actual action descendants')
                for j, child_key in enumerate(kids):
                    need(child_key in nodes and child_key != 'root', 'Existing nonroot child')
                    ch = nodes[child_key]; incoming[child_key] = incoming.get(child_key, 0) + 1
                    history = n['history'] + ([['flow', a[5:], j, atom(j)]] if flow else [['reset']])
                    d = C.P if n['remaining_flows'] else F(0); e = F(0) if n['entry_paid'] else C.P
                    need(ch['history'] == history
                         and ch['remaining_flows'] == n['remaining_flows'] - int(flow)
                         and ch['remaining_resets'] == n['remaining_resets'] - int(not flow)
                         and ch['entry_paid'] is (True if flow else n['entry_paid'])
                         and rat(ch['cash']) == rat(n['cash']) - d - (fees['flow'] + e if flow else C.P),
                         'Same-parent cash, clocks, entry and full history carry')
            total_nodes += 1; total_actions += len(aa); total_flows += len(flows)
        need(set(incoming) == set(nodes) - {'root'} and all(x == 1 for x in incoming.values()),
             'Whole unique-history tree, not an inferred merged state')
        order = sorted(nodes, key=lambda key: nodes[key]['remaining_flows'] + nodes[key]['remaining_resets'])
        result.append((nodes, acts, fees, order))
    need(total_nodes <= 422 and total_actions <= 452 and total_flows <= 26,
         'Frozen DS finite graph/action bound')
    return result


def features(node):
    """Only present resource state and realized history. No hard/p/child/row input."""
    fields(node, ('key', 'identity', 'history', 'remaining_flows', 'remaining_resets',
                  'cash', 'entry_paid', 'physical_ticks', 'legal_actions'), 'Visible node boundary')
    need(type(node['remaining_flows']) is int and node['remaining_flows'] in (0, 1, 2)
         and type(node['remaining_resets']) is int and node['remaining_resets'] in (0, 1)
         and type(node['entry_paid']) is bool and type(node['physical_ticks']) is int
         and node['physical_ticks'] == 16 * (2 - node['remaining_flows'])
         and 0 <= rat(node['cash']) <= C.CASH, 'Strict present resource types')
    digest(node['identity'])
    need(type(node['key']) is str and 0 < len(node['key'].encode('utf8')) <= 512, 'Current finite key')
    history = node['history']
    need(type(history) is list and len(history) <= 3, 'Bounded already-realized history')
    for item in history:
        need(type(item) is list and len(item) in (1, 4), 'Current history entry')
        if len(item) == 1: need(item == ['reset'], 'Current reset history')
        else:
            need(item[0] == 'flow' and item[1] in C.SHARES and type(item[2]) is int
                 and 0 <= item[2] < 16 and type(item[3]) is list
                 and all(type(x) is int for x in item[3]) and item[3] == atom(item[2]), 'Actual past atom')
    first = history[0][2] if history and history[0][0] == 'flow' else None
    x = (F(1), F(node['remaining_flows'], 2), F(node['remaining_resets']),
         rat(node['cash']) / C.CASH, F(int(node['entry_paid'])), F(node['physical_ticks'], 32),
         F(int(first == 0)), F(int(first == 15)), F(int(bool(history) and history[-1] == ['reset'])))
    need(all(0 <= y <= 1 for y in x), 'Normalized observable feature coordinates')
    return x


def visible(rows):
    checked = graph_check(rows); result = []
    for row, (nodes, acts, _fees, _order) in zip(rows, checked):
        out = []
        for n in row['nodes']:
            q = {k: n[k] for k in ('key', 'identity', 'history', 'remaining_flows',
                 'remaining_resets', 'cash', 'entry_paid', 'physical_ticks')}
            q['legal_actions'] = list(acts[n['key']]); features(q); out.append(q)
        result.append({'index': row['index'], 'nodes': out})
    return result


def feature_bytes(x):
    return raw_json({'schema': C.PROFILE + '.resource-features', 'names': list(C.FEATURES),
                     'values': [wire(y) for y in x]})

