from unittest import TestCase,main
import copy
from memory import (F,pressure,ROOT_B,R,TEST,CTX,BASE,MODEL,OWN,worlds,math,Counter,
                    np,json,HERE,sha256,templates,coverage,extragradient,request,
                    descendants,possible,action,load_actor)
from compact import Compact,compile_payload
from refinement import Nested,check_nested
from closure import Complete
from obstruction import dataset,verify
from edits import next_state
from assessment import hash_file
from sparse_testset import SEED as PREVIOUS


def read(name):
    return json.loads((HERE/name).read_text())


class Tests(TestCase):
    def test_four_levels(self):
        x=[0.,.2,.4,.6,1.]
        recovered,history=extragradient()
        self.assertLess(max(abs(a-b) for a,b in zip(x,recovered)),1.e-9)
        self.assertLess(history[-1]["violation"],1.e-10)
        level=[math.sqrt(u) for u in x]
        self.assertAlmostEqual(coverage(level,templates(False))[0],.6)
        self.assertAlmostEqual(coverage([i/4 for i in range(5)],templates(True))[0],.375)
        # A target infinitesimally outside the guaranteed ball can be uncovered.
        z=[math.sqrt(.2)+1.e-7]*3
        self.assertFalse(any(level[i]>=z[0] and level[j]>=z[1] and level[k]>=z[2] and not d
                             for i,j,d,k in templates(False) if k>0))

    def test_shared_reads(self):
        raw=compile_payload()
        c=Compact(raw)
        self.assertEqual(len(raw),312)
        self.assertEqual(c.reuse.shape,(29,4))
        self.assertEqual(len(c.words),24)
        with self.assertRaises(ValueError):
            c.words.setflags(write=True)
        with self.assertRaises(ValueError):
            c.reuse.setflags(write=True)
        with self.assertRaises(ValueError):
            Compact(raw[:-1]+bytes([raw[-1]^1]))
        with self.assertRaises(ValueError):
            Compact(raw[:15]+bytes([raw[15]^1])+raw[16:])
        check_nested(Nested(4),Nested(9))
        final=Complete()
        self.assertEqual(len(final.words),24)
        self.assertGreater(len(final.reuse),len(c.reuse))

    def test_role_order(self):
        # Earlier E6 witness. A simultaneous two-head certificate needs both labels.
        p=pressure(worlds.sample(PREVIOUS,166,"act_sparse")[165],"stress")
        state=CTX.initial(p)
        for bank in (Compact(compile_payload()),Complete(),Nested(9)):
            pred=BASE.predict(p,state)
            options=descendants(p,state,(),None,[])
            q,_=request(p,pred,options,state)
            self.assertTrue(0<q<1)
            ids=bank.pick(p,state,pred,q)
            for bit in (0,1):
                action_id=bank.online(p,state,lambda:bit)
                self.assertEqual(action_id,(5-bit) if ids else action(p,state,pred))

    def test_685(self):
        p=pressure(worlds.sample(TEST,686,"policy_memory_eval")[685],"stress")
        ex=read("closure.json")["regression"][0]
        state=CTX.initial(p)
        for a,event in ex["prefix"]:
            self.assertEqual(a,action(p,state,BASE.predict(p,state)))
            state=next_state(p,state,a,event)
        pred=BASE.predict(p,state)
        old=Nested(4)
        revised=Complete()
        self.assertIsNone(old.pick(p,state,pred,F(1)))
        chosen=revised.pick(p,state,pred,F(1))
        self.assertIsNotNone(chosen)
        self.assertEqual(revised.online(p,state),5)
        actor,_,_=load_actor(revised.words[revised.reuse[chosen[0]]])
        self.assertEqual(action(p,state,actor.predict(p,state)),5)
        self.assertEqual(sorted(map(abs,revised.keys[chosen[0]])),[0,0,2,3])

    def test_certified(self):
        saved=read("proof.json")
        rows,counts=dataset()
        self.assertEqual(saved["counts"],counts)
        self.assertEqual(verify(rows,saved["terms"]),saved["summary"])
        self.assertEqual(saved["summary"]["max_excluded_support"],196)
        altered=copy.deepcopy(saved["terms"])
        altered[0][1]=-1
        with self.assertRaises(AssertionError):
            verify(rows,altered)

    def test_reserve(self):
        from service import FrozenReserve
        from reserve import OLD_SEED,SEED
        from unittest.mock import patch
        b=FrozenReserve()
        public=pressure(worlds.sample(OLD_SEED,1207,"pm_closure")[-1],"mixed")
        state=CTX.initial(public)
        original=BASE.predict(public,state)
        self.assertEqual(b.online(public,state,lambda:0),5)
        self.assertEqual(b.online(public,state,lambda:1),4)
        with patch.object(b,"validate",side_effect=ArithmeticError("forced")):
            self.assertEqual(b.online(public,state,lambda:0),action(public,state,original))
        self.assertEqual(BASE.predict(public,state),original)
        self.assertFalse(b.extra.flags.writeable)
        saved=read("reserve.json")
        self.assertEqual(b.audit,saved["bank"])
        rows=saved["panels"]["mixed"]["examples"]
        p=pressure(worlds.sample(SEED,1858,"pm_reserve")[-1],"mixed")
        entry=next(r for r in rows if r["id"]==p["id"])
        state=CTX.initial(p)
        for a,e in entry["prefix"]:
            state=next_state(p,state,a,e)
        self.assertEqual(entry["q"],"1")
        for v in (0,1):
            self.assertEqual(b.online(p,state,lambda:v),5)
        case=next(x for x in saved["problems"] if x["index"]==1206 and x["tick"]==0)
        proof=case["arms"][1]["certificate"]
        self.assertEqual(proof["excludes"],4)
        self.assertGreater(F(proof["squared_gap"]),0.)

    def test_summaries(self):
        for f in ("proof.json","results.json","closure.json","refinement.json","reserve.json"):
            x=read(f)
            for name,ref in x.get("source_pins",x.get("pins",{})).items():
                self.assertEqual(hash_file(HERE/name),ref)
            for group in x.get("panels",{}).values():
                for mode in ("independent","learned"):
                    for k,s in group[mode].items():
                        self.assertEqual(s["metrics"]["submit"],1.)
                        if k!="single_raw":
                            self.assertGreaterEqual(s["delta"]["mean"],-1.e-11)
                            self.assertLessEqual(s["delta"]["calls"],1.e-11)
                            self.assertLessEqual(s["delta"]["CVaR95"],1.e-11)
                        self.assertAlmostEqual(s["metrics"]["J"],s["metrics"]["mean"]-
                             s["metrics"]["CVaR95"]/4-s["metrics"]["calls"]/100,places=12)
        ref=read("results.json")
        self.assertEqual(read("replay.json")["planning_digest"],ref["plans"])
        for m in ref["panels"].values():
            self.assertEqual(m["independent"]["analytic"]["metrics"],
                             m["independent"]["gradient"]["metrics"])


if __name__=="__main__":
    main(verbosity=2)
