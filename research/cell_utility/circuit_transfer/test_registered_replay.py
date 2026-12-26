import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import registered_replay as rr

HERE = Path(__file__).resolve().parent


class Registration(unittest.TestCase):
    def test_result(self):
        file = (HERE/"registered_result.json").read_bytes()
        outcome = json.loads(file)
        monitor = json.loads((HERE/"registered_exit.json").read_bytes())
        self.assertEqual(monitor["exit_code"],0)
        self.assertTrue(monitor["output_complete"] and monitor["output_durable"]
                        and monitor["terminal_publication_confirmed"] and not monitor["automatic_retry"])
        self.assertEqual(monitor["log_bytes"]["stdout"]["stored"],len(file))
        self.assertEqual(monitor["log_bytes"]["stderr"]["seen"],0)
        self.assertEqual(outcome["changed"],[147,147])
        self.assertEqual((len(set(outcome["cases"])),len(set(outcome["rejections"]))),(32,27))
        self.assertTrue(set(outcome["rejections"])<=set(outcome["cases"]))
        self.assertEqual(len(set(outcome["profiles"])),2)
        self.assertFalse(outcome["kernel"] or outcome["training"] or outcome["adoption"])
        self.assertEqual(outcome["archive"],rr.ARCHIVE)
        self.assertEqual(outcome["source_protocol"],rr.PROTOCOL)

    @unittest.skipUnless(os.getenv("R41"),"registered E6 upstream sources")
    def test_original_pins(self):
        ref,code = rr.load_sources(Path(os.environ["R41"]))
        result = json.loads((HERE/"registered_result.json").read_bytes())
        self.assertEqual(rr.ref_ids(ref),result["fixtures"])
        with TemporaryDirectory() as work:
            found = {q["sha256"]:b"placeholder" for q in result["fixtures"].values()}
            raw = rr.relocate(ref,Path(work),found)
            self.assertEqual(rr.pin(raw),result["relocated"])
            self.assertRaises(ValueError,rr.inputs,Path(work)/"params.json",ref)

    @unittest.skipUnless(os.getenv("R39"),"upstream PFG receipt")
    def test_distinct_pfg(self):
        root = Path(os.environ["R39"])/"literature/independent_reviews_r2/fwsp_e6_recipe/qualification_q1"
        first = json.loads((HERE/"pfg38_result.json").read_bytes())
        other = json.loads((root/"RESULT.json").read_bytes())
        for k in ("cpu_seconds","rss_kib","wall_seconds"):
            first.pop(k)
            other.pop(k)
        self.assertEqual(first,other)
