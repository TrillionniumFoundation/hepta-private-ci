import json
from hashlib import sha256
from pathlib import Path
from unittest import TestCase
from .check import PINS,MACHINE,CORE,EXPECTED


class LDL(TestCase):
    def test_schedule(self):
        doc = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual((PINS,MACHINE,CORE,EXPECTED),(doc["sources"],doc["image"],doc["program"],doc["installation"]))
        rows = doc["menu"]
        self.assertEqual(len(rows),12)
        steps = [v["steps"] for v in rows.values()]
        self.assertEqual(max(steps),49187656)
        self.assertEqual(sum(steps),177593834)
        self.assertEqual(sum(n>10000000 for n in steps),4)
        self.assertTrue(all(0<x<=90911072 for x in steps))
        self.assertEqual(sorted(v["expected"]["values"][0] for v in rows.values()),[0,0,0,1,2,3,3,3,5,6,7,7])
        for key,value in rows.items():
            self.assertTrue(value["core_matches"] and value["native_matches_bytes"])
            buffers = value["expected"]["buffers"]
            self.assertEqual([b["argument"] for b in buffers],[0,1,2])
            self.assertEqual([b["kind"] for b in buffers],["readbuf","mutbuf","mutbuf"])
            if not value["expected"]["values"][0]:
                self.assertEqual([b["byte_length"] for b in buffers],[68696,13144,1272])
            else:
                output = bytes.fromhex("a55ac33c969669a5")*159
                workspace = b"\xa5"*13144
                self.assertEqual(buffers[2]["sha256"],sha256(output[:buffers[2]["byte_length"]]).hexdigest())
                untouched = buffers[1]["sha256"]==sha256(workspace[:buffers[1]["byte_length"]]).hexdigest()
                self.assertEqual(untouched,not key.endswith("late_pivot_refusal"))
