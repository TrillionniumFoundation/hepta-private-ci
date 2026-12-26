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
