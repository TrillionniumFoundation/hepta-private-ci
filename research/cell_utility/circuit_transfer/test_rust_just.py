from copy import deepcopy
import json
import unittest

from rust_just import scoped
from rust_just_verify import CASES,HERE,verify,summarize


class ProjectedSuite(unittest.TestCase):
    def test_audit(self):
        data=json.loads((HERE/"rust_just_check.json").read_bytes())
        self.assertEqual(summarize(CASES),data)
        self.assertEqual(data["suites"]["fast"]["count"],509)

    def test_no_truncated_capture(self):
        row,=json.loads((HERE/"rust_just_fast.json").read_bytes())
        for k,v in (("complete",False),("outer_code",100)):
            with self.assertRaises(ValueError):
                verify(dict(row,**{k:v}),0,60,True)
        for k,v in (("code",100),("junit_cases",0),("case_seconds",{}),("numbers",["508 passed"])):
            changed=deepcopy(row)
            changed["worker"]["test"][k]=v
            with self.assertRaises(ValueError):
                verify(changed,0,60,True)

    def test_no_timeout_relabeling(self):
        row,=json.loads((HERE/"rust_just_extended.json").read_bytes())
        with self.assertRaises(ValueError):
            verify(row,1,60,True)
        row["worker"]["test"]["slowest"][0][0]=0
        with self.assertRaises(ValueError):
            verify(row,1,360,True)

    def test_no_unpinned_config(self):
        with self.assertRaisesRegex(ValueError,"overrides"):
            scoped("[profile.default]\n")
        with self.assertRaisesRegex(ValueError,"scope"):
            scoped("[profile.default]\nfilter = 'package(codex-core) & test(a)'\n")


if __name__=="__main__":
    unittest.main()
