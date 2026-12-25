"""Fixed synthetic path enumeration and direct Fraction arithmetic references."""
from fractions import Fraction as F
from itertools import product
from gate_support import support, witness_path, positive_row, scalar_flags, need, rational


def graph(n, rows):
    edges = [[None] * 6 for _ in range(n)]
    for state, action, children in rows:
        edges[state][action] = tuple(children)
    return edges


FIXTURES = (
    (3, ((0,1,(1,)),(1,1,(2,))), (1,1,0), (1,0,1)),
    (3, ((0,1,(1,)),(1,1,(2,))), (1,1,0), (0,0,1)),
    (4, ((0,1,(1,2)),(1,1,(3,)),(2,1,(3,))), (1,1,1,0), (0,1,0,1)),
    (4, ((0,1,(1,2)),(1,1,(3,)),(2,1,(3,))), (1,1,1,0), (0,1,1,1)),
    (4, ((0,1,(1,)),(1,1,(2,))), (1,1,0,0), (0,0,0,1)),
    (3, ((0,1,(1,2)),), (0,0,0), (0,1,1)),
    (4, ((0,1,(1,)),(0,2,(2,)),(1,1,(3,)),(2,1,(3,))), (1,1,1,0), (0,0,1,0)),
    (4, ((0,1,(1,1,2)),(1,1,(3,)),(2,1,(3,))), (1,1,1,0), (0,1,0,0)),
)


def enumerate_paths(edges, policy, all_actions):
    paths = []
    def visit(path):
        state = path[-1]
        rows = edges[state] if all_actions else [edges[state][policy[state]]]
        children = sorted(set(child for row in rows if row is not None for child in row))
        if not children:
            paths.append(path)
        else:
            for child in children:
                visit(path + [child])
    visit([0])
    return paths


def run():
    traversals = path_checks = 0
    for n, rows, policy, bad in FIXTURES:
        edges = graph(n, rows)
        for all_actions in (False, True):
            paths = enumerate_paths(edges, policy, all_actions)
            reachable = {state for path in paths for state in path}
            first = set()
            before_first = set()
            for path in paths:
                for state in path:
                    before_first.add(state)
                    if bad[state]:
                        first.add(state)
                        break
            full, none, previous, _ = support(edges, policy, all_actions=all_actions)
            stopped, bad_set, safe_previous, _ = support(edges, policy, bad, all_actions)
            need({i for i,x in enumerate(full) if x} == reachable and not any(none),
                 'BFS equals independent full path enumeration')
            need({i for i,x in enumerate(stopped) if x} == before_first and
                 {i for i,x in enumerate(bad_set) if x} == first,
                 'first-bad support equals independent path prefixes')
            for state in first:
                path = witness_path(safe_previous, state)
                need(path[-1] == state and bad[state] and all(not bad[x] for x in path[:-1]),
                     'first bad path has no earlier bad state')
                need(any(full_path[:len(path)] == path for full_path in paths), 'saved witness is a real path')
                path_checks += 1
            traversals += 2
    numeric = 0
    values = (F(-1),F(-1,20),F(0),F(1,20),F(1))
    for mean, risk in product(values, repeat=2):
        flag = scalar_flags(mean, risk)
        truth = [mean>=0, risk<=0, mean>=0 and risk<=0,
                 mean-5*risk>=0, mean-20*risk>=0, mean-80*risk>=0]
        need([bool(flag & (1<<bit)) for bit in range(1,7)] == truth and flag&1,
             'cross products equal direct Fraction utility signs')
        numeric += 1
    need(positive_row([['0',1,'0'],['1',2,'0']],0,3) == ((2,),2,1), 'zero mass is excluded')
    need(positive_row([['1/2',1,'0'],['1/2',1,'7']],0,2) == ((1,),2,0), 'duplicate child support merged')
    rejected = 0
    for raw in ('2/4','NaN','1/0','+0','1e100000000'):
        try:rational(raw)
        except (ValueError,ZeroDivisionError):rejected += 1
        else:raise AssertionError('invalid rational accepted')
    for row in ([['-1',1,'0'],['2',2,'0']], [['1/2',1,'0']], [['1',0,'0']]):
        try:positive_row(row,0,3)
        except ValueError:rejected += 1
        else:raise AssertionError('invalid support row accepted')
    need(rejected == 8, 'all fixed invalid contracts rejected')
    return dict(complete=True,fixtures=8,BFS_calls=traversals,independent_path_witness_checks=path_checks,
        scalar_pairs=numeric,positive_row_fixtures=2,rejected=8,
        reference='enumerate all small acyclic paths; direct Fraction scalar expressions',
        actual_inputs_read=0,model_DP_LP_or_RNG_calls=0)
