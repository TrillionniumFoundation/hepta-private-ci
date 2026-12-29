"""Independent small cases and a second state-counting recurrence."""
from pathlib import Path
from collections import Counter,defaultdict
import sys,unittest,json,itertools
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from receipts import recover,source,prior,timeline
from verify import events,native
from model import routes,path,grid,central_cut,axis_cut,minimal,all_orders,projection
def recurrence():
    current={(0,0,None,None):1}
    multiplicities=Counter()
    for rank in range(15):
        next_states=Counter()
        for (i,j,first,chosen),number in current.items():
            for u,v in [(i+1,j),(i,j+1)]:
                if u>7 or v>8:continue
                side=first;step=chosen
                if first is None and (u==7 or v==8):
                    side='A'if u==7 else'B';step=u+v
                next_states[u,v,side,step]+=number
        current=next_states
    for (i,j,side,step),number in current.items():
        if (i,j)!=(7,8):raise ValueError('partial state')
        multiplicities[side,step]+=number
    return multiplicities
class Replay(unittest.TestCase):
    def test_rectangular_cut(self):
        for a in range(1,12):
            for b in range(1,12):
                got=minimal(a,b)
                self.assertEqual(got['axis_cut_edges'],a+b)
                self.assertEqual(len(axis_cut(a,b)),len(routes(a,b)))
                self.assertEqual(len(set(routes(a,b))),a+b)
    def test_every_path_crosses_once(self):
        for a,b in [(1,1),(1,7),(6,1),(2,3),(3,3),(3,4),(7,8)]:
            cut=axis_cut(a,b);rank=central_cut(a,b)
            for selection in itertools.combinations(range(a+b),a):
                r=''.join('A'if i in selection else'B'for i in range(a+b))
                edges={e for e,_ in path(r,a,b)}
                self.assertEqual(len(edges&cut),1)
                self.assertEqual(len(edges&rank),1)
    def test_all_fifteen_required(self):
        orders=routes()
        for w in orders:
            covered={e for x in orders if x!=w for e,_ in path(x)}
            self.assertNotEqual(grid(),covered)
            self.assertEqual(len(central_cut()-covered),1)
    def test_recurrence(self):
        count=recurrence()
        self.assertEqual(sum(count.values()),6435)
        table=all_orders()['first_selection_rank']
        self.assertEqual({(side,int(k)):v for side,row in table.items()for k,v in row.items()},count)
    def test_interior_and_endpoints(self):
        states=defaultdict(set)
        for r in routes():
            for (_,q),e in zip(path(r),projection(r)[0],strict=True):states[q].add(e)
        self.assertEqual(len(states),71)
        self.assertEqual(states.pop((7,8)),{('A',1),('B',1)})
        self.assertTrue(all(len(s)==1 for s in states.values()))
    def test_projected_suffix(self):
        for r in ['AB'*7+'B','BA'*7+'B','B'*8+'A'*7]:
            v=projection(r)[1]
            self.assertEqual([x[1]for x in v[1:]],[9,10,10,11,11])
            self.assertEqual([x[4]for x in v[1:]],[10,12,12,18,18])
            self.assertEqual([x[5]for x in v[1:]],[False,True,True,True,True])
            self.assertEqual(v[-1][2],4 if r.endswith('B')else 3)
    def test_native(self):
        jobs,o=recover();p=prior();s=timeline(jobs,o,p)
        self.assertEqual(source(o,p)['gate_runs'],8)
        v=native(o,p,s)
        self.assertEqual(v['per_mode_edges'],[127]*4)
        self.assertEqual(v['forward_observed']['raw_rows'],720)
        self.assertEqual(v['later_clock_pairs'],{'hold_later_seconds':4,'last_later_seconds':4})
    def test_missing_row(self):
        jobs,o=recover();p=prior();s=timeline(jobs,o,p)
        o['grid.log']=b'\n'.join(line for i,line in enumerate(o['grid.log'].split(b'\n')) if i!=12)
        with self.assertRaises(ValueError):native(o,p,s)
    def test_incomplete_release_not_qualified(self):
        jobs,o=recover();p=prior();s=timeline(jobs,o,p)
        self.assertEqual(s['cargo_exits'],[101,101,101])
        self.assertFalse(s['cargo_build_verified'])
        self.assertFalse(s['root_workspace_clippy_verified'])
        self.assertEqual(json.loads(p['gate-check.json'])['qualification'],'HOLD_NO_GO')
if __name__=='__main__':unittest.main()
