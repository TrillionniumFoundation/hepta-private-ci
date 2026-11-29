"""Manufactured49-word controls, with independent full NumPy product/sum rows."""
import json
import math
import unittest
import numpy as np
import single_bias_sweep as bias
import leaf_event as leaf


def rows():
    return [[0.]*49 for _ in range(3)]


def hidden():
    return [0.]*48+[1.]


def full_scores(q,h,terminal=(-.25,.25)):
    # The reference recomputes every product and complete49-term reduction.
    values=(np.asarray(h,dtype="<f8")[None,None,:]*
        np.asarray(q,dtype="<f8")[None,:,:]).sum(-1)[0].tolist()
    return [0.]+values+list(terminal)


def winner(scores,mask):
    return max((i for i,v in enumerate(mask) if v),key=lambda i:(scores[i],-i))


def case(hvalue=1.,center=.125):
    q=rows();q[0][0]=center;q[1][48]=1.
    h=hidden();h[0]=hvalue
    mask=[True,True,False,False,True,True]
    coordinate=leaf.prepare_coordinate(q,1,0,{})
    scores=full_scores(q,h,(0.,0.))
    return q,h,mask,coordinate,scores


class LeafEventTests(unittest.TestCase):
    def test_all49_paths_and_events_match_independent_complete_numpy_rows(self):
        q=[[((i+3*r)%9-4)/8 for i in range(49)] for r in range(3)]
        h=[((i*7)%13-6)/8 for i in range(48)]+[1.]
        mask=[True]*6
        for column in range(49):
            with self.subTest(column=column):
                coordinate=leaf.prepare_coordinate(q,2,column,{})
                work={};path=leaf.extract_path(coordinate,h,work)
                self.assertEqual(work["fixed_products_completed"],48)
                self.assertEqual(work["source_tree_add_nodes_visited"],49)
                self.assertEqual(work["fixed_additions_completed"],49-len(path.constants))
                self.assertLessEqual(len(path.constants),10)
                event=leaf.state_event(coordinate,h,full_scores(q,h),mask,{})
                keys={coordinate.low,coordinate.high,coordinate.center}
                if event["event_key"] is not None:
                    keys.update((event["event_key"]-1,event["event_key"]))
                for key in sorted(keys):
                    changed=[r.copy() for r in q];changed[1][column]=bias.from_key(key)
                    actual=full_scores(changed,h)
                    reduced=leaf.score_path(path,bias.from_key(key),{})
                    self.assertEqual(bias.word(reduced),bias.word(actual[2]))
                    predicted=event["initial_winner"] if event["event_key"] is None or key<event["event_key"] else event["after_winner"]
                    self.assertEqual(predicted,winner(actual,mask))

    def test_negative_hidden_exits_at_negative_zero_with_strict_stop_tie(self):
        q,h,mask,c,scores=case(-1.)
        result=leaf.state_event(c,h,scores,mask,{})
        self.assertEqual((result["direction"],result["initial_winner"],result["after_winner"]),("exit",1,0))
        self.assertEqual(result["event_key"],bias.order_key(-0.))

    def test_both_hidden_zero_words_have_constant_positive_zero_score(self):
        for value in (0.,-0.):
            q,h,mask,c,scores=case(value)
            path=leaf.extract_path(c,h,{})
            self.assertEqual(bias.word(leaf.score_path(path,-1.,{})),bias.word(0.))
            self.assertEqual(bias.word(leaf.score_path(path,1.,{})),bias.word(0.))
            result=leaf.state_event(c,h,scores,mask,{})
            self.assertIsNone(result["event_key"]);self.assertEqual(result["initial_winner"],0)

    def test_subnormal_products_and_negative_floor_keep_exact_open_endpoints(self):
        eta=math.ulp(0.)
        for hvalue,center,event_word,direction in (
            (eta,.5,math.nextafter(.5,math.inf),"enter"),(-eta,-.5,-.5,"exit")):
            q,h,mask,c,scores=case(hvalue,center)
            event=leaf.state_event(c,h,scores,mask,{})
            self.assertEqual(event["direction"],direction)
            self.assertEqual(event["event_key"],bias.order_key(event_word))

    def test_zero_quantization_keeps_numeric_cut_and_both_parameter_words_distinct(self):
        self.assertEqual(leaf.ceiling(0,True,{}),bias.order_key(-0.))
        self.assertEqual(leaf.ceiling(0,False,{}),bias.order_key(math.ulp(0.)))
        reflected=leaf.ceiling(0,True,{})
        self.assertEqual(bias.MASK-reflected,bias.order_key(0.))

    def test_each_inverse_layer_must_requantize_after_cancellation(self):
        q=rows();q[0][8]=1.;q[0][16]=-1.
        h=hidden();h[0]=h[8]=h[16]=1.
        c=leaf.prepare_coordinate(q,1,0,{})
        scores=full_scores(q,h,(0.,0.));mask=[True]*6
        result=leaf.state_event(c,h,scores,mask,{})
        event=math.nextafter(2.**-53,math.inf)
        self.assertEqual(result["event_key"],bias.order_key(event))
        path=leaf.extract_path(c,h,{})
        self.assertEqual(leaf.score_path(path,2.**-53,{}),0.)
        self.assertGreater(leaf.score_path(path,event,{}),0.)

    def test_same_parameter_word_can_enter_and_exit_in_two_worlds(self):
        q=rows();q[0][0]=q[0][8]=1.
        c=leaf.prepare_coordinate(q,1,0,{})
        a=hidden();a[0]=1.
        b=hidden();b[0]=-1.;b[8]=1.
        enter=leaf.state_event(c,a,full_scores(q,a,(1.,-1.)),[True]*6,{})
        leave=leaf.state_event(c,b,full_scores(q,b,(0.,0.)),[True]*6,{})
        self.assertEqual(enter["event_key"],bias.order_key(1.))
        self.assertEqual(leave["event_key"],enter["event_key"])
        self.assertEqual((enter["direction"],leave["direction"]),("enter","exit"))
        self.assertEqual((enter["after_winner"],leave["after_winner"]),(1,0))

    def test_bias_column_agrees_with_the_original_direct_midpoint_core(self):
        q=rows();q[0][0]=.25;q[0][48]=.5
        h=hidden();h[0]=1.;c=leaf.prepare_coordinate(q,1,48,{})
        scores=full_scores(q,h,(1.,-1.));path=leaf.extract_path(c,h,{})
        self.assertEqual(len(path.constants),2)
        event=leaf.state_event(c,h,scores,[True]*6,{})
        direct=bias.first_winner(path.constants[0][1],1.,1,4,c.low,c.high,{})
        self.assertEqual(event["event_key"],direct)

    def test_fixed_sibling_and_intermediate_endpoint_overflow_refuse_with_costs(self):
        for fixed in (True,False):
            q=rows();h=hidden();h[0]=1.
            first,second=(1,9) if fixed else (8,16)
            q[0][first]=bias.MAX;q[0][second]=bias.MAX if fixed else -bias.MAX
            h[first]=h[second]=1.
            c=leaf.prepare_coordinate(q,1,0,{})
            work={}
            if fixed:
                with self.assertRaisesRegex(ValueError,"fixed additions produced nonfinite"):
                    leaf.extract_path(c,h,work)
                self.assertGreater(work["fixed_additions_completed"],0)
            else:
                path=leaf.extract_path(c,h,work)
                self.assertEqual(leaf.score_path(path,0.,work),0.)
                with self.assertRaisesRegex(ValueError,"dynamic additions produced nonfinite"):
                    leaf.state_event(c,h,full_scores(q,h,(0.,0.)),[True]*6,work)
                self.assertGreater(work["dynamic_additions_completed"],0)
            json.dumps(work,allow_nan=False)

    def test_budget_failure_retains_attempted_and_completed_arithmetic_without_event(self):
        q,h,mask,c,scores=case()
        work={};calls=0
        def budget():
            nonlocal calls
            calls+=1
            if calls==12:raise TimeoutError("manufactured interrupted budget")
        with self.assertRaises(TimeoutError):
            leaf.state_event(c,h,scores,mask,work,budget)
        self.assertEqual(work["state_events_attempted"],1)
        self.assertGreater(work["fixed_products_completed"],0)
        self.assertNotIn("state_events_completed",work)
        json.dumps(work,allow_nan=False)


if __name__=="__main__":unittest.main()
