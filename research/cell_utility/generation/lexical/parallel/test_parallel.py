import unittest

import numpy as np

from . import schema,model,score
from ..telecom.corpus import Episode

S = schema.Schema(("commit","get_customer_by_id","get_details_by_id"),
                  ("get_customer_by_id","get_details_by_id"))
X,Y = S.reads


def assistant(*calls):
    return dict(role="assistant",tool_calls=[dict(name=k) for k in calls])


def result(text=""):
    return dict(role="tool",requestor="assistant",content=text)


def series(owner=0):
    return Episode(0,0,owner,[assistant(),dict(role="user",content="sample"),
                    assistant(X),result('{"line_ids":[0,1]}'),assistant(Y),result(),
                    assistant(Y),result(),assistant(),dict(role="user",content="again"),
                    assistant(Y),result(),assistant("commit"),result(),assistant()] ,0)


class StaticSchema(unittest.TestCase):
    def test_no_execution(self):
        code = """
raise RuntimeError("not executable")
class TelecomTools:
    @is_tool(ToolType.READ)
    def read(self,x): pass
    def internal(self): pass
    @is_tool(ToolType.WRITE)
    def write(self,x,y): pass
"""
        parsed,meta = schema.extract(code)
        self.assertEqual(parsed.names,("read","write"))
        self.assertEqual(parsed.reads,("read",))
        self.assertTrue(parsed.valid(("write",)))
        self.assertFalse(parsed.valid(("write","read")))
        self.assertFalse(parsed.valid(("internal",)))
        self.assertFalse(parsed.valid(("read",)*7))
        self.assertEqual(meta["arguments"],{"1":1,"2":1})

    def test_hint_only(self):
        source = series()
        base = schema.records([source],{},S)
        hinted = schema.records([source],{},S,with_hints=True)
        self.assertTrue(all(x.hint is None for x in base))
        self.assertEqual([x.hint for x in hinted[:3]],[None,2,None])
        source.messages[3] = result('{"line_ids":[12,13]}')
        self.assertEqual(hinted,schema.records([source],{},S,with_hints=True))
        source.messages[3] = result('{"line_ids":[5]}')
        self.assertEqual(base,schema.records([source],{},S))
        source.messages[3] = result('{"line_ids":"abc"}')
        self.assertEqual(base,schema.records([source],{},S,with_hints=True))

    def test_proxy_and_role(self):
        source = schema.records([series()],{},S)
        suffix = schema.proxy(source,S)
        self.assertEqual(suffix,{0:(X,Y,Y),1:(Y,Y),2:(Y,),4:(Y,)})
        with self.assertRaises(ValueError):
            schema.proxy(schema.records([series(-1)],{},S),S)
        altered = series()
        altered.messages[4] = assistant("commit")
        new = schema.records([altered],{},S)
        self.assertEqual([r.x for r in source[:2]],[r.x for r in new[:2]])
        self.assertEqual(schema.proxy(new,S)[0],(X,))

    def test_indistinguishable_batching(self):
        # Identical training and prediction prefix, two possible grouping policies.
        a,b = series(-1),series(-1)
        b.messages[4:8] = [assistant(Y,Y),result(),result()]
        first = schema.records([a],{},S,with_hints=True)[1]
        second = schema.records([b],{},S,with_hints=True)[1]
        self.assertEqual(first.x,second.x)
        self.assertEqual(first.hint,second.hint)
        self.assertNotEqual(first.target,second.target)
        trained = model.train(schema.records([series()],{},S),S)
        outputs = model.predict(trained,[first,second])
        for v in outputs.values():
            self.assertEqual(v[0],v[1])
            self.assertLessEqual(sum(t==z.target for t,z in zip(v,[first,second],strict=True)),1)

    def test_decode_uses_only_reads(self):
        trained = model.train(schema.records([series()],{},S),S)
        for f in (None,*S.names):
            for n in range(1,7):
                result = model.decode(trained,f,n,[np.array([0.,1.])]*5,10)
                self.assertTrue(all(S.valid(v) for v in result.values()))
                if f in (None,"commit"):
                    self.assertEqual(len(set(result.values())),1)
                if f==Y:
                    self.assertEqual(result["shape"],(Y,)*6)
        self.assertEqual(model.decode(trained,X,3,[np.array([1.,0.])]*5,None)["reuse"],(X,Y,Y))

    def test_missed_singleton_decomposition(self):
        rows = [schema.Row(i,i,-1,(),target,False,None) for i,target in
                enumerate(((X,Y),(X,),(Y,),("other",),()))]
        pred = dict(single=[(X,),(X,),(Y,),(Y,),()],reuse=[(X,Y),(X,Y),(Y,),(Y,),()])
        summary,rates = score.outcome(rows,pred)
        self.assertEqual(summary["reuse"]["parallel"],1)
        self.assertEqual(summary["reuse"]["harmful_extension"],1)
        self.assertEqual(summary["reuse"]["total_delta"],0)
        self.assertEqual(rates["reuse"]["parallel"].tolist(),[1.])
        audit = schema.summary(rows,S,set(S.names))
        self.assertEqual(audit["mismatched_unseen"],1)
        self.assertEqual(audit["out_of_schema"],1)

    def test_primary_rules(self):
        data = {s:{name:dict(all=np.full(10,float(name!="single")),
                            parallel=np.full(4,float(name=="reuse")))
                   for name in ("single","repeat","slots","reuse","shape")} for s in ("o4","mini")}
        metrics,passed = score.estimate(data)
        self.assertEqual(len(metrics),8)
        self.assertTrue(passed)
        self.assertEqual(sum(x["primary"] for x in metrics),3)


if __name__=="__main__":
    unittest.main()
