"""Pinned old packet metadata; original fresh path remains unchanged."""
import ast
import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import value_graph as VG
import exact_dag_certificate as E
import paired_world as P
import capacity_world as C
import frame_groups as F
import world_journal as J
from test_paired_world import fixture
from test_capacity_world import args


def historical(public):
    public["packets"]=["boundary_"+str(i)+".json" for i in range(1,7)]
    public["packet_sha256"]=[str(i)*64 for i in range(1,7)]
    return P.digest(P.canonical(public))


class SeenCapacityControls(unittest.TestCase):
    def setUp(self):self.old=dict(VG.WORK);VG.WORK.update({k:0 for k in VG.WORK})
    def tearDown(self):VG.WORK.clear();VG.WORK.update(self.old)

    def test_manufactured437_numeric_calls_and_retained_public_are_unchanged(self):
        with tempfile.TemporaryDirectory() as d:
            case=args(Path(d)/"retained");expected=historical(case["graph"]["public"])
            original=P.canonical(case["graph"]);case["seen_public_sha256"]=expected
            result=C.measure(**case)
            self.assertEqual(P.canonical(case["graph"]),original)
            self.assertEqual((VG.WORK["hidden_forward_calls"],VG.WORK["readout_forward_calls"],VG.WORK["complete_policy_DPs"]),(1,3,3))
            self.assertEqual(result["seen_public_admission"]["original_public_sha256"],expected)
            self.assertFalse(result["all512_capacity_guaranteed"])
            raw=(case["root"]/"GROUP_00.frames").read_bytes()
            _,whole=F.decode(raw[len(F.MAGIC):],{},lambda:None)
            checkpoint=J.recover(whole,{})["checkpoint"]
            self.assertEqual(checkpoint["construction"]["graph"]["public"],case["graph"]["public"])
            self.assertEqual(checkpoint["prefix"]["result"]["graph_canonical_sha256"],P.digest(original))

    def test_fresh_entry_rejects_old_metadata_and_wrong_seen_pin_precedes_head(self):
        graph,H,heads,pins=fixture();expected=historical(graph["public"])
        for kwargs in ({},{"seen_public_sha256":"0"*64}):
            with self.assertRaises(ValueError):
                P.evaluate_world(graph,H,heads,pins,"IID",VG,E,{},**kwargs)
        self.assertEqual(VG.WORK["readout_forward_calls"],0)
        graph["public"]["id"]="changed after binding"
        with self.assertRaisesRegex(ValueError,"pin differs"):
            P.evaluate_world(graph,H,heads,pins,"IID",VG,E,{},seen_public_sha256=expected)
        self.assertEqual(VG.WORK["readout_forward_calls"],0)
        path=Path(P.__file__).resolve().parent.parent/"wsp_renewal_upper_batch_20261130/run_batch.py"
        calls=[n for n in ast.walk(ast.parse(path.read_bytes())) if isinstance(n,ast.Call)
               and isinstance(n.func,ast.Attribute) and n.func.attr=="evaluate_world"]
        self.assertEqual(len(calls),1)
        self.assertNotIn("seen_public_sha256",[k.arg for k in calls[0].keywords])

    def test_seen_projection_preserves_strict_support_and_never_opens_packet(self):
        graph,_,_,_=fixture();public=graph["public"];expected=historical(public);before=P.canonical(public)
        with patch("builtins.open",side_effect=AssertionError("no packet IO")):
            result=P.seen_public_contract(public,"IID",expected)
        self.assertEqual(P.canonical(public),before);self.assertEqual(result["packet_files_opened"],0)
        self.assertFalse(result["fresh_sample"])
        public["read_price"][0]=.13;expected=P.digest(P.canonical(public))
        with self.assertRaisesRegex(ValueError,"outside frozen"):
            P.seen_public_contract(public,"IID",expected)
        public["read_price"][0]=.03;public["packets"][0]="../boundary_1.json"
        with self.assertRaisesRegex(ValueError,"packet metadata"):
            P.seen_public_contract(public,"IID",P.digest(P.canonical(public)))


if __name__=="__main__":unittest.main()
