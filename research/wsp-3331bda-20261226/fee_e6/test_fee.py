import unittest
from shared import (tests, F, HERE, codec, E6, json, CTX, OWN, MODEL, context, guard,
                    o, digest, pins, graph, attached, policy_rows, feature, BASE, risk, np)
import evaluate as ev
import global_audit as audit


class TestFee(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.envs = (OWN, context.load_independent(codec.decode(E6)['nominal_raw'],31))
        cls.settings = ev.load()
        cls.eta = cls.settings[0]
        cls.samples = tests()

    def test_tail_and_formulas(self):
        rows = [{'payoff':{F(-1):F(1,10), F(1):F(9,10)},'calls':F(1)},
                {'payoff':{F(-2):F(1,50), F(2):F(49,50)},'calls':F(2)}]
        self.assertEqual(ev.tail_atom(rows),1)
        for i in range(112):
            c = F(i,100)
            self.assertLess(c,self.eta)
            z = max(c+1-self.eta,0)
            self.assertEqual(risk.terms(c,self.eta)[1],5*z/(2+5*z))
        self.assertEqual(feature(F(0),self.eta),feature(F(1,20),self.eta))

    def test_all_arms_against_rational_full_graph(self):
        for cases in self.samples.values():
            for p in cases[:2]:
                plans = ev.plan(p,*self.settings)
                e6 = guard.plan(p)[1]
                self.assertEqual(plans['e6'],e6['e6'])
                self.assertEqual(plans['all_paths'],e6['decoder_only'])
                for law in self.envs:
                    observed = ev.score(p,plans,law,self.eta)
                    states, data, post, aug = graph(p,law)
                    g = attached(states,data,post,aug)
                    keys = [context.canonical(s) for s in states]
                    for label, table in plans.items():
                        actions = bytes(table.get(keys[i],4) for i,c in aug['keys'])
                        pmf = g.score(actions)
                        for field in ('payoff','mean','calls','fees'):
                            self.assertEqual(pmf[field],observed[label][field])
                        self.assertEqual(pmf['completion'],observed[label]['submit'])
                        self.assertEqual((pmf['completion']-pmf['mean']-pmf['fees'])/2,
                                         observed[label]['wrong'])

    def test_original_bellman_and_zero_cost_translation(self):
        for p in [self.samples['iid'][0],self.samples['stress'][0]]:
            for law in self.envs:
                g = audit.build(p,law)
                for mandatory in (False,True):
                    rows, act, val = policy_rows(g,self.eta,mandatory)
                    packed, ref = o.bellman(g,self.eta,'fixed_terminal' if mandatory else 'full')
                    self.assertEqual((act,val),(packed,ref))
                    self.assertEqual(risk.support_value(g.score(act),self.eta)-self.eta/4,val)
                    without = audit.erase(g,self.eta,mandatory)
                    for n in sorted(g.active)[::max(1,len(g.active)//3)]:
                        fee = g.aug['keys'][n][1]
                        shifted, _, _ = policy_rows(g,self.eta+fee,mandatory)
                        self.assertEqual(without(n),{a:v+fee for a,v in shifted[n].items()})
                    policy = audit.receding_policy(g,self.eta,mandatory)
                    self.assertLessEqual(risk.support_value(g.score(policy),self.eta)-self.eta/4,val)

    def test_raw_confirmation(self):
        stats = json.loads((HERE/'raw.json').read_text())
        self.assertEqual(stats['source'],pins('train.py','evaluate.py','raw_confirm.py',
                                            'RAW_PROTOCOL.md','trained.json'))
        self.assertEqual(F(stats['eta']),self.eta)
        self.assertFalse(stats['adopted'])
        self.assertEqual(stats['n'],256)
        for name, panel in stats['panels'].items():
            self.assertNotEqual(panel['worlds'],digest(self.samples[name]))
            for law in ('learned','independent'):
                rows = panel[law]['metrics']
                for key in ('raw_fee50','raw_fee50_adam','raw_q150','raw_q150_adam'):
                    r = rows[key]
                    self.assertAlmostEqual(r['mean'],r['submit']-2*r['wrong']-r['fees'])
                    self.assertAlmostEqual(r['J'],r['mean']-r['pooled_CVaR95']/4-r['calls']/100)
                    if key.startswith('raw_fee'):
                        self.assertEqual(r['calls'],rows['e6']['calls'])
                    else:
                        self.assertEqual(r['submit'],1.)

    def test_hashes_and_identity(self):
        result = json.loads((HERE/'results.json').read_text())
        global_report = json.loads((HERE/'global.json').read_text())
        resolved = json.loads((HERE/'resolution.json').read_text())
        self.assertEqual(result['sources'],pins('trained.json','evaluate.py'))
        self.assertEqual(global_report['source'],pins('global_audit.py'))
        self.assertEqual(resolved['source'],pins('global.json','resolution.py','trained.json'))
        self.assertFalse(result['adopted'])
        self.assertTrue(np.all(BASE.network['w1'][:,3] == 0))
        for k,cases in self.samples.items():
            entry = result['panels'][k]
            self.assertEqual(entry['worlds'],digest(cases))
            self.assertEqual(entry['first32'],global_report['first32'][k])
            for law in ('learned','independent'):
                for stat in entry[law]['metrics'].values():
                    self.assertAlmostEqual(stat['J'],stat['mean']-.25*stat['pooled_CVaR95']-.01*stat['calls'])
                    self.assertAlmostEqual(stat['mean'],stat['submit']-2*stat['wrong']-stat['fees'])
                    self.assertAlmostEqual(stat['submit']+stat['abstain'],1.)
                    self.assertGreaterEqual(stat['J']+1e-13,stat['F_eta'])
                for mode in ('full','must_submit'):
                    cert = global_report['panels'][k][law][mode]['certificate']
                    self.assertGreaterEqual(F(cert['upper_exact']),F(cert['j_lower_trillionths'],10**12))
                    self.assertLess(cert['gap_upper'],2e-6)


if __name__ == '__main__':
    unittest.main()
