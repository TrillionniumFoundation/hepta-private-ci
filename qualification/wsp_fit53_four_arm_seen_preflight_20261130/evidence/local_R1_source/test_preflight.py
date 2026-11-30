"""Three new adapter controls; the five old four-arm controls are not rerun."""
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "reference")]
import preflight_inputs as I
import measure_world as M
import test_four_arm as F

RECORDS = []


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.before = dict(F.VG.WORK); F.VG.WORK.update({k: 0 for k in F.VG.WORK})
        self.work = {}; self.started = time.process_time()

    def tearDown(self):
        RECORDS.append(dict(test=self.id(), original_work=dict(F.VG.WORK), adapter_work=dict(self.work),
            cpu_seconds=time.process_time()-self.started, original_checkpoints=0, provider_calls=0))
        F.VG.WORK.clear(); F.VG.WORK.update(self.before)

    def run_measure(self, root, wrong_hidden=False):
        built, H, heads, pins, base = F.fixture()
        graph = json.loads(F.DC.canonical(F.DC.serializable(built)))
        graph["public"].update(packets=["boundary_"+str(i)+".json" for i in range(1, 7)], packet_sha256=["a"*64]*6)
        built["public"] = graph["public"]
        if wrong_hidden: H[0, 0] = .125
        def build(*_):
            F.VG.WORK["own_graphs"] += 1; F.VG.WORK["own_optimal_DPs"] += 1
            return built
        def write(name, raw):
            with (root/name).open("xb") as stream: stream.write(raw)
            return I.pin(raw)
        with patch.object(F.VG, "build", build):
            return M.measure(root, graph, H, base, heads, pins, 20000, "IID", F.context(),
                F.VG, F.E, F.DC, self.work, lambda: None, write)

    def test_one_old_world_original_four_arm_API_and36_durable_checkpoints(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); result = self.run_measure(root)
            manifest = json.loads((root/"retained/MANIFEST.json").read_bytes())
            self.assertFalse(manifest["complete"]); self.assertEqual(len(manifest["worlds"]), 1)
            current = F.J.recover((root/"WORLD_BEFORE_GROUP.bin").read_bytes(), {})["checkpoint"]
            self.assertEqual((current["sequence"], current["stage"]), (36, "WORLD_COMPLETED"))
            for arm in F.P.ARMS: self.assertEqual(len(current["prefix"]["raw"][arm]), 7)
            self.assertEqual((root/"retained/CURRENT_WORLD.bin").read_bytes(), b"")
            self.assertFalse(result["all64_capacity_guaranteed"])
            self.assertEqual((F.VG.WORK["hidden_forward_calls"], F.VG.WORK["readout_forward_calls"],
                F.VG.WORK["complete_policy_DPs"]), (1, 4, 4))
            self.assertEqual(self.work["exact_policy_DPs_completed"], 6)

    def test_original_H_mismatch_preserves_build_and_hidden_before_any_head(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaisesRegex(ValueError, "hidden words differ"):
                self.run_measure(root, wrong_hidden=True)
            state = F.J.recover((root/"retained/CURRENT_WORLD.bin").read_bytes(), {})["checkpoint"]
            self.assertEqual(state["stage"], "BATCH_FAILED")
            self.assertIn("original_build_return", state["construction"])
            self.assertIn("hidden", state["construction"])
            self.assertEqual((F.VG.WORK["hidden_forward_calls"], F.VG.WORK["readout_forward_calls"],
                F.VG.WORK["complete_policy_DPs"]), (1, 0, 0))

    def test_changed_whole_cohort_refuses_before_JSON_or_numerical_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            names = ("original_protocol", "graph", "hidden", "numeric_reader", "cohort_archive")
            config = {}; pins = {}
            for name in names:
                raw = b"manufactured:"+name.encode(); path = Path(directory)/name
                path.write_bytes(raw); config[name] = str(path); pins[name] = I.pin(raw)
            Path(config["cohort_archive"]).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "complete bytes"):
                I.authenticate(config, dict(input_pins=pins), self.work, lambda: None)
            self.assertEqual(self.work["input_files_authenticated"], 4)
            self.assertTrue(all(value == 0 for value in F.VG.WORK.values()))


if __name__ == "__main__":
    start = time.monotonic()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(PreflightTests))
    print("CONTROL_RECORDS="+json.dumps(dict(records=RECORDS, tests_run=result.testsRun,
        failures=len(result.failures), errors=len(result.errors), wall_seconds=time.monotonic()-start), sort_keys=True))
    raise SystemExit(0 if result.wasSuccessful() else 1)
