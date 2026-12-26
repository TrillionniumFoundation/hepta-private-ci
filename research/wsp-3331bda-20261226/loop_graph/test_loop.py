"""Numerical and structural checks additional to the two prewritten protocols."""
from pathlib import Path
import unittest
from source import (NET, TASKS, VERIFIED, HERE, json, np, graph, chain, official,
                    runner, load_dense, sources)
from replay import inspect
import dense
import compact
import repair


class LoopTests(unittest.TestCase):
    def test_one_hop(self):
        rng = np.random.default_rng(534981)
        n = 0
        for value in range(100):
            for step in (*range(-9,0),*range(1,10)):
                y = value+step
                if 0 <= y < 100:
                    sample = chain([63,62],[value,y],rng,'one_hop')
                    self.assertEqual(official(sample), y)
                    n += 1
        self.assertEqual(n,1710)

    def test_noise_and_unreachable(self):
        rng=np.random.default_rng(8391)
        # Several paths, a cycle, an isolated vertex, and a direct shortcut.
        nodes = [0,1,2,3,4,63]
        arcs = [(0,1),(0,2),(1,2),(2,3),(1,3),(3,0),(0,4),(4,3)]
        for source, dest, distance in [(0,3,2),(3,1,2),(63,2,64),(63,63,0)]:
            case = graph(nodes,arcs,source,dest,rng,'fork')
            audit = inspect(case)
            self.assertEqual(audit['answer'],distance)
            self.assertEqual(audit['err'],0.)
            active = runner.forward(NET['graph'],case.ids(),0,case.depth)
            self.assertEqual(int(active.argmax()),distance)
        for length in (430,431):
            last_reached = length-2
            best = max(2*last_reached*i-i*i for i in range(64))
            self.assertEqual(best>50000,length>=431)

    def test_gradient_under_rescaling(self):
        for task in TASKS:
            for scale in (.75,1.5):
                items = repair.training(task)
                ids = [c.ids() for c in items]
                labels = np.array([c.answer for c in items])
                w, correct = repair.damage(task,scale)
                key,index = repair.address(task)
                loss, prediction, gradient = dense.run(task,w,ids,labels,repair.COORDS[task])
                base = 0. if task=='graph' else 40.
                expected = base+(labels-base)/4
                self.assertLess(abs(prediction-expected).max(),1e-8)
                analytic = 2*np.mean((prediction-labels)*(labels-base))/correct
                self.assertAlmostEqual(gradient,analytic,places=7)
                w[key][index] = correct
                self.assertLess(dense.run(task,w,ids,labels)[0],1e-16)

    def test_stored_formats(self):
        for task in TASKS:
            count = sum(np.count_nonzero(v) for v in load_dense(task).values())
            for dtype in ('f2','bf16'):
                data, audit = compact.adapt(task,dtype,task=='graph',True)
                self.assertEqual(audit['value_bytes'],2*count)
                gaps=compact.circuits(task,data)
                self.assertGreater(gaps['min_address_margin'],0)
                self.assertGreater(gaps['min_numeric_margin'],0)
                cases = repair.training(task)
                sparse = compact.generic(task,data)
                dense_pred = dense.run(task,data,[c.ids() for c in cases]).argmax(axis=-1)
                self.assertEqual(dense_pred.tolist(), [official(c,sparse) for c in cases])

    def test_archive(self):
        for filename in ('replay','ablate','compact','repair'):
            result = json.loads((HERE/(filename+'.json')).read_text())
            self.assertEqual(result['verified'],VERIFIED)
            self.assertEqual(result['source'],sources(*result['source'].keys()))
        data = json.loads((HERE/'replay.json').read_text())['result']
        for task in TASKS:
            agg = data[task]['stats']['aggregate']
            self.assertEqual(agg['max_state_error'],0.)
            self.assertEqual(agg['correct']['full'],agg['n'])
        self.assertEqual(data['boundaries']['complete']['fixed'],1)
        self.assertEqual([x['removed'] for x in data['boundaries']['drift']],[64,63])


if __name__=='__main__':
    unittest.main()
