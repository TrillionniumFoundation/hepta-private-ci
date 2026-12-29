"""Exercise the offline verifier on in-memory projections only."""
import json
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify import HERE, PROBE, chain, caller, dump, identity, inputs, programs, rust, verify


class Audit(unittest.TestCase):
    def setUp(self):
        self.d=inputs()
        self.j=json.loads(self.d["events.json"])
        self.plan=json.loads(self.d["ordinary193/plan.json"])
        self.pins=json.loads(self.d["rev193/pins193.json"])
        self.raw=self.d["rev193/caller.log"]
        programs_at_launch=self.pins["ready"]
        host=programs_at_launch["hepta-infer-worker"]
        self.tags=(host["hash"]+":"+str(host["size"]),programs_at_launch["hepta-cell-population"]["hash"])

    def test_real(self):
        self.assertEqual(dump(verify(self.d)),(HERE/"verified.json").read_bytes())

    def test_branch(self):
        name="revoke193-published.json"
        src=json.loads(self.d[name])
        src["after"]=src["parent"]
        self.d[name]=json.dumps(src)
        self.assertRaisesRegex(ValueError,"read-back",identity,self.d,self.plan,self.j["build"])

    def test_source(self):
        self.d["rev193/support/b04_probe.rs"]=self.d[PROBE]
        self.assertRaisesRegex(ValueError,"format only",identity,self.d,self.plan,self.j["build"])

    def test_capture(self):
        self.j["capture"]["rc"]=1
        self.assertRaisesRegex(ValueError,"outer controller",programs,self.d,self.j,self.pins)

    def test_worker(self):
        self.pins["ready"]["hepta-infer-worker"]["size"]+=1
        self.assertRaisesRegex(ValueError,"built and retained",programs,self.d,self.j,self.pins)

    def test_roster(self):
        self.pins["roster"]="0"*64
        self.assertRaisesRegex(ValueError,"new roster",programs,self.d,self.j,self.pins)

    def test_rust_outer(self):
        x=self.j["dual"]
        x["output"]=x["output"].replace("exit 0 308.","exit 1 308.")
        self.assertRaisesRegex(ValueError,"Rust command exit",rust,self.d,self.j,self.plan,self.pins)

    def test_older_entry(self):
        for k in ("normalbuild185/linked185.json","bridge194/first/linked194.json"):
            earlier=json.loads(self.d[k])["caller"]
            self.assertRaisesRegex(ValueError,"wrong selector",caller,earlier.encode(),self.plan,*self.tags)

    def test_missing_fourth(self):
        text="\n".join(s for s in self.raw.splitlines() if "B04_FOURTH_REVOKED " not in s)
        self.assertRaisesRegex(ValueError,"marker count",caller,text.encode(),self.plan,*self.tags)

    def test_order(self):
        text=self.raw.splitlines()
        a,b=[i for i,s in enumerate(text) if s.startswith(("B04_FOURTH_REVOKED","B04_FIFTH_REVOKED"))]
        text[a],text[b]=text[b],text[a]
        self.assertRaisesRegex(ValueError,"stage 61",caller,"\n".join(text).encode(),self.plan,*self.tags)

    def test_permission(self):
        text=self.raw.replace("original_generation=true source_denied=true","original_generation=true source_denied=false")
        self.assertRaisesRegex(ValueError,"stage 61",caller,text.encode(),self.plan,*self.tags)

    def test_saved(self):
        text=self.raw.replace("caller_receipt=false history_denied=true","caller_receipt=true history_denied=true")
        self.assertRaisesRegex(ValueError,"stage 63",caller,text.encode(),self.plan,*self.tags)

    def test_calibration_identity(self):
        self.d["bridge194/second/built.json"]=self.d["bridge194/first/built.json"]
        self.assertRaisesRegex(ValueError,"two receiver builds",chain,self.d,self.j)

    def test_rebind(self):
        key="rev193/linked193.json"
        nxt=json.loads(self.d[key])
        nxt["report"]=json.loads(self.d["bridge194/first/linked194.json"])["report"]
        self.d[key]=json.dumps(nxt)
        self.assertRaisesRegex(ValueError,"distinct experiment tags",chain,self.d,self.j)

    def test_depth(self):
        key="rev193/linked193.json"
        nxt=json.loads(self.d[key])
        cold=json.loads(nxt["cold"])
        cold[1]["active_depth"]=1
        nxt["cold"]=json.dumps(cold)
        self.d[key]=json.dumps(nxt)
        self.assertRaisesRegex(ValueError,"two cold reads",chain,self.d,self.j)

    def test_task_row_count(self):
        key="rev193/linked193.json"
        nxt=json.loads(self.d[key])
        del nxt["calibrated_outputs"]["task-3.json"]
        self.d[key]=json.dumps(nxt)
        self.assertRaisesRegex(ValueError,"all second receiver rows",chain,self.d,self.j)


if __name__=="__main__":
    unittest.main()
