"""Run with Python 3.12 on Linux and an original, trusted Chain source tree."""
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from multiprocessing import get_context
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from protocol import CAP, MEMBERS, Q, chain_source, initialize, key, measurement, plan, project, request
from witness import LostReply, NoQuorum, path


FAMILY, SOURCE, PURPOSE = map(key, ['family', 'source', 'job'])
READ = ['read', 0]


def example(n=3, purpose=PURPOSE, source=SOURCE, offset=0):
    ids = [key('member', j) for j in range(offset, offset+n)]
    spec = plan(source, purpose, key('parent'), key('candidate'), key('design'), ids)
    rows = [measurement(m, 1, 0, 0, 0) for m in ids]
    return spec, rows


def send(args):
    base, cmd = args
    return request(base, FAMILY, cmd)[0]


def recover(base, chain_path, peers):
    _, state = request(base, FAMILY, READ, peers=peers)
    return project(chain_source(chain_path), state)


class Validation(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)/'log'
        initialize(self.base, FAMILY)

    def post(self, *fields, **kwargs):
        result, self.s = request(self.base, FAMILY, list(fields), **kwargs)
        return result

    def test_family_scope(self):
        spec, rows = example()
        self.assertEqual(self.post('reserve', 0, spec), 'reserved')
        self.assertEqual(self.post('reserve', 0, spec), 'repeat')
        self.assertEqual(self.post('reserve', 0, example(offset=9)[0]), 'occupied')
        self.assertEqual(self.post('reserve', 0, example(3,key('other'),key('two'),2)[0]), 'exposed')
        self.assertEqual(self.post('grades', 0, SOURCE, PURPOSE, 1, rows[1:]), 'gap')
        self.assertEqual(self.post('grades', 0, SOURCE, PURPOSE, 0, rows[:2]), 'graded')
        self.assertEqual(self.post('withdraw', 0, SOURCE), 'withdrawn')
        self.assertEqual(self.post('grades', 0, SOURCE, PURPOSE, 2, rows[2:]), 'retired')
        self.assertEqual(self.post('reserve', 0, example(3,key('other'),key('two'),2)[0]), 'exposed')
        self.assertEqual(self.post('handoff', 0), 'moved')
        self.assertEqual(self.post('reserve', 1, example(1,key('other'),key('two'),3)[0]), 'reserved')
        out = project(chain, self.s)
        self.assertEqual(out['risk_spent'], '1/30')
        self.assertEqual([(x['closed'],x['outstanding'],x['alpha'],x['withdrawn'])
                          for x in out['trials']], [(2,1,'1/40',True),(0,1,'1/120',False)])

    def test_measurement_identity(self):
        spec, rows = example()
        self.post('reserve', 0, spec)
        self.assertEqual(self.post('grades', 0, SOURCE, PURPOSE, 0, rows[::-1]), 'wrong roster')
        bad = [*rows[:2], measurement(rows[2][0],0,0,0,Q(1,3))]
        self.assertEqual(self.post('grades', 0, SOURCE, PURPOSE, 0, rows), 'graded')
        self.assertEqual(self.post('grades', 0, SOURCE, PURPOSE, 0, rows), 'repeat')
        self.assertEqual(self.post('grades', 0, SOURCE, PURPOSE, 0, bad), 'conflict')
        self.assertEqual(self.post('observe', 0, SOURCE, PURPOSE, key('wrong')), 'unmatched')
        self.assertEqual(self.post('observe', 0, SOURCE, PURPOSE, key('done',FAMILY,spec,rows)), 'recorded')
        trial, = project(chain, self.s)['trials']
        self.assertTrue(trial['observed'])
        self.assertFalse(trial['historical_match'])

    def test_unknown_and_excess_cost_lock_risk(self):
        spec, rows = example()
        self.post('reserve', 0, spec)
        bad = [*rows[:2], measurement(rows[2][0],0,0,0,Q(1,3))]
        self.assertEqual(self.post('grades', 0, SOURCE, PURPOSE, 0, bad), 'cost outside contract')
        self.assertEqual(self.post('grades', 0, SOURCE, PURPOSE, 0, rows), 'unresolved')
        other, more = example(4, key('other'), offset=3)
        self.post('reserve', 0, other)
        self.post('grades', 0, SOURCE, other[1], 0, more[:1])
        self.post('unresolved', 0, SOURCE, other[1])
        self.post('handoff', 0)
        self.assertEqual(self.post('grades', 1, SOURCE, other[1], 1, more[1:]), 'unresolved')
        out = project(chain, self.s)
        self.assertEqual(out['risk_spent'], '1/30')
        self.assertEqual([(t['closed'], t['outstanding'], t['unresolved']) for t in out['trials']],
                         [(0,3,'cost outside contract'),(1,3,'missing grade or cost')])

    def test_no_quorum_no_new_grant(self):
        self.post('reserve', 0, example()[0])
        for i in range(3):
            path(self.base, i).unlink()
        with self.assertRaises(NoQuorum):
            self.post('handoff', 0)
        self.assertFalse(any(path(self.base,i).exists() for i in range(3)))

    def test_reply_loss_all_majorities(self):
        spec, rows = example(1)
        command = ['grades', 0, SOURCE, PURPOSE, 0, rows]
        counts = []
        for cut in range(6):
            accepted = 0
            for i, group in enumerate(combinations(MEMBERS, 3)):
                base = self.base.parent/f'{cut}-{i}'
                initialize(base, FAMILY)
                request(base, FAMILY, ['reserve', 0, spec])
                with self.assertRaises(LostReply):
                    request(base, FAMILY, command, cut=cut)
                _, state = request(base, FAMILY, ['handoff', 0], peers=group)
                accepted += len(state.rows[PURPOSE])
                self.assertEqual(request(base, FAMILY, command)[0], 'old epoch')
                result, state = request(base, FAMILY, ['grades', 1, *command[2:]])
                self.assertIn(result, ('graded','repeat'))
                record = project(chain, state)
                self.assertEqual((record['risk_spent'],record['trials'][0]['closed']), ('1/40',1))
            counts.append(accepted)
        self.assertEqual(counts, [0,6,9,10,10,10])
        print('original completions after lost replies:', counts, flush=True)

    def test_concurrent_restart(self):
        spec, rows = example(64)
        binding = key('done', FAMILY, spec, rows)
        for op, cmd in [('reserved',['reserve', 0, spec]),
                        ('graded',['grades', 0, SOURCE, PURPOSE, 0, rows]),
                        ('recorded',['observe', 0, SOURCE, PURPOSE, binding])]:
            with ProcessPoolExecutor(4, mp_context=get_context('spawn')) as workers:
                outcomes = list(workers.map(send, [(self.base, cmd)]*12))
                self.assertEqual(sorted(outcomes), sorted([op]+['repeat']*11))
        self.post('handoff', 0)
        self.assertEqual(self.post('observe', 1, SOURCE, PURPOSE, binding), 'repeat')
        self.assertEqual(self.post('withdraw', 1, SOURCE), 'withdrawn')
        self.assertEqual(self.post('observe', 1, SOURCE, PURPOSE, binding), 'retired')
        expected = project(chain, self.s)
        with ProcessPoolExecutor(2, mp_context=get_context('spawn')) as workers:
            futures = [workers.submit(recover, self.base, upstream, peers)
                       for peers in [(0,1,2),(2,3,4)]]
            for f in futures:
                self.assertEqual(f.result(timeout=90), expected)
        trial, = expected['trials']
        self.assertTrue(trial['withdrawn'] and trial['historical_match'])
        self.assertFalse(expected['settlement_authorized'])

    def test_untrusted_fresh_genesis_counterexample(self):
        spec, _ = example()
        self.post('reserve', 0, spec)
        other = self.base.parent/'clone'
        initialize(other, FAMILY)
        self.assertEqual(request(other,FAMILY,['reserve',0,spec])[0],'reserved')


if __name__ == '__main__':
    upstream = Path(sys.argv.pop(1)).resolve(strict=True)
    chain = chain_source(upstream)
    unittest.main(verbosity=2)
