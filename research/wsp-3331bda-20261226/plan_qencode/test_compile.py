"""Fast(er) independent certificate checks. Full optimizer repetition is separate."""
import unittest,itertools
from copy import deepcopy
from replay import biases,violation
from cover import *
from geometry import rational_solve
from minimal import verify_cuts
from support import integer_bound
from collateral import study


def get(name):
    return json.loads((HERE/(name+'.json')).read_bytes())


class Certificates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w,cls.stops=routes()
        cls.g={i:Geometry(cls.w[i],sc.first(cls.w[i]),cls.stops[i]) for i in TARGET}

    def test_sources(self):
        for stem in ('replay','proof','storage','cardinal','complete','collateral','joint',
                     'cover','pareto','gradient'):
            for name,pin in get(stem)['sources'].items():
                self.assertEqual(sha((HERE/name).read_bytes()),pin,name)
        self.assertEqual(get('support')['storage'],sha((HERE/'storage.json').read_bytes()))
        self.assertEqual(get('support')['script'],sha((HERE/'support.py').read_bytes()))
        self.assertEqual(get('proof')['proposal'],TV)
        self.assertEqual(get('replay')['archive'],sc.E6)
        with self.assertRaises(ValueError):
            bind(self.w,{i:r for i,r in self.stops.items() if i!=675})

    def test_all_bias_cycles(self):
        info=get('replay')
        self.assertEqual(set(map(int,info['bias'])),set(info['summaries']['bias']['failed_indices']))
        self.assertEqual(len(info['bias']),48)
        counts=Counter()
        for k,proof in info['bias'].items():
            i=int(k)
            p=self.w[i]
            n=sc.first(p)
            tree=sc.target(n,self.stops[i])
            # The per-row bound applies on all bias counterexamples too.
            for state,pred,*_ in n.values():
                self.assertLessEqual(max(abs(inputs(p,state,pred))),1.)
            weak=biases(p,n,tree,-2*NOISE)
            gap,cycle=violation(weak)
            self.assertEqual(proof,dict(reason='positive_cycle',cycle=list(cycle),total=str(gap)))
            self.assertGreater(gap,F(3,1000))
            counts[len(cycle)]+=1
        self.assertEqual(counts,Counter({2:33,3:13,4:2}))

    def test_exact_from_saved_rows_no_numerical_optimizer(self):
        for i,g in self.g.items():
            rec=get('proof')['worlds'][str(i)]
            self.assertEqual(g.pin,rec['matrix'])
            for row in rec['origin']:
                gap=F(row['requested'])
                rhs=g.rhs(gap)
                support=row['support']
                normals=[g.matrix[k][:147] for k in support]
                b=[rhs[k] for k in support]
                gram=[[dot(u,v) for u in normals] for v in normals]
                y=rational_solve(gram,b)
                self.assertGreaterEqual(min(y),0)
                u=[dot(y,col) for col in zip(*normals)]
                self.assertTrue(all(dot(u,c[:147])>=v for c,v in zip(g.matrix,rhs)))
                self.assertGreaterEqual(g.immutable,gap)
                self.assertEqual(dot(u,u),dot(b,y))
                self.assertEqual(dot(u,u)*F(g.common,g.scale)**2,F(row['cost']))
                self.assertGreater(F(row['cost']),CAP**2)
                self.assertEqual(sq_interval(F(row['cost'])),row['interval'])

    def test_links_and_rejection(self):
        for i,g in self.g.items():
            rec=get('proof')['worlds'][str(i)]
            cut=rec['necessary']
            self.assertEqual(verify_cuts(g,i,cut['witnesses']),cut['dual_lower'])
            with self.assertRaises(ValueError):
                verify_cuts(g,i,cut['witnesses'][:-1])
            bad=deepcopy(cut['witnesses'][0]['dual'])
            bad[0][1]=-1
            with self.assertRaises(ValueError):
                g.witness(bad,-NOISE)
            direct=g.witness(rec['skip_only']['dual'],-NOISE)
            self.assertLessEqual(sum(direct.extra[j] for j in EXTRA[i]),direct.threshold)

    def test_cardinality(self):
        for i,g in self.g.items():
            k=str(i)
            lo=get('support')['rows'][k]['union']
            self.assertEqual(integer_bound(g,UNION,lo['dual']),lo['lower'])
            for gamma in GAMMAS[1:]:
                row=get('cardinal')['rows'][k][str(gamma)]
                verify(g,row['proof'],gamma)
                self.assertEqual(row['proof']['minimum'],len(row['active']))
                for mode in ('direct','bp'):
                    d,info=fit(g,row['active'],gamma,mode)
                    actor,rec=load(d)
                    stored=row['results'][mode]['record']
                    self.assertEqual(rec['archive'],stored['archive'])
                    self.assertEqual(rec['words'],len(row['active']))
                    self.assertEqual(rec['cost'],stored['cost'])
                    p=self.w[i]
                    target=sc.target(sc.first(p),self.stops[i])
                    self.assertEqual(na.present(p,actor),target)
                    states,actions,labels=na.check(p,target)
                    actions.update({k:4+int(v) for k,v in labels.items()})
                    for key,s in states.items():
                        q=vector(actor.predict(p,s)['q'])
                        a=actions[key]
                        self.assertGreaterEqual(min(q[a]-q[j] for j,t in enumerate(CTX.legal(p,s))
                            if t and j!=a),gamma)
        bad=get('cardinal')['rows']['1731'][str(GAMMAS[2])]['proof']
        bad['supplemental']=[]
        with self.assertRaises(ValueError):
            verify(self.g[1731],bad,GAMMAS[2])

    def test_store_reject(self):
        for entry in (np.zeros(150),np.r_[np.zeros(150),float('nan')],
                      np.r_[np.zeros(150),float(CAP)+1.e-10]):
            with self.assertRaises(ValueError):
                load(entry)
        with self.assertRaises(ValueError):
            Adapter(BASE,[[1,0.],[1,.1]])
        self.assertEqual(load(np.r_[np.zeros(150),float(CAP)])[1]['cost'],str(CAP**2))

    def test_recovery_and_alias(self):
        rec=get('complete')
        for r in rec['arms'].values():
            self.assertEqual(r['original_success_count'],192)
            for z in r['recovery'].values():
                self.assertEqual((z['reloaded_targets'],z['verified_states']),(194,2111))
                self.assertLess(z['max_norm'],float(CAP))
        i=675
        p=self.w[i]
        a=rec['risk'][str(i)]
        sig=[]
        for path in (a['target_path'],a['aliases'][0]['path']):
            s=CTX.initial(p)
            for act,e in path:
                self.assertTrue(CTX.legal(p,s)[act])
                self.assertIn(e,sc.events(p,s,act))
                s=sc.next_state(p,s,act,e)
            sig.append(signature(p,s,BASE.predict(p,s)))
        self.assertEqual(sig[0],sig[1])
        self.assertNotEqual(a['target_charges'],a['aliases'][0]['charges'])

    def test_single_state_certificates(self):
        reference=get('collateral')
        self.assertEqual(pack(study(reference['worlds'])),pack(reference))

    def test_exhaustive_hitting_lower_bound(self):
        for i in TARGET:
            rec=get('cover')['rows'][str(i)]
            sets=[set(edge) for edge,y in rec['cuts']]
            vertices=sorted(set.union(*sets))
            k=rec['lower']-get('collateral')['worlds'][str(i)]['proven']['full']
            # An independent enumeration at k-1. Any smaller cover could be padded.
            self.assertFalse(any(all(not s.isdisjoint(z) for s in sets)
                                 for z in itertools.combinations(vertices,k-1)))
            self.assertEqual(rec['lower'],rec['upper'])
            self.assertEqual(len(hit(sets,[0])),k)

    def test_joint_and_full_cover(self):
        for i in TARGET:
            k=str(i)
            task=Task(self.w[i],self.stops[i],get('collateral')['worlds'][k]['rows'])
            rec=get('cover')['rows'][k]
            task.replay(rec)
            bad=deepcopy(rec)
            bad['cuts'][0][1][0][1]=0
            with self.assertRaises(ValueError):
                task.replay(bad)
            for kind in ('full','subset'):
                r=get('joint')['rows'][k][kind]['joint']
                if r['status']=='impossible':
                    ids=[task.keys.index(h) for h in r['steps']]
                    old=get('collateral')['worlds'][k]['rows']
                    self.assertFalse({v['key'] for v in old if v[kind]}.intersection(r['steps']))
                    z=task.exact(ids)
                    sub=get('cardinal')['rows'][k][str(GAP)]['active']
                    self.assertTrue(blocked(z,COLS if kind=='full' else [COLS[u] for u in sub],r['dual']))

    def test_147_witness_and_gradient(self):
        for i in TARGET:
            k=str(i)
            top=get('cover')['rows'][k]['lower']
            sparse=get('pareto')['rows'][k]
            rows=get('gradient')['rows'][k]
            self.assertEqual(sparse['arms']['direct']['archive'],rows['direct']['archive'])
            for mode in ('direct','scaled','gradient'):
                self.assertTrue(rows[mode]['all_pass'])
                self.assertEqual(rows[mode]['observed_changes'],top)
                self.assertLessEqual(rows[mode]['words'],147)
                self.assertLessEqual(rows[mode]['solver'].get('calls',0),2048)
            self.assertFalse(rows['bp']['all_pass'])


if __name__=='__main__':
    unittest.main()
