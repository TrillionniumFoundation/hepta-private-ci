from pathlib import Path
import os,sys
from unittest import TestCase, main
sys.path.insert(0,str(Path(__file__).resolve().parent))
from execution import (Runner,DEFAULT,base,roundto,GOALS,SCALE,np,csv_rows,
                       w_hash,MODES,patch)
import certificate as cert

ROOT=Path(os.environ.get('LOOP_MAZE_DIR',DEFAULT)).resolve()


class TestExecution(TestCase):
    def test_rounding(self):
        x=np.array([255.,256.,257.,258.,259.,260.,-257.,-259.])
        self.assertEqual(roundto(x,'bf16').tolist(),[255,256,256,258,260,260,-256,-260])
        self.assertEqual(roundto(x,'fp16').tolist(),x.tolist())
        self.assertEqual(roundto([2**-25,2**-24,2**-23],'fp16').tolist(),[0,2**-24,2**-23])
        self.assertTrue(np.isposinf(roundto([65536.],'fp16')[0]))
        self.assertEqual(roundto([2.**-134,2.**-133],'bf16').tolist(),[0,2.**-133])

    def test_no_extra_edits(self):
        w=base(ROOT)
        frozen=w_hash(w)
        for name in ('b_gauge','h_gauge'):
            spec=MODES[name]
            v=patch(w,spec)
            changed={k:int(np.count_nonzero(v[k]!=roundto(w[k],spec.dtype))) for k in w}
            self.assertEqual({k:n for k,n in changed.items() if n},
                             {'emb.row':59,'emb.col':59,'L0.Wq':28,'L0.Wk':4})
            for k in ('emb.row','emb.col'):
                self.assertTrue(np.array_equal(v[k][30:],roundto(w[k][30:],spec.dtype)))
            self.assertEqual(w_hash(w),frozen)

    def test_dense_recompute(self):
        text=csv_rows(ROOT,'train')[0][0]
        for mode in ('b_shift','b_gauge','h_gauge'):
            m=Runner(ROOT,mode)
            h=m.embedded(text)
            w=m.w
            cast=lambda x:roundto(x,m.dtype)
            q,k,v=(cast(h@w['L0.W'+suffix]) for suffix in ('q','k','v'))
            pieces=[]
            for j in range(4):
                block=slice(8*j,8*j+8)
                logits=cast((q[:,block]@k[:,block].T)/SCALE)
                r=np.exp(logits-logits.max(axis=1,keepdims=True))
                p=cast(r/r.sum(axis=1,keepdims=True))
                self.assertTrue(np.array_equal(p,m.attention[j].toarray()))
                pieces.append(cast(p@v[:,block]))
            bridge=cast(h+cast(np.concatenate(pieces,axis=1)@w['L0.Wo']))
            ff=np.maximum(cast(bridge@w['L0.W1']+w['L0.b1']),0.)
            dense=cast(bridge+cast(ff@w['L0.W2']+w['L0.b2']))
            self.assertTrue(np.array_equal(dense,m.step(h)))

    def test_geometric_certificate(self):
        for mode in ('b_gauge','h_gauge'):
            m=Runner(ROOT,mode)
            self.assertEqual(cert.geometry(m)['key_query_pairs'],3240000)
            self.assertEqual(cert.local(m)['phase_and_direction'],10240)

    def test_shared(self):
        from common import Shared,prove
        models=[Shared(ROOT,k) for k in ('b_gauge_raw','h_gauge_raw')]
        for m in models:
            info=prove(m)
            self.assertEqual(m.report['counts']['onehot'],0)
            self.assertLess(info['preactivation_error'],info['half_gap'])
            self.assertLess(m.report['raw_abs'],65504)
        for k,x in models[0].w.items():
            stop=30 if k in ('emb.row','emb.col') else len(x)
            self.assertTrue(np.array_equal(x[:stop],models[1].w[k][:stop]))

    def test_nonfinite_and_ties(self):
        m=Runner(ROOT,'h_original')
        self.assertFalse(m.valid)
        self.assertEqual(m.solve(''),('',0,'score_overflow'))
        self.assertEqual(Runner(ROOT,'b_shift').report['counts']['tied'],520)
        self.assertGreater(Runner(ROOT,'h_gauge_raw').report['counts']['neg_inf'],0)


if __name__=='__main__':
    main()
