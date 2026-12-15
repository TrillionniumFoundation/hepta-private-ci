"""Counterfactual and metric checks with no CREMA-D data dependency."""
import unittest
from review import (c, np, m, PARAM, residual_bank, score_batch, fit, predict, grid,
                    references, profile, LIMIT, observed, scale)


class Context(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        actors = np.repeat(np.arange(24),12)
        texts = ["DFA"]*4+["TIE"]*4+["IOM"]*4
        rng = np.random.default_rng(55)
        audio = rng.integers(256,size=(len(actors),48,40))/255.
        frames = rng.integers(256,size=(len(actors),13,10,10))/255.
        cls.data = (actors, texts*24, np.tile(np.arange(4), len(actors)//4), audio, frames)
        cls.tr = c.groups(cls.data)
        cls.bank = residual_bank(cls.tr, PARAM)
        cls.seen = references(cls.data,cls.tr[0],"original",{},set())[0]
        cls.spec = list(grid())[15]
        cls.params = fit(cls.tr, cls.seen, cls.spec)

    def test_unseen_utterance_independence(self):
        a,w,e,s,v = self.data
        new_s, new_v = s.copy(), v.copy()
        new_s[np.asarray(w)!="DFA"] = np.nan
        new_v[np.asarray(w)!="DFA"] = np.nan
        both = references((a,w,e,new_s,new_v), self.tr[0],"original",{},set())[0]
        original = predict(self.params, self.seen[:2], self.bank, self.spec)
        hidden = predict(self.params, both[:2], self.bank, self.spec)
        single = predict(self.params, [self.seen[0]], self.bank, self.spec)
        for p,q,r in zip(original,hidden,single,strict=True):
            np.testing.assert_array_equal(p,q)
            np.testing.assert_array_equal(p[:1],r)
            self.assertTrue(np.isfinite(p).all())
            np.testing.assert_array_equal(np.rint(255*p),255*p)

    def test_original_missing_label(self):
        a,w,e,s,v = self.data
        keep = np.arange(len(a)) != 1
        src = a[keep], np.array(w)[keep], e[keep], s[keep], v[keep]
        both, coverage = references(src,[0],"original",{},set())
        self.assertEqual(coverage["original_fallback"],1)
        np.testing.assert_equal(both[0][1][0,1],v[3])

    def test_guard(self):
        with self.assertRaises(ValueError):
            references(self.data,[0],"archive",{},{"IWW"})

    def test_metric(self):
        pred = predict(self.params, self.seen[:2], self.bank, self.spec)
        truth = [x[:2] for x in self.tr[2]]
        w = scale(self.tr)
        row = score_batch(pred, truth, w)
        n = pred[0].shape[1]
        for i in range(2):
            kernel = 1.
            gains = []
            for j,(x,t) in enumerate(zip(pred,truth,strict=True)):
                z = np.concatenate([x[i],t[i]])
                d = np.mean((z[:,None]-z[None,:])**2,axis=2) * (2 if not j else 1/w[j])
                kernel *= np.exp(-d/4)
                labels = x[i].argmax(1) if j==0 else labels
                gains.append(np.exp(-d[np.arange(n), n+labels]))
            h = kernel[:n,:n].mean()-2*kernel[:n,n:].mean()+kernel[n:,n:].mean()
            risk = np.exp(1.5*(1-.15*sum(gains)-.4*np.prod(gains,axis=0))).mean()
            np.testing.assert_allclose(row[i],[h,risk],rtol=1.e-11,atol=1.e-12)
            np.testing.assert_equal(np.bincount(labels),[n//4]*4)

    def test_integer_bounds(self):
        from certify import certificate, scales, lower_for_palette, M, F
        pred = predict(self.params, self.seen[:2], self.bank, self.spec)
        rows = certificate(pred, [x[:2] for x in self.tr[2]], scale(self.tr), scales(self.tr[2]))
        self.assertEqual(len(rows),2)
        for _,lo,hi in rows:
            self.assertLessEqual(lo,hi)
            self.assertLess(float(hi-lo),.00002)
        exact = np.eye(64,dtype=np.int64)*M
        lo,hi = lower_for_palette(exact,exact)
        self.assertEqual((lo,hi),(F(1,64),F(1,64)))
        exact.fill(M//2)
        lo,hi = lower_for_palette(exact,exact)
        self.assertEqual((lo,hi),(F(1,2),F(1,2)))

    def test_purchase_does_not_peek(self):
        from purchase import train, decide, view
        x = np.stack([view(z) for z in self.seen])
        for costs, wanted in (([1,3,4],0), ([4,2,4],1), ([4,2,1],2)):
            data = [(x,np.full(len(x),z)) for z in costs]
            queries = []
            def fetch(k):
                queries.append(k)
                if k > wanted:
                    raise AssertionError("prepaid reference leak")
                return self.seen[0]
            self.assertEqual(decide(train(data,0.),fetch),wanted)
            self.assertEqual(queries,list(range(min(2,wanted+1))))

    def test_mixture_and_sampler(self):
        from mixture import generate, sample_one, project, D, LEVELS, round_policy
        law = generate(self.tr,self.seen,self.seen[:1])
        atom_law = [h[0] for h in law]
        target = [h[0] for h in self.tr[2]]
        cols = np.arange(0,4*D,D)+2
        w = scale(self.tr)
        gram,risk = project(atom_law,target,w,cols)
        direct = [h[:,:,2].reshape(1,64,-1) for h in law]
        result = score_batch(direct,[h[None] for h in target],w)
        np.testing.assert_allclose(result[0],[gram.mean(),risk.mean()],atol=1.e-11)
        chosen = np.zeros(4*D)
        chosen[cols] = .25
        counts = round_policy(chosen,np.ones(4*D),1.1)
        self.assertEqual(int(counts.min()),0)
        for k in range(4):
            for u in (0,1,7,15):
                draw = (k*LEVELS+LEVELS-1)*16+u
                out = sample_one(draw,atom_law,counts)
                for a,b in zip(out,direct,strict=True):
                    np.testing.assert_equal(a,b[0,k*16+u])
        with self.assertRaises(ValueError):
            sample_one(1<<18,atom_law,counts)

    def test_constraints(self):
        from mixture import D, calibrate
        h = np.broadcast_to(np.eye(4*D),(4,4*D,4*D))
        r = np.tile(np.linspace(1.,2.,D),(4,4))
        actor = np.array([0,1,2,3])
        self.assertFalse(calibrate(h,r,actor,.9)["feasible"])
        lock = calibrate(h,r,actor,1.3)
        self.assertLess(lock["gap"],.00001)
        self.assertLessEqual(lock["moment"],1.3)

    def test_archive_and_personal(self):
        from personal import innovation, output, models
        a,w,e,s,v = self.data
        extra = {(0,"IWL",j):(s[j+4],v[j+4]) for j in range(4)}
        extra[(0,"IWW",0)] = s[4],v[4]
        # These synthetic tensors are test fixtures here. Only the permitted
        # keys should control selection. An incomplete quartet is skipped.
        refs,coverage = references(self.data,[0],"archive",extra,set())
        self.assertEqual(coverage["extra_complete"],1)
        self.assertEqual(len(refs[0][0]),2)
        for z in innovation(refs):
            np.testing.assert_allclose(z.mean(1),0.,atol=1.e-14)
        vals = output(models(self.tr,self.seen),refs)
        for z in vals:
            self.assertEqual(z.shape[:4],(1,4,9,16))
            np.testing.assert_equal(255*z,np.rint(255*z))

    def test_prefix_isolation(self):
        from prefix import learn, generation
        a,x,y,_=self.tr
        f = np.stack([v[0,3,:5].reshape(5,100) for _,v in self.seen])
        s = np.stack([v[0,3,:20] for v,_ in self.seen])
        tr = (a,x,y,(f,s))
        model = learn(tr)
        law = generation(tr,model,x[:2],f[:2],s[:2])
        for z in law:
            self.assertEqual(z.shape[:4],(2,4,9,16))
            np.testing.assert_array_equal(z[0],z[1])
        with self.assertRaises(ValueError):
            generation(tr,model,x[:2],f[:2],s[:2,:17])

    def test_large_integer_ticket_norm(self):
        from certify_mix import form, M, F
        x = np.full(4,1<<16,dtype=np.int64)
        h = np.full((4,4),2*M,dtype=np.int64)
        self.assertEqual(form(h,x),F(2,1))
        self.assertEqual(form(-h,x),F(-2,1))

    def test_indistinguishability(self):
        from packing import constants, certificate, F
        from math import comb
        self.assertGreater(F(constants()["radius_sq_lower"]),F(str(LIMIT)))
        report = certificate(F(1,4),F(1,4))
        self.assertEqual(report["explicit_code"],200)
        same = report["same_still_all_frames"]
        self.assertEqual(int(same["volume"]),sum(comb(100,k) for k in range(50)))
        self.assertEqual(same["fixed_width_bits"],8)
        # Unit Hamming distance in either head reaches the prescribed radius.
        dense = certificate(F(1,400),F(1,2400))
        self.assertEqual(dense["separate_binary_frames"]["fixed_width_bits"],700)
        self.assertEqual(dense["same_still_all_frames"]["fixed_width_bits"],100)

    def test_feedback_codes(self):
        import channel as code
        rng = np.random.default_rng(175)
        for shift in range(128):
            word = int.from_bytes(rng.bytes(15),"little")
            valid = code.decode_block(word)
            changed = valid^(1<<(shift-1)) if shift else valid
            self.assertEqual(code.encode_block(changed),word)
        for j in range(32):
            still = int.from_bytes(rng.bytes(13),"little")>>4
            video = int.from_bytes(rng.bytes(75),"little")
            packed = code.encode(still,video)
            a,b = code.draw(packed,video>>599)
            self.assertEqual(a,still)
            self.assertLessEqual((b^video).bit_count(),4)
            self.assertEqual(code.static_draw(code.static_code(still),still&1)[0],still)
        values = code.main()
        self.assertEqual(values["static"]["exact_bits"],99)
        self.assertEqual(values["free"]["bits_lower"],651)
        self.assertEqual(values["free"]["mean_bits_lower"],635)
        self.assertLess(values["free"]["H_upper"],LIMIT)

    def test_aggregate_intensity(self):
        from extensions import quadrant,attach
        from personal import innovation
        samples = {}
        for i,g in enumerate(("LO","MD","HI")):
            for e in range(3):
                samples[0,e,g] = (np.full((48,40),i/4),np.full((13,10,10),i/4))
        samples[0,3,"XX"] = (np.ones((48,40)),np.ones((13,10,10)))
        for part in quadrant(samples,0,"pooled"):
            np.testing.assert_equal(part[:3],.25)
            np.testing.assert_equal(part[-1],1.)
        base = [tuple(np.tile(z,(4,1,1,1,1) if z.ndim==5 else (4,1,1,1))
                      for z in self.seen[0])]
        joined,n = attach(samples,np.array([0]),base,"pooled")
        self.assertEqual(n,1)
        self.assertEqual(len(joined[0][0]),5)
        for values in innovation(joined):
            np.testing.assert_allclose(values.mean(1),0.,atol=1.e-14)
        del samples[0,2,"HI"]
        self.assertIsNone(quadrant(samples,0,"pooled"))

    def test_actor_bootstrap(self):
        actor = np.array([1,1,1,2])
        rows = np.array([[.2,1.]]*3+[[.31,2.]])
        report = profile(rows,actor,rows)
        self.assertEqual(report["above"],1)
        self.assertEqual(report["rate"],.5)
        self.assertAlmostEqual(report["excess"],(.31-LIMIT)/2)
        for interval in report["paired_delta_ci95"].values():
            self.assertEqual(interval,[0.,0.])


if __name__ == "__main__":
    unittest.main()
