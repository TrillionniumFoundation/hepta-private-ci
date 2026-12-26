from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from .build import build
from .kernel import active,verify,python_update,CASES,DENSITIES


class Step(TestCase):
    def test_synthetic(self):
        with TemporaryDirectory() as temp:
            _,calls,_,_ = build(Path(temp))
            self.assertEqual(verify(calls),{"lengths":7,"invalid":17,"valid":4*len(DENSITIES)})
            for key,mode in CASES:
                bank,clock = {},{}
                for day in range(1,13):
                    obs = {383:day} if day%2 else {0:0}
                    if day==3:
                        obs = {}
                    expected = python_update(bank,obs)
                    bank = active(calls,key,mode,day,bank,obs,expected,clock)
                self.assertEqual(bank,{383:(5,33),0:(6,0)})
                self.assertTrue(all(v[2]==12 for v in clock.values()))

    def test_path(self):
        from .replay import exercise,digest
        from ..direct_flight_prior.learning import fit,project
        from ..direct_flight_prior.compare import market
        days = []
        for j in range(12):
            snapshots = {12*j+t:[({},{}) for _ in range(8)] for t in range(1,12)}
            labels = [{} for _ in range(8)]
            if j==0:
                labels[3] = {0:100}
            if j==1:
                snapshots[13][3] = ({0:99},{})
            days.append((snapshots,labels))
        p,meta = fit("mean",days,{})
        frames,extra = project("mean",days,p)
        req = [(52,4,0,110,120)]
        known = {420:True}
        old,_ = market(frames,req,known,False,{})
        old.update(candidates=digest(frames),extra=extra)
        ref = dict(learning=dict(mean=meta),profiles=dict(mean=old))
        with TemporaryDirectory() as temp:
            _,calls,_,_ = build(Path(temp))
            from ..direct_flight_update.build import build as old
            with TemporaryDirectory() as target:
                _,dense,_,_ = old(Path(target))
                result = exercise({"dense":dense,"active":calls},2,days,req,known,ref,False,{})
            self.assertEqual(result["sales"],1)
            self.assertEqual(result["counts"],[12*384*8-1,1,0])
