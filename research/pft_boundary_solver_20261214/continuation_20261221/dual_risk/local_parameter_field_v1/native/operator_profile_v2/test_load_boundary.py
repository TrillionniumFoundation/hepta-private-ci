"""Boundary-only mechanism checks; no model weights, corpus or panels."""
import sys
import unittest
from observer import Observer
from load_boundary import LoadBoundary


class BoundaryChecks(unittest.TestCase):
    def test_import_like_nested_work_is_not_profiled(self):
        calls = []
        def nested():
            return sum(range(8))
        def load():
            self.assertIsNone(sys.getprofile())
            for _ in range(1000):
                nested()
            self.assertEqual(observer.events, 0)
            return ("loaded",)
        def work():
            return nested()
        observer = Observer()
        observer.register("nested", nested)
        observer.register("work", work)
        observer.after_load(load, lambda value: calls.append(value))
        boundary = LoadBoundary(load, observer)
        boundary.start()
        try:
            self.assertEqual(load(), ("loaded",))
            self.assertEqual(work(), 28)
        finally:
            if boundary.profile_started:
                observer.stop()
            boundary.close()
        self.assertEqual(calls, [("loaded",)])
        self.assertTrue(boundary.report()["complete"], boundary.report())
        self.assertEqual(boundary.report()["boundary_callbacks"], 2)
        self.assertTrue(observer.report()["complete"], observer.report())
        self.assertEqual(observer.stats["nested"]["calls_started"], 1)
        self.assertEqual(observer.stats["work"]["return_events"], 1)
        self.assertIsNone(sys.getprofile())
        self.assertIsNone(sys.monitoring.get_tool(boundary.tool_id))

    def test_loader_exception_preserves_failure_and_no_activation(self):
        def load():
            raise ValueError("synthetic loader failure")
        observer = Observer()
        observer.after_load(load, lambda value: self.fail("no discovery on unwind"))
        boundary = LoadBoundary(load, observer)
        boundary.start()
        try:
            with self.assertRaisesRegex(ValueError, "synthetic loader failure"):
                load()
        finally:
            boundary.close()
        self.assertEqual(observer.events, 0)
        self.assertFalse(boundary.report()["complete"])
        self.assertEqual(boundary.normal_returns, 0)
        self.assertTrue(boundary.released)
        self.assertIsNone(sys.getprofile())

    def test_discovery_error_keeps_original_return(self):
        returned = object()
        def load():
            return returned
        def discover(value):
            raise ValueError("synthetic discovery failure")
        observer = Observer()
        observer.after_load(load, discover)
        boundary = LoadBoundary(load, observer)
        boundary.start()
        try:
            self.assertIs(load(), returned)
        finally:
            boundary.close()
        self.assertFalse(boundary.report()["complete"])
        self.assertIn("synthetic discovery failure", boundary.errors[0])
        self.assertFalse(boundary.profile_started)
        self.assertIsNone(sys.getprofile())

    def test_existing_monitoring_slots_are_not_replaced(self):
        monitor = sys.monitoring
        acquired = []
        try:
            for tool in (3, 4):
                if monitor.get_tool(tool) is not None:
                    self.fail("test requires free non-reserved slots")
                monitor.use_tool_id(tool, "synthetic-existing-owner")
                acquired.append(tool)
            def load():
                return None
            with self.assertRaisesRegex(RuntimeError, "no unowned"):
                LoadBoundary(load, Observer()).start()
            self.assertEqual([monitor.get_tool(i) for i in acquired],
                             ["synthetic-existing-owner"] * 2)
        finally:
            for tool in acquired:
                monitor.free_tool_id(tool)

    def test_post_activation_limit_remains_a_failure(self):
        def load():
            return ("loaded",)
        observer = Observer(max_events=2)
        observer.after_load(load, lambda value: None)
        boundary = LoadBoundary(load, observer)
        boundary.start()
        try:
            result = load()
            value = sum(range(5))
        finally:
            if boundary.profile_started:
                observer.stop()
            boundary.close()
        self.assertEqual(result, ("loaded",))
        self.assertEqual(value, 10)
        self.assertTrue(boundary.report()["complete"], boundary.report())
        self.assertFalse(observer.report()["complete"])
        self.assertIn("predeclared profile event limit exceeded", observer.errors)
        self.assertIsNone(sys.getprofile())


if __name__ == "__main__":
    unittest.main()

