from random import Random
from unittest import TestCase

from . import observe as o


class Observe(TestCase):
    def test_permission(self):
        state = Random("example")
        seen = set()
        for _ in range(100):
            world = o.law.panel.draw(state,128,1)
            visible,action,charge,total = o.intent(o.s.Device(world,False),"needed",True)
            seen.add(charge)
            self.assertEqual(visible,int(world.kind=="color"))
            if charge:
                self.assertRaises(ArithmeticError,o.intent,o.s.Device(world,False),"needed",False)
            else:
                self.assertEqual(o.intent(o.s.Device(world,False),"needed",False)[1],action)
            always = o.intent(o.s.Device(world,False),"always",True)
            self.assertEqual(always[0],visible)
            self.assertEqual(always[1],action)
            self.assertEqual(always[3]+always[2],total+charge)
        self.assertEqual(seen,{0,1})

    def test_collisions(self):
        labels = {(0,1):0,(1,1):0,(50,1):1,(51,1):2}
        sample = o.collision(labels)
        self.assertNotEqual(*sample["labels"])
        self.assertEqual(sum(sample["counts"]),51)
