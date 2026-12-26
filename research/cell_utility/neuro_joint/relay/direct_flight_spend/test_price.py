from fractions import Fraction as F
from unittest import TestCase
from ..direct_flight_obscured.matrix import dot
from ..direct_flight_jointfloor.game import WEIGHTS
from ..direct_flight_uniform.tree import make
from ..direct_flight_tailgame.test_value import branches
from ..direct_flight_tailgame.solver import solve as original,OFFSET
from .master import enforce
from .solve import solve,audit
from .priced import response


class Checks(TestCase):
    def test_budget(self):
        # Half of the plus-one and minus-one actions gives cost 3/2.
        data = [((F(2),),(F(0),)),((F(3),),(F(-1),)),((F(0),),(F(1),))]
        for eq in (False,True):
            cost,_,law,prices,_ = enforce(data,2,eq,[])
            self.assertEqual(cost,F(3,2))
            self.assertEqual(prices,(F(3,2),))
            self.assertEqual(law,(1,))
        low = [((F(2),),(F(0),)),((F(0),),(F(-1),))]
        self.assertEqual(enforce(low,1,False,[])[0],0)
        self.assertEqual(enforce(low,1,True,[])[0],2)
        self.assertEqual(enforce(low,1,True,[])[3],(F(-2),))

    def test_oracle(self):
        profiles = ((5,3,3,39,75),(6,4,3,44,99))
        tables = [make(q[:4],False) for q in profiles]
        goal = (F(1),)*22
        law = (F(1,22),)*22
        for factor in (-1,0,1):
            prices = tuple(F((i-10)*factor,17) for i in range(22))
            def value(code):
                a,b = audit(profiles,tuple(zip(code,WEIGHTS,strict=True)),goal)
                return dot(a,law)+dot(b,prices)
            proposed = response(profiles,tables,law,prices)
            self.assertEqual(min(map(value,branches())),value(proposed))

    def test_game(self):
        profiles = ((5,3,3,39,75),(6,4,3,44,99))
        base = original(profiles,False)
        for eq in (True,False):
            result = solve(profiles,base,eq)
            prices,law = result["price"],result["law"]
            scores = []
            for b in branches():
                cost,error = audit(profiles,tuple(zip(b,WEIGHTS,strict=True)),result["caps"])
                scores.append(dot(cost,law)+dot(error,prices))
            self.assertEqual(OFFSET-min(scores),result["lower"])
            self.assertEqual(result["lower"],result["upper"])
            self.assertGreaterEqual(result["lower"],base["lower"])
