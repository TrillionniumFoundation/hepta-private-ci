"""Independent small examples for visibility, selection, and paired denominators."""
import unittest
from types import SimpleNamespace

import numpy as np

from .. import language,student
from . import corpus,weights,score


def episode(private=False,teacher=0,trial=0):
    hidden = [dict(role="user",tool_calls=[dict(name="sample")]),
              dict(role="tool",requestor="user")] if private else []
    events = [dict(role="assistant",content="greeting"),*hidden,
              dict(role="user",content="sample"),dict(role="assistant",tool_calls=[dict(name="call")]),
              dict(role="tool",requestor="assistant"),dict(role="assistant",content="response")]
    messages = [m for m in events if corpus.visibility.keep(m)]
    return corpus.Episode(0,trial,teacher,messages,int(private)),events


class Calibration(unittest.TestCase):
    def test_scalar_and_group_against_grid(self):
        delta = np.log([.2,1.3,3.,8.])
        w = np.array([.06,.1,.07,.02])
        for center,penalty in ((.5,0.),(.3,.005),(.7,.2)):
            opt = weights.text_weight(delta,w,center,penalty)
            def objective(a):
                return -np.log2((1.-a)+a*np.exp(delta))@w+penalty*(a-center)**2
            self.assertLessEqual(objective(opt),min(map(objective,np.linspace(0,1,2001)))+1.e-12)
        self.assertEqual(weights.text_weight(np.ones(4),w),1.)
        self.assertEqual(weights.text_weight(-np.ones(4),w),0.)
        self.assertEqual(weights.text_weight(np.empty(0),np.empty(0),.2,.005),.2)
        self.assertAlmostEqual(weights.text_weight(np.array([1000.,-1000.]),np.ones(2)),.5)

    def test_actions_and_unknowns(self):
        a = np.array([[.8,.2],[.4,.6],[.6,.4]])
        b = np.array([[.1,.9],[.3,.7],[.2,.8]])
        y = np.array([0,1,-1])
        w = np.array([.2,.35,.45])
        adv,norm = weights.action_terms(a,b,y)
        optimum = weights.decision_weight(adv,norm,w,.6,.005)
        truth = np.eye(3)[y]
        def objective(z):
            pred = np.c_[a+z*(b-a),np.zeros(3)]
            return np.square(pred-truth).sum(1)@w+.005*(z-.6)**2
        self.assertLessEqual(objective(optimum),min(map(objective,np.linspace(0,1,1001)))+1.e-12)
        self.assertAlmostEqual(weights.decision_weight(adv,norm*0,w*0),.5)

    def test_teacher_then_task_weights(self):
        rows = [SimpleNamespace(task=k,teacher=t) for k,t in [(0,0),(0,0),(0,1),(1,1)]]
        n = np.array([3,7,7,11])
        w = weights.sample_weights(rows,np.arange(4),n)
        np.testing.assert_allclose(w*n,[.075,.175,.25,.5])
        rows[0].teacher = -1
        with self.assertRaises(ValueError):
            weights.sample_weights(rows,np.arange(4),n)

    def test_lexical_mixture_is_normalized(self):
        p = np.array([[.1,.2,.7],[.3,.25,.45]])
        a = np.array([.1,.6])
        mass = score.mixed_mass(p,a)
        expected = np.array([[.01,.02,.97],[.18,.15,.67]])
        np.testing.assert_allclose(mass,expected)
        k,m = np.log([.01,.5]),np.log([.3,.08])
        for f in (0.,1.,.25,a):
            np.testing.assert_allclose(np.exp(weights.blend_logp(k,m,f)),
                                       (1.-f)*np.exp(k)+f*np.exp(m))


class Observations(unittest.TestCase):
    def test_hidden_actions_absent_and_future_swap(self):
        item,events = episode(True)
        other,_ = episode(False)
        stat,meth = corpus.visibility_stats(events)
        self.assertEqual((stat["hidden_user_calls"],stat["hidden_returns"],len(meth)),(1,1,1))
        self.assertEqual(stat["changed_eligibility"],0)
        self.assertEqual(list(corpus.project(item,0,{})),list(corpus.project(other,0,{})))
        old = list(corpus.project(item,0,{}))[1]
        item.messages[2] = dict(role="assistant",content="changed decision")
        item.messages[-1] = dict(role="assistant",content="changed future")
        self.assertEqual(old.state,list(corpus.project(item,0,{}))[1].state)
        with self.assertRaises(ValueError):
            corpus.first_map([episode(teacher=-1)[0]])

    def test_trial_completion(self):
        eps = [episode(i>1,-1,i)[0] for i in range(4)]
        rows,diag = corpus.encode(eps,dict(o4={}),{})
        text = language.Text(rows)
        data = student.encode(rows,text,[(),("call",)],text.vocab)
        hit = data.labels.numpy().copy()
        opening = np.ones(len(rows),bool)
        m,_,_ = score.action_metrics(rows,data,diag,hit,opening)
        self.assertEqual((m["all_actions"],m["all_four"],m["first_joint"]),(4,1,4))
        diag[0,4] = 1
        hit[2] = 0
        m,_,_ = score.action_metrics(rows,data,diag,hit,opening)
        self.assertEqual((m["all_actions"],m["all_four"],m["first_joint"]),(2,0,3))

    def test_within_task_high_low_and_tie(self):
        diag = np.array([(j,i,k if not j else 2,2,0) for j in (0,1)
                         for i,k in enumerate((4,3,2,1))])
        gain = np.tile([[1.,2.,1.,2.],[2.,1.,0.,2.],[0.,3.,0.,2.],[0.,2.,0.,2.]],(2,1))
        r = score.paired(diag,2,gain)
        self.assertEqual(r["tasks"],1)
        self.assertAlmostEqual(r["means"]["high_minus_low"]["language"],1.)
        self.assertAlmostEqual(r["means"]["high_minus_low"]["action"],.25)
        self.assertEqual(score.paired(diag,3,gain)["tasks"],0)

    def test_paired_result_family(self):
        values = {s:{k:{m:np.ones(38)*(1. if k=="action" else -1.)*
                        {"scalar":1,"adaptive":2}.get(m,0) for m in
                       ("neural","ridge","kn90","kn90_half","half","scalar","adaptive")}
                    for k in ("action","text")} for s in ("o4","mini")}
        items,passed = score.comparisons(values)
        self.assertEqual(len(items),16)
        self.assertTrue(all(passed.values()))
        self.assertTrue(all(x["wins"]==38 and x["passed"] for x in items))


if __name__=="__main__":
    unittest.main()
