"""Read-only regression over the archived test reports, with in-memory negative controls."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import verify as v


class TestReplay(unittest.TestCase):
    def setUp(self):
        self.d,self.j,self.p=v.inputs()

    def test_frozen(self):
        result=v.verify()
        self.assertEqual(v.dump(result),(v.HERE/"verified.json").read_bytes())
        self.assertEqual(result["receiver"]["final_depths"],[1,0])
        self.assertEqual(len(result["receiver"]["cli_calls"]),13)
        self.assertFalse(result["rust"]["rev5_fourth_direct_denial_observed"])

    def test_retry(self):
        self.j["normal"]["patch"]=self.j["fixed"]["patch"]
        self.assertRaisesRegex(ValueError,"prior launcher error",v.identity,self.d,self.j)

    def test_tree(self):
        self.d[v.PROBE]+="\n"
        self.assertRaisesRegex(ValueError,"predecessor source",v.identity,self.d,self.j)

    def test_interim_agentd_is_not_a_final_pin(self):
        agent="codex-hepta-agentd"
        h=v.program_map(self.j["retain"]["output"],"both")[agent]["hash"]
        self.j["normalrun"]["expected_programs"][agent]=h
        self.assertRaisesRegex(ValueError,"actual launch pins",v.builds,self.d,self.j,self.p)

    def test_wrong_branch_of_revocation(self):
        key="normalbuild185/caller.log"
        self.d[key]=self.d[key].replace("history_denied=true","history_denied=false")
        self.assertRaisesRegex(ValueError,"stage 62",v.normal,self.d,self.j,self.p)

    def test_fourth_after_fifth(self):
        key="normalbuild185/caller.log"
        self.d[key]=self.d[key].replace("fourth_after_fifth=true","fourth_after_fifth=false")
        self.assertRaisesRegex(ValueError,"stage 58",v.normal,self.d,self.j,self.p)

    def test_inner_exit(self):
        job=self.j["normalrun"]
        job["output"]=job["output"].replace("exit 0 ","exit 1 ")
        self.assertRaises(ValueError,v.normal,self.d,self.j,self.p)

    def edit(self,modifier):
        name="normalbuild185/linked185.json"
        obj=json.loads(self.d[name])
        modifier(obj)
        self.d[name]=json.dumps(obj,sort_keys=True)

    def test_all_process_pairs(self):
        self.edit(lambda obj:obj["calibrated_outputs"].pop("init-3.json"))
        self.assertRaisesRegex(ValueError,"canonical process",v.chain,self.d,self.j)

    def test_helper_binding(self):
        self.j["normalrun"]["other_pins"]["open106"]=self.j["normalrun"]["other_pins"]["cli"]
        self.assertRaisesRegex(ValueError,"receiver binaries",v.chain,self.d,self.j)

    def test_fresh_binding(self):
        def edit(obj):
            obj["report"]=json.loads(self.d["linked169.json"])["report"]
        self.edit(edit)
        self.assertRaisesRegex(ValueError,"distinct experiment",v.chain,self.d,self.j)

    def test_resume(self):
        def edit(obj):
            report=json.loads(obj["report"])
            report["resume_binding"]=report["next_binding"]
            obj["report"]=json.dumps(report)
        self.edit(edit)
        self.assertRaisesRegex(ValueError,"session rebinding",v.chain,self.d,self.j)

    def test_cold_depths(self):
        def edit(obj):
            obj["cold"]=json.dumps(json.loads(obj["cold"])[::-1])
        self.edit(edit)
        self.assertRaisesRegex(ValueError,"two cold",v.chain,self.d,self.j)


if __name__=="__main__":
    unittest.main()
