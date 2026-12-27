from collections import Counter
import unittest

from . import amended as a
from .test_projection import call,slot


class Extra(unittest.TestCase):
    def test_assistant(self):
        for name in sorted(a.READ|a.WRITE):
            src = [call("get_customer_by_id","A"),slot("A"),call(name,"B"),slot("B")]
            for service in (False,True):
                seen = []
                def run(context,prefix):
                    seen.append(context//288)
                    return 1
                counts = Counter()
                records = a.src.stream(a.adapt(src,service,counts),"lookup",run,counts)
                is_write = name in a.WRITE and not service
                self.assertEqual(records,[(1,1+int(is_write))])
                self.assertEqual(seen,[1,3+int(is_write)])
                self.assertEqual(src[2]["tool_calls"][0]["name"],name)
                self.assertEqual(counts["terminal"],1)

    def test_hidden(self):
        src = [dict(call("reboot_device","a"),role="user"),slot("a","user")]
        meter = Counter()
        self.assertEqual(a.src.stream(a.adapt(src,False,meter),"lookup",None,meter),[])
        self.assertEqual(meter,Counter(hidden_calls=1,hidden_results=1))
        with self.assertRaises(ValueError):
            a.src.stream(a.adapt([call("other","q")],True,meter),"lookup",None,meter)
