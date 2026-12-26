from itertools import product
import unittest
import numpy as np

from transfer import TELE, incident, panels, project, protected


class TestTransfer(unittest.TestCase):
    def test_all_decisions(self):
        p,s,y = np.array(list(product(range(16), range(16), range(17)))).T
        veto, swap = protected(p,s)
        np.testing.assert_array_equal((veto > 0) & (y == 0), (p > 0) & (s > 0) & (y == 0))
        np.testing.assert_array_equal((swap > 0), p > 0)
        np.testing.assert_array_equal((swap == y) & (y == 0), (p == y) & (y == 0))
        np.testing.assert_array_equal((swap == 0) & (y > 0), (p == 0) & (y > 0))

    def test_group(self):
        self.assertEqual(incident("[mms_issue]b|a[PERSONA:1]"),
                         incident("[mms_issue]a|b[PERSONA:2]"))
        with self.assertRaises(ValueError):
            incident("[mms_issue]b|a")

    def test_hidden_tool_and_unsupported(self):
        e = {"messages": [
            {"role": "user", "tool_calls": [{"name":"not_visible"}]},
            {"role": "tool", "requestor": "user"},
            {"role": "assistant"},
            {"role": "user", "content": "data"},
            {"role": "assistant", "tool_calls": [{"name": "not_in_dictionary"}]},
        ]}
        self.assertEqual([a for _,a in project(e)], [len(TELE)])

    def test_workflow_cannot_fit(self):
        with self.assertRaises(ValueError):
            panels(None, workflow=True)
