"""Independent exact examples; no Agentd execution."""
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
import random
import unittest
from morphology_bounds import (Boundary, GainBound, GainMode, Message, Migration,
                               Phase, Resolution, check_piecewise)

def contract(n=1, *, q=F(1,2), noise=0, delay=0, sweep=1, weights=None):
    matrix=tuple(tuple(q if i==j else 0 for j in range(n)) for i in range(n))
    return GainBound(weights or (1,)*n, (GainMode(matrix,(noise,)*n),), q,
                     max_delay=delay,sweep_steps=sweep)

def move(old=(1,),new=(1,),matrix=((1,),),residual=None,**updates):
    opts=dict(old_delay=0,new_delay=0,old_epoch=0,new_epoch=1,old_fence=10,new_fence=11)
    opts.update(updates)
    return Migration(old,new,matrix,residual or (0,)*len(new),**opts)

def scalar_chain(dwell,count=8):
    phases,boundaries=[],[]
    x=F(1)
    for epoch in range(count):
        initial,events=((x,),),[]
        for _ in range(dwell):
            x/=2
            events.append((0,(0,),((0,),),(x,)))
        phases.append(Phase(contract(),initial,tuple(events),epoch,10+epoch))
        if epoch+1<count:
            boundaries.append(Boundary(move(matrix=((3,),),old_epoch=epoch,
                new_epoch=epoch+1,old_fence=10+epoch,new_fence=11+epoch)))
            x*=3
    return phases,boundaries

def finite_example():
    rng=random.Random(20261231)
    sizes=(1,2,1,3,1)
    phases,boundaries=[],[]
    history=[(F(4),),(F(4),)]
    for epoch,n in enumerate(sizes):
        initial=tuple(history)
        bound=contract(n,noise=F(1,16),delay=1,sweep=n)
        events=[]
        for t in range(12):
            i=t%n
            delays=tuple(tuple(rng.randrange(2) for _ in range(n)) for _ in range(n))
            nxt=list(history[-1])
            nxt[i]=history[-1-delays[i][i]][i]/2+F(1,16)
            events.append((0,(i,),delays,tuple(nxt)))
            history=[history[-1],tuple(nxt)]
        phases.append(Phase(bound,initial,tuple(events),epoch,10+epoch))
        if epoch+1<len(sizes):
            m=sizes[epoch+1]
            matrix=tuple(tuple(F(1,n) for _ in range(n)) for _ in range(m))
            migration=move((1,)*n,(1,)*m,matrix,(F(1,32),)*m,
                old_delay=1,new_delay=1,old_epoch=epoch,new_epoch=epoch+1,
                old_fence=10+epoch,new_fence=11+epoch)
            old=Message("pending",epoch,10+epoch,1,history[0])
            history=[tuple(sum(row[j]*source[j] for j in range(n))+F(1,32)
                for row in matrix) for source in history]
            new=Message("pending",epoch+1,11+epoch,1,history[0])
            boundaries.append(Boundary(migration,(old,),(Resolution("pending","rebind",new),)))
    return check_piecewise(phases,boundaries)

class MorphologyTests(unittest.TestCase):
    def test_signed_norm_against_box_vertices(self):
        rng=random.Random(99271)
        for _ in range(120):
            n,m=rng.randrange(1,4),rng.randrange(1,4)
            old=tuple(F(rng.randrange(1,5)) for _ in range(n))
            new=tuple(F(rng.randrange(1,5)) for _ in range(m))
            matrix=tuple(tuple(F(rng.randrange(-3,4),2) for _ in range(n)) for _ in range(m))
            observed=max(max(abs(sum(row[j]*signs[j]*old[j] for j in range(n)))/new[i]
                for i,row in enumerate(matrix)) for signs in product((-1,1),repeat=n))
            self.assertEqual(move(old,new,matrix).gain,observed)

    def test_signed_cancellation(self):
        migration=move((1,1),(1,),((1,-1),))
        self.assertEqual(migration.gain,F(2))
        self.assertEqual(abs(1*1+(-1)*(-1)),2)
        migration.check(((1,1),),((2,),))

    def test_split_merge_residual(self):
        split=move((2,),(1,1),((F(1,2),),(F(1,2),)),(F(1,10),F(1,5)))
        self.assertEqual((split.gain,split.residual_norm),(F(1),F(1,5)))
        self.assertEqual(split.check(((2,),),((F(11,10),F(6,5)),))["new_history_bound"],"6/5")
        self.assertEqual(move((1,1),(2,),((1,1),)).gain,F(1))

    def test_history_is_not_current_state(self):
        migration=move(old_delay=1,new_delay=1)
        with self.assertRaises(ValueError):
            migration.check(((1,),),((1,),))
        self.assertEqual(migration.check(((100,),(1,)),((100,),(1,)))["new_history_bound"],"100")
        result=check_piecewise((Phase(contract(delay=1),((100,),(1,)),
            ((0,(0,),((1,),),(50,)),),0,10),),())
        self.assertEqual(result["phases"][0]["exit_history_bound"],"100")

    def test_unbudgeted_reset_rejected(self):
        migration=move(old_delay=1,new_delay=1)
        with self.assertRaises(ValueError):
            migration.check(((100,),(1,)),((100,),(9,)))
        move(old_delay=1,new_delay=1,residual=(8,)).check(((100,),(1,)),((100,),(9,)))

    def test_queue_fence_and_age(self):
        migration=move(old_delay=1,new_delay=1)
        history=((2,),(1,))
        old,new=Message("m",0,10,1,(2,)),Message("m",1,11,1,(2,))
        migration.check(history,history,(old,),(Resolution("m","rebind",new),))
        migration.check(history,history,(old,),(Resolution("m","discard"),))
        for resolutions in ((),(Resolution("m","drained"),),(Resolution("m","rebind",old),),
            (Resolution("m","rebind",replace(new,age=0,errors=(1,))),)):
            with self.subTest(resolutions=resolutions),self.assertRaises(ValueError):
                migration.check(history,history,(old,),resolutions)
        for bad in (replace(old,epoch=1),replace(old,fence=9),replace(old,age=2),replace(old,errors=(99,))):
            with self.subTest(message=bad),self.assertRaises(ValueError):
                migration.check(history,history,(bad,),(Resolution("m","discard"),))

    def test_unretained_age_not_relabelled(self):
        migration=move(old_delay=1,new_delay=0)
        old=Message("m",0,10,1,(2,))
        migration.check(((2,),(1,)),((1,),),(old,),(Resolution("m","discard"),))
        with self.assertRaises(ValueError):
            migration.check(((2,),(1,)),((1,),),(old,),
                (Resolution("m","rebind",Message("m",1,11,0,(1,))),))
        with self.assertRaises(ValueError):
            move(old_delay=0,new_delay=1)

    def test_invalid_inputs(self):
        for opts in (dict(new_fence=10),dict(new_epoch=3),dict(old_fence=True),
            dict(old_delay=True),dict(matrix=((0.5,),)),dict(old=(0,)),
            dict(residual=(-1,)),dict(matrix=((1,2),))):
            with self.subTest(options=opts),self.assertRaises(ValueError):
                move(**opts)

    def test_frequent_migration_counterexample(self):
        phases,boundaries=scalar_chain(1)
        result=check_piecewise(phases,boundaries)
        self.assertEqual(F(result["phases"][-1]["incoming_bound"]),F(3,2)**7)
        self.assertTrue(all(x["excess_factor"]=="3/2" for x in result["phases"][:-1]))
        self.assertGreater(phases[-1].history[0][0],phases[0].history[0][0])

    def test_dwell_repair(self):
        result=check_piecewise(*scalar_chain(2))
        self.assertEqual(F(result["phases"][-1]["incoming_bound"]),F(3,4)**7)
        self.assertTrue(all(x["excess_factor"]=="3/4" for x in result["phases"][:-1]))

    def test_zero_dwell_zero_gain_and_radius(self):
        initial=Phase(contract(q=F(0),noise=1),((0,),),(),0,10)
        result=check_piecewise((initial,),())
        self.assertEqual(result["phases"][0]["segment_factor"],"1")
        self.assertEqual(result["phases"][0]["exit_history_bound"],"1")
        updated=replace(initial,events=((0,(0,),((0,),),(1,)),))
        self.assertEqual(check_piecewise((updated,),())["phases"][0]["segment_factor"],"0")

    def test_exact_memory_exception(self):
        with self.assertRaises(ValueError):
            GainBound((1,1),(GainMode(((F(1,2),0),(0,1)),(0,0)),),F(3,4),max_delay=0,sweep_steps=1)
        memory,active=F(1),F(0)
        for _ in range(20):
            active=active/2+memory/4
            self.assertLessEqual(active,F(1,2))
        self.assertEqual(memory,F(1))
        self.assertNotEqual(memory,F(0))

    def test_weights_can_hide_physical_growth(self):
        result=move((1,),(4,),((2,),)).check(((1,),),((2,),))
        self.assertEqual((result["gain"],result["new_history_norm"]),("1/2","1/2"))
        self.assertGreater(2,1)

    def test_contract_mismatch(self):
        phases,boundaries=scalar_chain(2,2)
        phases[1]=replace(phases[1],fence=12)
        with self.assertRaises(ValueError):
            check_piecewise(phases,boundaries)

    def test_async_split_merge_panel(self):
        result=finite_example()
        self.assertEqual([x["trace"]["transitions"] for x in result["phases"]],[12]*5)
        self.assertEqual([x["migration"]["pending_resolved"] for x in result["phases"][:-1]],[1]*4)
        self.assertFalse(result["agentd_qualified"])

if __name__=="__main__":
    unittest.main()
