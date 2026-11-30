"""Independent controls for the bounded original-case verifier."""
from fractions import Fraction as F
import json
from pathlib import Path
import tempfile
import unittest
import numpy as np
import reproduce as R


def state(**updates):
    value = dict(done=0,fuel=10,jobs_done=0,passenger=0,passenger_dest_x=0,
        passenger_dest_y=0,passenger_loc_x=0,passenger_loc_y=4,x=2,y=2)
    value.update(updates)
    return tuple(value[n] for n in R.FEATURES)


def layers():
    result = []
    for a,b in ((32,10),(32,32),(6,32)):
        result.append(dict(W=np.zeros((a,b)).tolist(),b=np.zeros(a).tolist()))
    result[0]['W'][0][1] = .5
    result[0]['W'][1][8] = -1
    result[0]['b'][1] = 2
    result[1]['W'][0][0] = .5
    result[1]['W'][0][1] = 1
    result[2]['W'][0][0] = -2
    result[2]['W'][1][0] = 1
    result[2]['b'][2] = .5
    return result


class Controls(unittest.TestCase):
    def test_original_prism_guards_simultaneous_drop_and_zero_fuel_gas(self):
        raw=(Path(__file__).parent/'vendor/prism_files/transporter.prism').read_bytes()
        self.assertEqual(R.pin(raw),dict(bytes=11431,sha256='ae8b52ba2929b5d0f5498f65d01e86c9d8740b49f7205f44f2e81a7de00827c6'))
        m=R.Model(raw)
        self.assertEqual(m.initial,state())
        init=m.transitions(state(),m.available(state())['WEST'])
        self.assertEqual(init,{state(x=1,fuel=9):F(1)})
        at=state(x=1,y=2,fuel=0)
        self.assertEqual(sorted(m.available(at)),['EAST','NORTH','SOUTH','WEST'])
        self.assertEqual(m.transitions(at,m.available(at)['WEST']),{state(x=0,y=2,fuel=10):F(1)})
        pick=state(x=0,y=4,fuel=5,passenger_loc_x=4,passenger_loc_y=4)
        self.assertIn('PICK_UP',m.available(pick))
        self.assertEqual(m.transitions(pick,m.available(pick)['PICK_UP']),
            {state(x=0,y=4,fuel=4,passenger=1,passenger_loc_x=4,passenger_loc_y=4):F(1)})
        drop=state(x=0,y=0,fuel=5,passenger=1)
        transitions=m.transitions(drop,m.available(drop)['DROP'])
        colors=((0,4),(0,0),(4,4),(3,0))
        expected={state(x=0,y=0,fuel=4,jobs_done=1,passenger_loc_x=a,passenger_loc_y=b,
            passenger_dest_x=c,passenger_dest_y=d):F(1,16) for a,b in colors for c,d in colors}
        self.assertEqual(transitions,expected)
        self.assertEqual(m.terminal(state(passenger=1,fuel=3)),0)
        self.assertEqual(m.terminal(state(jobs_done=2,passenger=1,fuel=3)),1)

    def test_dyadic_circuit_against_fraction_and_refuse_noncertified_bound(self):
        source=layers();domains={n:(0,10) for n in R.FEATURES}
        n=R.Network(json.dumps(dict(layers=source)).encode(),domains)
        for x in (state(),state(fuel=1,x=4),state(fuel=0,x=0)):
            expected=[F(v) for v in x]
            for i,layer in enumerate(source):
                expected=[sum((F(w)*h for w,h in zip(row,expected)),F(b)) for row,b in zip(layer['W'],layer['b'])]
                if i<2:expected=[max(F(0),v) for v in expected]
            raw,e,action=n.forward(x,R.Work())
            self.assertEqual([F(v,1<<e) for v in raw],expected)
            self.assertEqual(action,max(range(6),key=lambda i:expected[i]))
        source[2]['W'][0][0]=float(1<<25)
        with self.assertRaises(ValueError):R.Network(json.dumps(dict(layers=source)).encode(),domains)

    def test_exact_branch_to_closed_deterministic_cycle(self):
        root=state(jobs_done=0);loop=state(jobs_done=1,fuel=0);goal=state(jobs_done=1,fuel=1)
        class Graph:
            initial=root
            def terminal(self,s):return F(1) if s==goal else None
            def available(self,s):return {'EAST':'chosen'}
            def transitions(self,s,b):return {loop:F(1,2),goal:F(1,2)} if s==root else {loop:F(1)}
        class N:
            bounds=[]
            def forward(self,s,w):
                w.check('network_calls');return (10,0,0,0,0,0),0,0
        result=R.check_policy(Graph(),N(),R.Work())
        self.assertEqual(result['probability'],dict(numerator='1',denominator='2'))
        self.assertEqual(result['fallback_states'],2)
        self.assertEqual(result['closed_cycles'],[[list(loop)]])
        class Bad(Graph):
            def transitions(self,s,b):return {root:F(1,2),goal:F(1,2)}
        with self.assertRaises(ValueError):R.check_policy(Bad(),N(),R.Work())

    def test_changed_whole_input_refuses_before_any_network(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp);(p/'input').mkdir();(p/'input'/'x').write_bytes(b'changed')
            spec=dict(status='FROZEN_PUBLIC_REPLAY',author_commit='4788369830edb55a2bed65ca9126dab53d3b4139',inputs={'x':R.pin(b'original')})
            (p/'protocol.json').write_bytes(R.canonical(spec))
            self.assertEqual(R.execute(p/'input',p/'protocol.json',p/'output'),1)
            result=json.loads((p/'output'/'RESULT.json').read_bytes())
            self.assertEqual(result['work'].get('network_calls',0),0)
            self.assertEqual(result['status'],'FAILED')
            self.assertFalse(result['original_author_weights_replayed'])
            self.assertEqual(result['completed_original_policy_stages'],[])


if __name__=='__main__':unittest.main()
