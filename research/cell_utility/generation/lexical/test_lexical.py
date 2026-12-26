"""All fixtures are invented, local, and independent of the held teacher."""
from dataclasses import replace
import math
import unittest

import numpy as np
import torch

from . import language as lang, records as rec, score, student

DOMAIN = "retail"
END = 256


def synthetic():
    rows = []
    for trial in range(8):
        messages = [
            dict(role="user",content="sample alpha"),
            dict(role="assistant",content=f"one {trial} two."),
            dict(role="user",content="sample beta"),
            dict(role="assistant",tool_calls=[dict(name="calculate"),dict(name="calculate")]),
            dict(role="tool"),
            dict(role="assistant",content="two three "),
        ]
        rows.extend(rec.project(DOMAIN,trial//4,trial%4,trial,messages))
    return rows


class Words(unittest.TestCase):
    def test_boundaries(self):
        for raw in (b"",b" ",b"a\t\r\nb",b"x"*24,b"y"*23,b"y"*49,b"a b! ",bytes(range(256))):
            parts = list(rec.blocks(raw))
            self.assertEqual(tuple(q for p in parts for q in p),(*raw,END))
            for part in parts:
                self.assertLessEqual(len(part),24)
                self.assertFalse(set(part[:-1]) & rec.BOUNDARIES)
                self.assertTrue(part[-1] in rec.BOUNDARIES or len(part)==24)
        self.assertEqual(list(rec.blocks(b"a ")),[(97,32),(END,)])

    def test_enumerate_every_leaf(self):
        # Restricted alphabet, two stopping symbols and a forced 3-symbol leaf.
        vocab = [(32,), (97,END), (97,97,97)]
        mass = np.array([.17,.13,.11,.59])
        def kernel(path):
            value = np.zeros(257)
            value[[32,97,END]] = [.2,.65,.15] if not path else [.1,.7,.2]
            return value
        def leaves(path=(),p=1.):
            if path and (path[-1] in rec.BOUNDARIES or len(path)==3):
                yield path,p
            else:
                for v in [32,97,END]:
                    yield from leaves((*path,v),p*kernel(path)[v])
        prior = dict(leaves())
        self.assertAlmostEqual(sum(prior.values()),1.)
        direct = dict(zip(vocab,mass[:-1],strict=True))
        p = np.exp(lang.mix(np.log(list(prior.values())),np.array([direct.get(w,0.) for w in prior]),
                            np.full(len(prior),mass[-1])))
        out = dict(zip(prior,p,strict=True))
        self.assertAlmostEqual(sum(out.values()),1.)
        self.assertAlmostEqual(out[97,END],.13+.59*.65*.2)
        self.assertAlmostEqual(out[END,],.59*.15)
        self.assertAlmostEqual(out[97,97,32],.59*.65*.7*.1)
        prefix = ()
        while prefix not in out:
            branches = [sum(z for w,z in out.items() if w[:len(prefix)+1]==(*prefix,v))
                        for v in range(257)]
            prefix += (int(np.argmax(branches)),)
        self.assertEqual(lang.opening(vocab,mass,kernel,limit=3),prefix)

    def test_lexical_gradients_at_escape(self):
        logits = torch.tensor([[.5,.2,.3],[.1,.5,.4]],dtype=torch.float64).log().requires_grad_()
        loss = student.lexical_loss(logits,torch.tensor([0,2]),
                                    torch.tensor([.1,.025],dtype=torch.float64).log())
        expected = -.5*(math.log(.53)+math.log(.01)+.25*(math.log(.5)+math.log(.4)))
        self.assertAlmostEqual(float(loss.detach()),expected)
        loss.backward()
        self.assertTrue(torch.isfinite(logits.grad).all())

    def test_independent_byte_product(self):
        train = lang.Text(synthetic())
        table = lang.fit(train.raw)
        letters = lang.kernel(table)
        for text in (b"aa ",b"\xff\xfa",b"a"*24,b"a"*23,b"a b"):
            row = replace(synthetic()[0],text=text)
            test = lang.Text([row])
            logp = dict(lang.rates(table,test,False))["kn90_half"]
            history, pos = (), 0
            for part,value in zip(test.parts,logp,strict=True):
                ref = 0.
                for v in part:
                    p = letters(history)
                    self.assertAlmostEqual(float(p.sum()),1.)
                    ref += math.log(p[v])
                    history = (*history,v)
                    pos += 1
                self.assertAlmostEqual(ref,value)
            self.assertEqual(pos,len(text)+1)

    def test_crossfit_removes_whole_task(self):
        rows = synthetic()
        original = lang.Text(rows)
        original_rates = lang.crossfit(original)
        changed = [replace(r,text=b"rare different sentence") if r.task==0 and r.trial==4 and r.text
                   else r for r in rows]
        alternative = lang.Text(changed)
        alternative_rates = lang.crossfit(alternative)
        self.assertTrue(np.array_equal(original_rates[:original.n[0]],alternative_rates[:original.n[0]]))
        other = lang.Text([r for r in rows if r.task!=0])
        check = lang.Text(rows[:1])
        expected = dict(lang.rates(lang.fit(other.raw),check,False))["kn90_half"]
        np.testing.assert_allclose(expected,original_rates[:original.n[0]],atol=1e-12)

    def test_count_outside(self):
        rows = synthetic()
        train = lang.Text(rows)
        test = lang.Text([replace(rows[0],text=b"new ")])
        prior = np.log([.25,.75])
        estimate = lang.counts(train,test,prior)
        self.assertAlmostEqual(float(estimate[0]),prior[0]+math.log(8/(len(train.parts)+8))
                               +6*math.log(8/(len(train.events)+8)))
        self.assertTrue(np.all(np.isfinite(estimate)))


class Causal(unittest.TestCase):
    def test_budget_and_teachers(self):
        rows = synthetic()
        shuffled = rec.shuffle_sources(DOMAIN,rows)
        self.assertEqual(len({(r.trial,x) for r,x in zip(rows,shuffled,strict=True)}),8)
        self.assertEqual(sum(shuffled),12)
        sets = rec.subsets(DOMAIN,rows)
        self.assertEqual({len(sets[k]) for k in ("gpt","claude","equal")},{12})
        self.assertEqual(sum(r.teacher for r in sets["equal"]),6)
        self.assertEqual(len({r.trial for r in sets["gpt"]}&{r.trial for r in sets["claude"]}),0)

    def test_future_swap_and_source_blindness(self):
        def events(assistant,extra):
            return list(rec.project(DOMAIN,0,0,0,[
                dict(role="user",content="sample alpha"),assistant,
                dict(role="user",content=extra),dict(role="assistant",content="x")]))
        a = events(dict(role="assistant",content="one a"),"alpha")
        b = events(dict(role="assistant",content="new unseen text"),"beta")
        c = events(dict(role="assistant",tool_calls=[dict(name="calculate")]),"gamma")
        x = synthetic()
        labels = rec.catalog(DOMAIN,x)
        vocab = lang.Text(x).vocab
        torch.manual_seed(1776)
        net = student.Student(len(labels),len(vocab))
        outputs = []
        for series in (a,b,c):
            self.assertEqual(series[0].state,a[0].state)
            data = student.encode(series,lang.Text(series),labels,vocab)
            stream = student.infer(net,data,"joint")
            p = next(stream)
            q = next(stream)
            data.tag[:] = 999
            data.labels[:] = -20
            data.words[:] = -20
            repeated = student.infer(net,data,"joint")
            np.testing.assert_array_equal(p,next(repeated))
            np.testing.assert_array_equal(q,next(repeated))
            outputs.append((p[0],q[0]))
        np.testing.assert_allclose(outputs[0][0],outputs[2][0],atol=1e-8)
        np.testing.assert_allclose(outputs[0][1],outputs[1][1],atol=1e-8)
        self.assertNotEqual(a[1].state,c[1].state)

    def test_tool_tuple_and_missing(self):
        rows = synthetic()
        panel = score.Actions(rows)
        catalog = rec.catalog(DOMAIN,rows)
        self.assertTrue(panel.tool.sum()==8 and panel.first.sum()==8)
        self.assertTrue((panel.truth(catalog[:-1])==-1).sum()==8)
        predictions = score.action_controls(rows,panel,catalog)
        self.assertEqual(len(predictions),3)
        always,acc = panel.reduce(predictions["always"]==panel.truth(catalog))
        self.assertEqual(always["complete"],0.)
        np.testing.assert_allclose(acc,2/3.)

    def test_end_to_end_synthetic(self):
        rows = synthetic()
        text = lang.Text(rows)
        actions = rec.catalog(DOMAIN,rows)
        data = student.encode(rows,text,actions,text.vocab,rec.shuffle_sources(DOMAIN,rows))
        model = student.train(data,"joint",123,lang.crossfit(text))
        table = lang.fit(text.raw)
        prior = dict(lang.rates(table,text,False))["kn90_half"]
        result,a,b = score.run_student(model,data,"joint",text,text,lang.kernel(table),
                                       prior,rows,score.Actions(rows),score.Words(rows,text,rows,text))
        self.assertEqual(result["terminal"]["blocks"],len(text.events))
        self.assertTrue(np.isfinite(a).all() and np.isfinite(b).all())
        with self.assertRaises(ValueError):
            student.train(replace(data,tag=torch.zeros_like(data.tag)),"joint",123,prior)

    def test_simultaneous_family(self):
        rates = {metric:{s:np.zeros(17) for s in (*score.KN,"block_count","hierarchical","ridge",
                 "pooled","sham","gpt","claude")} for metric in ("language","accuracy")}
        for variant in ("joint","matched"):
            rates["accuracy"][variant] = np.ones(17)
            rates["language"][variant] = -np.ones(17)
        items, verdict = score.tests("airline",rates)
        self.assertTrue(all(verdict.values()))
        self.assertEqual(len(items),15)
        self.assertTrue(all(s["wins"]==17 and s["interval"]==[1.,1.] for s in items))


if __name__=="__main__":
    unittest.main()
