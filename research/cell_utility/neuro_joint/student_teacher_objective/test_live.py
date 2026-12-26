from types import SimpleNamespace as NS
from unittest import TestCase
from . import live as v


class Local(TestCase):
    def test_outcomes_distinct(self):
        truth = {0,1}
        states = [(None,"refused"),(({0},{0},3),"not_covered"),
                  (({0},{0,1},3),"omitted_after_read"),
                  (({0,1,2},{0,1,2},3),"surplus_only"),(({0,1},{0,1},3),"correct")]
        for attempt,key in states:
            out = v.metrics(attempt,truth,3)
            self.assertEqual(out[key],1)
            self.assertEqual(sum(out.get(k,0) for _,k in states),1)

    def test_same_budget(self):
        calls = []
        class Tool:
            def get_order_details(self,order_id):
                calls.append(order_id)
                return self.db.orders[order_id]
        roster = ("one","two","three","four")
        db = NS(users={"owner":NS(orders=roster)},orders={k:NS(user_id="owner",order_id=k,items=[NS(name="sample",options={})],
                status="pending") for k in roster})
        prefix = v.g.Cut(0,"two",roster,())
        for k in (1,2,3):
            result = v.execute(Tool,db,"owner",prefix,k,"all",{})
            self.assertEqual(len(result[0]),k)
            self.assertIn("two",result[0])
        self.assertEqual(len(calls),6)
        block = v.execute(Tool,db,"owner",prefix,1,"teacher_batch",{},("outside","three","one"))
        self.assertEqual(block[0],{"three"})
