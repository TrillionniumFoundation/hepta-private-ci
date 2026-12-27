"""Independent projection and tolerance checks for the five probes."""
import unittest
from five_agent import *
from five import probes,actor,anonymize,bus_values,state,load,observed,observed_cfg
from five import HERE,digest,manifest,NAMES,reread,shift
import tempfile,json
from scipy.spatial import cKDTree


class FiveChecks(unittest.TestCase):
    def test_unoriented_probe_selection(self):
        # Independently find the first legal set without selecting a true CTMC axis.
        from harness import worlds
        cfg,_=load('e6')
        _,g,T,_=anonymize(cfg,165)
        candidates=worlds.sample(845173291,3*256,'unlabelled')
        codes=[[2,1,1,2,2,1],[1,2,1,2,1,2],[1,1,2,1,2,2]]
        i,j=np.triu_indices(85,1)
        for n in range(256):
            a,b,c=candidates[3*n:3*n+3]
            for p,code in zip([a,b,c],codes,strict=True):p['read_delay']=code
            if not c['failure_probability']:continue
            Q=[(a,state(a,[2],None)),(b,state(b,[2],1)),(c,state(c,[2]+[1]*5,None))]
            def good(axis):
                x=np.stack([alg.features(p,u,alg.canonical(T,axis),
                     np.array(cfg['confusion']))for p,u in Q])
                return float(np.min(np.max(abs(x[:,i]-x[:,j]),axis=0)))>2.**-19
            if all(good(axis)for axis in alg.orient(g)):break
        self.assertEqual(n,3)
        self.assertEqual(Q,probes()[0])

    def test_pairs(self):
        x=np.random.default_rng(73).integers(-2*R,2*R,(49,4))
        x[0]=0
        x[1]=2*R
        x[2]=2*R+1
        x[3]=x[4]
        self.assertEqual(overlap(x).tolist(),[[a,b]for a,b in combinations(range(len(x)),2)
                             if np.max(abs(x[a]-x[b]))<=2*R])

    def test_sources(self):
        doc=json.loads((HERE/'five.json').read_text())
        for path,pin in doc['files'].items():self.assertEqual(digest(path),pin)
        self.assertEqual(manifest(),json.loads((HERE/'seal.json').read_bytes()))
        self.assertEqual(set(doc['results']),set(NAMES))
        for key in NAMES:
            row=doc['results'][key]
            self.assertEqual(row['source'],load(key)[1])
            proof=row['proof']
            self.assertGreater(proof['two_match_gap'],2*R)
            self.assertGreater(proof['slope_min'],4*R)
            self.assertEqual(row['actual']['counts'],dict(read=8,repair=8,unresolved=8))
            self.assertEqual(row['actual']['double_refusals'],8)
            self.assertEqual(row['actual']['tiny_hidden'],1)
            self.assertTrue(row['twin']['first_four'])
            self.assertEqual(2,len(set(row['twin']['fifth_codes'])))

    def test_independent_replay(self):
        Q=probes()[0]
        p=Q[2][0]
        Q+=[(p,state(p,a,None))for a in ([2],[2,1])]
        cfg,_=load('e6')
        t,g,T,s=anonymize(cfg,474)
        x=np.stack([bus_values(p,u,actor(cfg))for p,u in Q])[:,s['bus']]
        with tempfile.TemporaryDirectory(dir=HERE)as d:
            solver=Five(fp.build(d),t,g,T,np.asarray(cfg['confusion']),Q,np.rint(512*x[:3]).astype(np.int64))
        self.assertLess(np.max(abs(solver.fixed)),2**52)
        pairs=cKDTree(solver.fixed).query_pairs(2*R,p=np.inf,eps=0)
        self.assertEqual(pairs,set(map(tuple,overlap(solver.fixed))))
        self.assertEqual(solver.certificate()['close_pairs'],len(pairs))
        raw=alg.raw_logits(t,x)
        wi=(0,84)
        index=np.flatnonzero(np.all(alg.CROSS==wi,axis=1))[0]
        route=np.array((3,0,2,1))
        # Force READ to coincide with STOP or another legal value. Remove
        # exactly one zero, even with ties. Choose a noncanonical direction.
        for value in (0.,raw[index,1,3],np.tanh(raw[index,1,1]/2)):
            bias=value-raw[index,1,0]
            live=observed_cfg(cfg,s,wi,route,-1)
            seen=observed(reread(shift(live,dr=bias)),Q)
            (w,r,sig),cause,lo,_=solver.diagnose(*seen)
            self.assertTrue(np.array_equal(r,route))
            self.assertEqual((w,sig,cause),(wi,-1,'read'))
            self.assertTrue(lo[0]<=bias*U<=lo[1])
        with self.assertRaises(alg.Refuse):solver.diagnose(seen[0],None,seen[2])
        bad=seen[2].copy()
        bad[1]+=1<<25
        with self.assertRaises(alg.Refuse):solver.diagnose(seen[0],seen[1],bad)

if __name__=='__main__':unittest.main()
