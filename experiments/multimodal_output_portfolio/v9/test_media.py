"""Tests with synthetic packets and independent validation of recorded budgets."""
import unittest
import media as m
from media import np,json,Path,PLANS
import masks
import timing
from media_wire import encoded
from stack import fit

HOME = Path(__file__).resolve().parent


def sample():
    rng=np.random.default_rng(8277411)
    def build(ids):
        n=len(ids)
        return (np.array(ids),["TIE"]*n,rng.integers(4,size=n),rng.random((n,48,40)),
                rng.random((n,13,10,10)))
    return [build(range(20)),build(range(48,54)),build(range(64,70))]


def evaluate(ds,event):
    a,x,p,y,w=m.banks(ds,event)
    moment,_,_=m.costs(p,y,w)
    idx,plans,scores,late=m.decisions(a,x,p,moment)
    selected,qs,_,_,_=timing.policies(a,x,p,moment)
    return idx,plans,scores,late,p,selected,qs


class TestMedia(unittest.TestCase):
    def test_sealed_suffix(self):
        rng=np.random.default_rng(21)
        data=sample()
        for event in (True,False):
            ix,c,f,l,p,b,q=evaluate(data,event)
            for stage in range(3):
                ds=[(a,w,r.copy(),u.copy(),v.copy()) for a,w,r,u,v in data]
                _,_,r,u,v=ds[-1]
                r[:]=(r+1)%4
                k=(1,3,5)[stage]
                u[:,4*k:]=rng.random(u[:,4*k:].shape)
                v[:,k:]=rng.random(v[:,k:].shape)
                _,c2,f2,l2,p2,b2,q2=evaluate(ds,event)
                for name in c.keys()-{"hindsight"}:
                    self.assertEqual([PLANS[i][0] for i in c[name][ix]],
                                     [PLANS[i][0] for i in c2[name][ix]])
                    if stage>=1:
                        np.testing.assert_array_equal(c[name][ix],c2[name][ix])
                np.testing.assert_array_equal(f[ix],f2[ix])
                if stage>=1:
                    np.testing.assert_array_equal(l[ix],l2[ix])
                for key,s in (("fixed",0),("initial",0),("early",1),("late",2)):
                    if stage>=s:
                        np.testing.assert_array_equal(b[key][ix],b2[key][ix])
                        if key in q:
                            np.testing.assert_array_equal(q[key][ix],q2[key][ix])
                for j in range(stage+1):
                    for i in range(4):
                        np.testing.assert_array_equal(p[j][i][ix],p2[j][i][ix])

    def test_disabled_modalities(self):
        _,w,_,a,v=sample()[0]
        for i in range(1,16):
            encode=masks.restricted(i)
            x=encode((w,a[:,:20],v[:,:5]),True)
            b,g=a.copy(),v.copy()
            if not i&2:
                b.fill(.3)
            if not i&4:
                g[:,0]=.3
            if not i&8:
                g[:,1:]=.1
            y=encode((w if i&1 else ["IOM"]*len(w),b[:,:20],g[:,:5]),True)
            for x1,x2 in zip(x,y,strict=True):
                np.testing.assert_array_equal(x1,x2)

    def test_linear_and_receipts(self):
        for i,n in enumerate((4,960,100,600)):
            self.assertGreater(len(encoded(i,np.zeros(n))),0)
        w,gap=fit(np.array([[1.,1.],[-1.,-1.]]))
        np.testing.assert_allclose(w,[.5,.5])
        self.assertLess(gap,1.e-9)
        def read(name):
            return json.loads((HOME/(name+"_results.json")).read_text())
        live,times,quota=map(read,("live","timing","quota"))
        self.assertEqual(live["machine"],3*2*(216+646))
        self.assertEqual(live["compiler"],read("hia")["compiler"])
        for k,d in times.items():
            n=d["n"]
            row=live[k]
            self.assertEqual(row["policy_mismatches"],0)
            self.assertEqual((row["commands"],row["projections"]),(7*n,9*n))
            self.assertLess(max(row["output_error"]),1.e-10)
            self.assertLess(row["max_critic_error"],1.e-10)
            counts=np.asarray(row["calls"])
            self.assertEqual(counts.sum(),6*n)
            self.assertEqual(list(counts[2]),[sum(nj for nj,(_,b) in zip(
                d["schedules"]["late"],PLANS,strict=True) if b==j) for j in range(1,5)])
            extra=144 if k.endswith("event") else 0
            width=np.array([144,424,424])+extra
            self.assertEqual(width@counts@[4,960,100,600],row["linear_decoder_macs"])
            self.assertEqual(int(width.sum())*n*1664,row["all_heads_each_clock_macs"])
            self.assertAlmostEqual(d["late_minus"]["fixed"]["delta"],d["ce"]["late"]-d["ce"]["fixed"])
            for frac,r in quota[k].items():
                self.assertEqual(r["rows_spent"],104*n+860*r["quotas"])
                self.assertLessEqual(r["rows_spent"],r["rows_available"])
                self.assertGreaterEqual(r["min_slack"],0)
                self.assertEqual(r["scores"]["late"]["work"],r["scores"]["initial"]["work"])


if __name__=="__main__":
    unittest.main()
