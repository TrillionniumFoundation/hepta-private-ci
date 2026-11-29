import unittest
from owned_native import qualify

class ContractControls(unittest.TestCase):
    def process(self):
        return dict(terminal="SUCCEEDED", child_exit_code=0, child_signal=None,
            child_reaped=True, cleanup_certain=True, process_group_terminated=True,
            scientific_cost_complete=True, scientific_cpu_seconds=2.0, scientific_wall_seconds=3.0)
    def result(self):
        return dict(complete=True, cleanup_certain=True, native_child_launch_attempts=5,
            records=[{} for _ in range(5)], all_pass=False)
    def test_complete_numeric_mismatch_is_kept(self):
        self.assertEqual(qualify(self.process(), self.result()), (True, False))
    def test_outer_old_budget_cannot_substitute(self):
        for key, value in (("scientific_cpu_seconds", 180.01), ("scientific_wall_seconds", 240.01)):
            process = self.process(); process[key] = value
            self.assertEqual(qualify(process, self.result()), (False, False))
    def test_unknown_cost_or_cleanup_never_promotes(self):
        for key, value in (("scientific_cpu_seconds", None), ("scientific_wall_seconds", float("nan")),
                           ("scientific_cost_complete", False), ("cleanup_certain", False)):
            process = self.process(); process[key] = value
            self.assertEqual(qualify(process, self.result()), (False, False))
    def test_partial_result_does_not_qualify(self):
        result = self.result(); result["native_child_launch_attempts"] = 4
        self.assertEqual(qualify(self.process(), result), (False, False))
    def test_five_successful_matches(self):
        result = self.result(); result["all_pass"] = True
        self.assertEqual(qualify(self.process(), result), (True, True))

if __name__ == "__main__":
    unittest.main()
