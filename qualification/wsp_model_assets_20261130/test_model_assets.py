"""Manufactured states with exact public original classes; no private checkpoint."""
import copy
import io
import os
from pathlib import Path
import tempfile
import unittest
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
import math
import model_source
import model_assets as A

PUBLIC_PIN = dict(bytes=5293, sha256="ea507144a8a10db71fe2692d9845c966a297f8ff6cff0801dc450a226f0faec6")


def fixture(arm="full"):
    raw = Path(os.environ["WSP_PUBLIC_CLASS_EXCERPT"]).read_bytes()
    ns = dict(torch=torch, nn=nn, np=np, F=F, math=math, width=346,
              fused=False, dev=torch.device("cpu"), bank=(
                  (np.arange(12)+.5)*.1, np.arange(12)*.1+.3,
                  1.5-np.arange(12)*.05, {"B": .6}))
    model_source.execute_definitions(raw, PUBLIC_PIN, ns, names=("Mix", "ScaleNet"))
    with torch.random.fork_rng():
        torch.manual_seed(1729)
        model = ns["ScaleNet"](arm)
    state = dict(model.state_dict())
    return ns, state


class Controls(unittest.TestCase):
    def test_original_strict_function_ast_segment_excludes_only_final_lf(self):
        raw = Path("STRICT_FUNCTION_EXCERPT.py").read_bytes()
        full = dict(bytes=1668, sha256="2921ccda22644e4ee551de76b450d471aed5e1c253ead6ea559df6dceb20f39f")
        namespace = {}
        receipt = model_source.execute_definitions(raw, full, namespace,
            names=("strict_same_wall_option",))
        self.assertEqual(receipt["definitions"][0]["definition_segment"], A.STRICT)
        self.assertEqual(set(namespace), {"__builtins__", "strict_same_wall_option"})
        self.assertFalse(receipt["original_top_level_executed"])
        self.assertNotIn("report", namespace)
        self.assertNotIn("fin", namespace)

    def test_whole30_tensor_torch_state_load_and_constructor_restore_rng(self):
        for arm in ("full", "noprice"):
            ns, state = fixture(arm)
            stream = io.BytesIO()
            torch.save(dict(binding=A.BINDING, selected_step=A.SELECTED_STEPS[arm], model=state), stream)
            raw = stream.getvalue()
            work = {}
            loaded, pins = A.load_state(raw, model_source.pin(raw), arm, torch, work, lambda: None)
            self.assertEqual(len(pins), 30)
            self.assertEqual(sum(x["bytes"] for x in pins.values())//4, 1047612)
            rng = torch.get_rng_state().clone()
            model = A.construct(ns, loaded, arm, torch, work, lambda: None)
            self.assertTrue(torch.equal(rng, torch.get_rng_state()))
            self.assertTrue(A.compare_all(model, state, torch, work, lambda: None))
            self.assertFalse(model.training)
            self.assertEqual(work["constructor_buffer_word_checks"], 12)
            self.assertEqual(work["strict_state_loads_completed"], 1)
            self.assertEqual(work["checkpoint_loads_completed"], 1)

    def test_original_wrapper_refuses_bare_state_binding_step_and_extra_keys(self):
        _ns, state = fixture()
        good = dict(binding=A.BINDING, selected_step=2638, model=state)
        variants = [state, dict(good, binding=A.BINDING[:-1]+"0"),
                    dict(good, selected_step=2639), dict(good, selected_step=True),
                    dict(good, optimizer=None)]
        for saved in variants:
            stream = io.BytesIO(); torch.save(saved, stream); raw = stream.getvalue()
            work = {}
            with self.assertRaisesRegex(ValueError, "checkpoint wrapper"):
                A.load_state(raw, model_source.pin(raw), "full", torch, work, lambda: None)
            self.assertEqual(work["checkpoint_loads_completed"], 1)
            self.assertNotIn("state_tensors_checked", work)

    def test_changed_immutable_buffer_or_missing_tensor_is_refused(self):
        ns, state = fixture()
        changed = copy.deepcopy(state)
        changed["cells.0.at"][0] += .125
        work = {}
        with self.assertRaisesRegex(ValueError, "immutable buffer"):
            A.construct(ns, changed, "full", torch, work, lambda: None)
        self.assertNotIn("strict_state_loads_attempted", work)
        missing = dict(state)
        missing.pop("head.2.weight")
        with self.assertRaisesRegex(ValueError, "30-tensor"):
            A.validate_state(missing, torch, {}, lambda: None)

    def test_wrong_original_input_refuses_and_bank_directory_restores_on_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"source.py").write_bytes(b"pass\n")
            (root/"model.pt").write_bytes(b"wrong\n")
            work = {}
            with self.assertRaises(ValueError):
                A.prepare(root/"source.py", root/"model.pt", "full", "cpu",
                          root/"bank", work, lambda: None)
            self.assertEqual(work, {})
            old = Path.cwd()
            with self.assertRaisesRegex(RuntimeError, "original failure"):
                with A.exclusive_bank_directory(root/"bank"):
                    self.assertEqual(Path.cwd(), root/"bank")
                    raise RuntimeError("original failure")
            self.assertEqual(Path.cwd(), old)
            with self.assertRaises(FileExistsError):
                with A.exclusive_bank_directory(root/"bank"):
                    self.fail("owned bank must not overwrite")


if __name__ == "__main__":
    torch.set_num_threads(1)
    unittest.main()
