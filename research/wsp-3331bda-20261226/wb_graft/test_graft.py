"""Offline algebra tests and consistency checks on the public aggregate."""
import json
from pathlib import Path
import unittest

import numpy as np

import backprop
import cancel
import generate
import run
import recenter
import storage
import surgery as s

HERE = Path(__file__).resolve().parent


def host_and_donor():
    rng = np.random.default_rng(332)
    spec = dict(embed=(12,64),pos=(5,64),unembed=(10,64),unembed_b=(10,))
    for p in ('l0.','l1.'):
        for k in ('wq','wk','wv','wo'):
            spec[p+k] = (64,64)
        spec.update({p+'w_in':(128,64),p+'b_in':(128,),p+'w_out':(64,128),p+'b_out':(64,)})
    w = {k:(rng.standard_normal(v)/np.sqrt(v[-1])).astype('f') for k,v in spec.items()}
    w[s.EI][80:] = 0
    w[s.EB][80:] = 0
    w[s.EO][:,80:] = 0
    dims = dict(W1=(32,20),b1=(32,),W2=(10,32),b2=(10,))
    d = {k:rng.standard_normal(v).astype('f') for k,v in dims.items()}
    return w,d


class Algebra(unittest.TestCase):
    def test_sparse_inverse(self):
        a = np.random.default_rng(41).normal(size=(19,64))
        right = s.columns(a)
        np.testing.assert_allclose(a@right,np.eye(19),atol=1e-11)
        self.assertEqual(np.count_nonzero(right.any(1)),19)
        with self.assertRaises(s.Abstain):
            s.columns(np.vstack((a,a[0])))

    def test_donor_reconstruction(self):
        d = {k:v.astype(float) for k,v in host_and_donor()[1].items()}
        a,y,margin = s.donor_bias_and_weights(d)
        self.assertGreater(margin,0)
        i,j = np.indices((10,10)).reshape(2,-1)
        x = np.column_stack((np.eye(10)[i],np.eye(10)[j]))
        f = np.maximum(x@d['W1'].T+d['b1'],0)@d['W2'].T+d['b2']
        coords = np.column_stack((x[:,:9]-.1,x[:,10:19]-.1,np.ones(100)))
        np.testing.assert_allclose(np.maximum(coords@a.T,0)@y.T,f,atol=2e-12)

    def test_all_affine_contrasts_and_crossing_rows(self):
        h,d = host_and_donor()
        w = {k:v.astype(float) for k,v in h.items()}
        d = {k:v.astype(float) for k,v in d.items()}
        w[s.EI][:80] = 0
        w[s.EB][:80] = np.linspace(-2,2,80)
        w[s.EI][:6,:6] = np.eye(6)
        w[s.EB][:6] = 0.
        shift = np.zeros(64)
        shift[20] = 40
        centered = np.eye(10)[:,:9]-.1
        taps = np.zeros((2,10,64))
        taps[0,:,:9] = centered
        taps[1,:,9:18] = centered
        sup = lambda x:np.zeros(np.asarray(x).shape[:-1])
        i,j = np.indices((10,10)).reshape(2,-1)
        r = shift+taps[0,i]+taps[1,j]
        old = r+np.maximum(r@w[s.EI].T+w[s.EB],0)@w[s.EO].T+w['l1.b_out']
        x = np.column_stack((np.eye(10)[i],np.eye(10)[j]))
        target = np.maximum(x@d['W1'].T+d['b1'],0)@d['W2'].T+d['b2']
        for wide in (True,False):
            (wi,bi,wo),report = cancel.fixed_readout(w,d,sup,shift,taps,wide)
            self.assertEqual(report['units'],48)
            self.assertEqual(report['unstable'],6)
            final = old+np.maximum(r@wi.T+bi,0)@wo.T
            z = final@w['unembed'].T+w['unembed_b']
            np.testing.assert_allclose(z-z[:,9:],target-target[:,9:],atol=1e-10)
        # Seventh crossing unit exceeds capacity. Refuse rather than discard it.
        w[s.EI][6,6] = 1.
        w[s.EB][6] = 0.
        with self.assertRaises(s.Abstain):
            cancel.fixed_readout(w,d,sup,shift,taps,True)

    def test_negative_guards(self):
        w,d = host_and_donor()
        w[s.EI][80,1] = .01
        with self.assertRaises(s.Abstain):
            s.design(w,d)
        with self.assertRaises(s.Abstain):
            cancel.build(w,d,True)
        with self.assertRaises(ValueError):
            run.measure(w,{s.EI:np.ones_like(w[s.EI])},w)

    def test_static_and_float32(self):
        w,d = host_and_donor()
        delta,meta,variants,_ = s.design(w,d)
        self.assertLessEqual(sum(np.count_nonzero(v) for v in delta.values()),1021)
        self.assertLess(meta['qa_upper'],0.)
        self.assertGreater(meta['first_gap'],36.)
        self.assertGreater(meta['second_gap'],36.)
        i,j = np.indices((10,10)).reshape(2,-1)
        x = np.column_stack((np.eye(10)[i],np.eye(10)[j]))
        target = np.maximum(x@d['W1'].T+d['b1'],0)@d['W2'].T+d['b2']
        seq = np.column_stack((i,j,(i+2*j)%10,(i+j)%10,np.full(100,10)))
        def patched(edit):
            return {k:v+edit[k] if k in edit else v for k,v in w.items()}
        a = run.all_fp32(w,seq)
        b = run.all_fp32(patched(delta),seq)
        np.testing.assert_array_equal(a,b)
        seq[:,4] = 11
        z = run.all_fp32(patched(delta),seq)
        route = run.all_fp32(patched(variants['no_donor_output']),seq)
        contrasts = (z-route)/meta['gain']
        # Synthetic donors need not have a robust margin. Require a small logit error.
        self.assertLess(abs((contrasts-contrasts[:,9:])-(target-target[:,9:])).max(),.25)

    def test_backprop(self):
        rng = np.random.default_rng(934)
        x = rng.normal(size=(7,4))
        off = rng.normal(size=(7,1))
        h = rng.normal(size=(7,3))
        y = np.arange(7)%3
        params = [rng.normal(size=(4,5)),rng.normal(size=(5,3))]
        f = lambda:backprop.objective(x,off,h,y,*params)
        _,grads = f()
        for p,grad in zip(params,grads):
            for idx in np.ndindex(p.shape):
                saved = p[idx]
                p[idx] = saved+1e-6
                b = f()[0]
                p[idx] = saved-1e-6
                a = f()[0]
                p[idx] = saved
                self.assertAlmostEqual((b-a)/2e-6,grad[idx],places=7)


class Precision(unittest.TestCase):
    def test_bf16_ties_and_overflow(self):
        f = np.array([0x3f808000,0x3f818000,0xbf808000,0xbf818000],dtype='<u4').view('<f4')
        expected = np.array([0x3f800000,0x3f820000,0xbf800000,0xbf820000],dtype='<u4')
        np.testing.assert_array_equal(storage.lower(f,'bf16').view('<u4'),expected)
        with self.assertRaises(OverflowError):
            storage.lower(np.array([1e10],dtype='f'),'fp16')
        with self.assertRaises(OverflowError):
            storage.lower(np.array([np.finfo(np.float32).max],dtype='f'),'bf16')

    def test_centering(self):
        w,d = host_and_donor()
        delta,meta,_,_ = s.design(w,d)
        center,taps = recenter.geometry(w,meta,delta)
        for fmt in ('fp16','bf16'):
            raw,repaired,stats = recenter.mix(delta,fmt,center,taps)
            for k in ('embed',s.EI,s.EO):
                np.testing.assert_array_equal(raw[k],repaired[k])
            self.assertLess(stats['center_error_after'],stats['center_error_before']*.001)
            self.assertEqual(stats['value_bytes'],2238)
            r = center+taps[0,1]+taps[1,2]
            calc = lambda p:p[s.EI].astype(float)@r+p[s.EB]
            self.assertLess(abs(calc(delta)-calc(repaired)).max(),
                            stats['variation_bound']+stats['center_error_after']+1e-7)


class Aggregates(unittest.TestCase):
    def test_freeze(self):
        frozen = HERE/'FREEZE.sha256'
        self.assertEqual(generate.sha(frozen.read_bytes()),
                         'd43c0753aefe6efa7a6f674c319b0124bbdc2a577813097cdfc14fa1fe13195f')
        for line in frozen.read_text().splitlines():
            digest,name = line.split()
            self.assertEqual(generate.sha((HERE/name).read_bytes()),digest)

    def test_panel_consistency(self):
        files = HERE/'evidence'
        read = lambda name:json.loads((files/name).read_bytes())
        digest = lambda key:generate.sha((HERE/(key+'.py')).read_bytes())
        cases = []
        for gen in sorted(files.glob('generator*.json')):
            donor,*records = read(gen.name)
            self.assertEqual(donor['commit'],generate.COMMIT)
            self.assertEqual(donor['donor_correct'],100)
            for record in records:
                seed,level = record['seed'],record['level']
                cases.append((seed,level))
                suffix = f'{seed}_L{level}.json'
                main,extra,stress,fix = [read(key+suffix) for key in ('seed','cancel','storage','center')]
                for panel in (main,extra,stress,fix):
                    self.assertEqual((panel['seed'],panel['level']),(seed,level))
                    self.assertEqual(panel['donor'],donor['donor'])
                    self.assertEqual(panel['host'],record['host'])
                    for name,code in panel.get('local',{}).items():
                        self.assertEqual(digest(name),code)
                self.assertEqual(stress['code'],digest('storage'))
                self.assertEqual(fix['code'],digest('recenter'))
                self.assertEqual(main['official_commit'],generate.COMMIT)
                self.assertEqual(main['source'],generate.FILES)
                self.assertFalse(main['official_score'] or extra['official_score'])
                self.assertEqual(main['params'],67658)
                self.assertEqual(main['query_count'],10000)
                self.assertEqual(main['training'],dict(batch=512,steps=2048,initial_seed=80627,lr=.025))
                a = main['arms']
                for patch in list(a.values())+list(extra['tests'].values()):
                    if patch.get('rejected'):
                        continue
                    self.assertLessEqual(patch['changed'],patch['nonzero'])
                    self.assertLessEqual(patch['nonzero'],6765)
                    self.assertTrue(patch['rollback'])
                    self.assertEqual(patch['donor_agree'],patch['qb'])
                if main['rejected']:
                    self.assertEqual(fix['rejected'],main['rejected'])
                    continue
                self.assertEqual(a['static']['delta'],stress['records']['static']['delta'])
                self.assertEqual(a['static']['delta'],fix['delta'])
                self.assertEqual(a['static']['nonzero'],1021)
                self.assertEqual(a['static']['qa_changed'],0)
                self.assertEqual(a['static']['audit']['qa_logits_changed'],0)
                self.assertEqual(a['static']['audit']['qa_active'],0)
                self.assertEqual(a['bp_shared']['nonzero'],a['static']['nonzero'])
                for fmt,v in fix['metrics'].items():
                    self.assertEqual(v['value_bytes'],2238)
                    self.assertLess(v['center_error_after'],v['center_error_before'])
                    self.assertLessEqual(v['written_bias'],33)
                    for key in ('same_bytes','centered'):
                        self.assertTrue(v[key]['rollback'])
                        self.assertLessEqual(v[key]['nonzero'],1021)
                if seed==0:
                    self.assertEqual(a['static']['qb'],10000)
                    self.assertEqual(a['static']['fp32']['prediction_disagreements'],0)
                    self.assertLess(a['misaligned']['qb'],2000)
                    self.assertLess(a['ungated']['qa'],2000)
                    self.assertEqual(a['bp_shared']['qb'],10000)
                    self.assertEqual(a['bp_pull']['qb'],10000)
                    self.assertEqual(extra['tests']['low_norm']['qb'],10000)
                    self.assertLess(extra['tests']['low_norm']['norm'],a['static']['norm']/300)
                    for v in fix['metrics'].values():
                        self.assertEqual(v['centered']['qb'],10000)
                        self.assertLess(v['same_bytes']['qb'],2000)
        self.assertEqual(cases,[(0,0),(0,1),(0,2),(1,2)])

    def test_frozen_transfer(self):
        read = lambda name:json.loads((HERE/'evidence'/name).read_bytes())
        fresh = read('seed1_L2.json')
        low = read('cancel1_L2.json')['tests']['low_norm']
        self.assertEqual(fresh['arms']['static']['qb'],10000)
        self.assertEqual(fresh['arms']['bp_shared']['qb'],10000)
        self.assertEqual(fresh['arms']['bp_native']['qb'],10000)
        self.assertEqual(fresh['arms']['bp_pull']['qb'],10000)
        self.assertEqual(fresh['arms'][fresh['server_choice']]['qb'],8593)
        self.assertEqual(low['qb'],10000)
        self.assertLess(low['norm'],600)
        self.assertLess(low['qa_logit_drift'],1e-6)
        fix = read('center1_L2.json')['metrics']
        for fmt,raw in (('fp16',1200),('bf16',800)):
            self.assertEqual(fix[fmt]['same_bytes']['qb'],raw)
            self.assertEqual(fix[fmt]['centered']['qb'],10000)
            self.assertEqual(fix[fmt]['centered']['qa_logit_max_error'],0.)
            self.assertEqual(fix[fmt]['written_bias'],33)
        pair = read('transport.json')
        self.assertEqual(pair['code'],generate.sha((HERE/'transport.py').read_bytes()))
        self.assertEqual(pair['surgery'],fresh['local']['surgery'])
        self.assertEqual(pair['blocked'],{})
        self.assertEqual(pair['donor_conflicts'],9000)
        self.assertEqual(len(pair['results']),2)
        for i,recipient in enumerate(pair['results']):
            original = read(f'seed{i}_L2.json')
            self.assertEqual(recipient['host'],original['host'])
            self.assertEqual(pair['donors'][i],original['donor'])
            self.assertEqual(recipient['audit'],dict(route_same=True,switched_together=9000,
                                                     changed_when_agreeing=0))
            for j in (0,1):
                key=f'h{i}d{j}'
                right=recipient['cases'][key]
                wrong=pair['results'][1-i]['cases'][key]
                self.assertEqual(right['delta'],wrong['delta'])
                self.assertTrue(right['rollback'] and wrong['rollback'])
                self.assertEqual(right['qb'],10000)
                self.assertEqual(right['qa_changed'],0)
                self.assertLessEqual(wrong['qb'],1300)
                if i==j:
                    self.assertEqual(right['delta'],original['arms']['static']['delta'])


if __name__ == '__main__':
    unittest.main()
