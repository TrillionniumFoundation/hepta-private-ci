"""Offline regression checks. Existing receipts in memory only, no calls to Cargo or the host."""
import copy
from pathlib import Path
import sys
import unittest

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import verify as v


class TestNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.current=v.read_inputs()
        cls.report,cls.events=v.assess(cls.current)
        cls.src=cls.current[1]["test"]
        cls.lines=cls.src.splitlines()
        cls.start=cls.lines.index(v.START)+1
        cls.data=cls.current[2]
        cls.log=v.logs(cls.data)
        cls.pre=v.json.loads(cls.current[1]["preflight"])
        cls.nodes=v.scope.reconstruct(cls.current[0])

    def parse_reject(self,text):
        with self.assertRaises(ValueError):
            v.parse(text)

    def test_bound_reference(self):
        self.assertEqual(self.report["identity"]["published"],v.HEAD)
        self.assertEqual(self.report["native"]["pass_per_package"],
                         dict(zip(v.CRATES,(159,65,347))))
        self.assertEqual(self.report["native"]["binaries_with_pass"],27)
        self.assertEqual(len(self.events),571)
        self.assertEqual(len(self.report["history_overlap"]["same_883_tests"]),39)
        self.assertFalse(self.report["history_overlap"]["193_dual_revocation_in_pass_lines"])

    def test_three_targets_not_three_tests(self):
        groups=self.report["history_overlap"]["named_driver_targets"]
        self.assertEqual([len(g["current_cases"])for g in groups],[1,3,1])
        self.assertEqual([g["blob_joint197"]==g["blob_main192"]for g in groups],[False,False,True])

    def test_gate_was_not_single_pass(self):
        self.assertFalse(self.report["prior_original_gate"]["single_all_green_invocation"])
        self.assertEqual(self.report["prior_exit_codes"]["tests"],101)
        self.assertEqual(self.report["prior_exit_codes"]["tests2"],100)

    def test_duplicate_qualified_name(self):
        a=self.lines.copy()
        old=a[self.start+1]
        a[self.start+1]=old.split(") ",1)[0]+") "+a[self.start].split(") ",1)[1]
        self.assertNotEqual(old,a[self.start+1])
        self.parse_reject("\n".join(a))

    def test_lost_result(self):
        self.parse_reject(self.src.replace(self.lines[self.start+143],"",1))

    def test_duplicate_run(self):
        self.parse_reject(self.src+self.src)

    def test_pass_relabel(self):
        self.parse_reject(self.src.replace("PASS [","FAIL [",1))

    def test_duplicate_ordinal(self):
        self.parse_reject(self.src.replace("(100/571)","(101/571)",1))

    def test_wrong_skip_count(self):
        self.parse_reject(self.src.replace("37 skipped","36 skipped"))

    def test_wrong_profile(self):
        self.parse_reject(self.src.replace("profile: local","profile: other"))

    def test_preflight_mismatch(self):
        logs=copy.deepcopy(self.log)
        logs["s198full"][-1]=logs["s198full"][-1].replace(v.PRE,"0"*64)
        with self.assertRaises(ValueError):
            v.receipts(logs,self.pre,self.nodes)

    def test_internal_rc_required(self):
        logs=copy.deepcopy(self.log)
        logs["s198full"][2]=logs["s198full"][2].replace("terminal 0","terminal 101")
        with self.assertRaises(ValueError):
            v.receipts(logs,self.pre,self.nodes)

    def test_outer_rc_required(self):
        d=copy.deepcopy(self.data)
        d["jobs"]["s198full"]["exit"]=1
        with self.assertRaises(ValueError):
            v.logs(d)

    def test_missing_publication_entry(self):
        d=copy.deepcopy(self.data)
        d["publication"]["files"].pop()
        with self.assertRaises(ValueError):
            v.tree_check(self.current[0],d,self.pre)

    def test_wrong_cli_identity(self):
        m=copy.deepcopy(self.pre)
        m["codex"]["sha256"]="0"*64
        with self.assertRaises(ValueError):
            v.tree_check(self.current[0],self.data,m)

    def test_partial_mapping(self):
        prior=v.scope.verify(self.current[0])
        selected=set(self.events)
        selected.remove((v.CRATES[2],prior["existing_883_tests"][0]["identities"][0]))
        with self.assertRaises(ValueError):
            v.map_prior(self.current[0],prior,self.nodes,sorted(selected))

    @unittest.skipUnless(v.INVENTORY,"no later inventory")
    def test_later_roster(self):
        roster=self.report["later_inventory"]
        self.assertEqual(roster["nonignored_matches"],571)
        self.assertEqual(len(roster["ignored_names_in_later_list"]),37)
        self.assertFalse(roster["original_test_binary_identity_proved"])

    @unittest.skipUnless(v.INVENTORY,"no later inventory")
    def test_inventory_unmapped(self):
        with self.assertRaises(ValueError):
            v.roster(self.current[-1],self.log,self.events[:-1],self.report["execution"])

    @unittest.skipUnless(v.INVENTORY,"no later inventory")
    def test_inventory_chronology(self):
        when=dict(self.report["execution"],after=self.report["later_inventory"]["finished"])
        with self.assertRaises(ValueError):
            v.roster(self.current[-1],self.log,self.events,when)


if __name__=="__main__":
    unittest.main()
