import json
from collections import Counter
from pathlib import Path
from unittest import TestCase
from .shapes import classify,split_runs


class Archive(TestCase):
    def test_totals(self):
        r = json.loads(Path(__file__).with_name('shapes.json').read_bytes())
        self.assertEqual(len(r),6)
        for label,total,eligible,tools,plain in [('passed',1353,1125,2914,3498),
                                                  ('other',615,485,1301,1586)]:
            episodes = [d[label]['episodes'] for d in r.values()]
            self.assertEqual(sum(a['total'] for a in episodes),total)
            self.assertEqual(sum(a['any_tools'] for a in episodes),eligible)
            self.assertTrue(all(a['whole_run']==0 for a in episodes))
            u = sum((Counter(d[label]['segments']) for d in r.values()),Counter())
            self.assertEqual((u['tools'],u['plain']),(tools,plain))

    def test_break(self):
        msg = dict(role="assistant",content="synthetic")
        usr = dict(role="user")
        call = dict(role="assistant",tool_calls=[dict(id='a',name='get_order_details',requestor='assistant')])
        out = dict(role='tool',requestor='assistant',id='a')
        rows = split_runs([msg,usr,call,out,msg,usr,msg,usr,call])
        self.assertEqual([classify(r,"retail") for r in rows],["tools","plain","no_terminal"])
        self.assertEqual(classify([call,out,msg],"airline"),"unsupported_call")
        self.assertEqual(classify([call,out,out,msg],"retail"),"unsupported_result")
        self.assertEqual(classify([call,msg],"retail"),"ordering")
