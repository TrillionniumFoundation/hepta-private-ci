"""Small observer mechanics checks; no model, source mutation or scientific data."""
import sys
import unittest
from observer import Observer


class Item:
    def action(self, fail=False):
        value = [1, 2].copy()
        if fail:
            value.index(9)
        return len(value)


class ObserverChecks(unittest.TestCase):
    def test_owner_c_calls_and_failure_semantics(self):
        selected, other = Item(), Item()
        observer = Observer()
        observer.register("selected", Item.action, selected)
        observer.register_c(Item.action, lambda f: "list_"+f.__name__
                            if getattr(f, "__name__", "") in ("copy", "index") else None)
        observer.start()
        try:
            self.assertEqual(selected.action(), 2)
            self.assertEqual(other.action(), 2)
            with self.assertRaises(ValueError):
                selected.action(True)
        finally:
            observer.stop()
        report = observer.report()
        self.assertTrue(report["complete"], report)
        self.assertEqual(report["stats"]["selected"]["calls_started"], 2)
        self.assertEqual(report["stats"]["selected"]["return_events"], 2)
        self.assertEqual(report["stats"]["list_copy"]["calls_started"], 3)
        self.assertEqual(report["stats"]["list_index"]["c_exception_events"], 1)
        self.assertTrue(report["python_return_event_does_not_prove_success"])
        self.assertIsNone(sys.getprofile())

    def test_f32_tensor_view_and_array_copy_events(self):
        import numpy as np
        import torch
        tensor = torch.arange(4, dtype=torch.float32)

        def transfer():
            return tensor.numpy().copy()

        def classify(function):
            name, owner = getattr(function, "__name__", ""), getattr(function, "__self__", None)
            if name == "numpy" and isinstance(owner, torch.Tensor) and owner.dtype == torch.float32:
                return "view"
            if name == "copy" and isinstance(owner, np.ndarray) and owner.dtype == np.float32:
                return "copy"
            return None

        observer = Observer()
        observer.register("transfer", transfer)
        observer.register_c(transfer, classify)
        observer.start()
        try:
            result = transfer()
        finally:
            observer.stop()
        report = observer.report()
        self.assertTrue(report["complete"], report)
        self.assertTrue(np.array_equal(result, np.arange(4, dtype=np.float32)))
        self.assertEqual(report["stats"]["view"]["return_events"], 1)
        self.assertEqual(report["stats"]["copy"]["return_events"], 1)

    def test_bounded_event_failure_is_retained(self):
        observer = Observer(max_events=2)
        observer.start()
        try:
            Item().action()
        finally:
            observer.stop()
        report = observer.report()
        self.assertFalse(report["complete"])
        self.assertIn("predeclared profile event limit exceeded", report["errors"])
        self.assertIsNone(sys.getprofile())

    def test_existing_profiler_not_replaced(self):
        existing = lambda frame, event, arg: None
        sys.setprofile(existing)
        try:
            with self.assertRaises(RuntimeError):
                Observer().start()
            self.assertIs(sys.getprofile(), existing)
        finally:
            sys.setprofile(None)


if __name__ == "__main__":
    unittest.main()
