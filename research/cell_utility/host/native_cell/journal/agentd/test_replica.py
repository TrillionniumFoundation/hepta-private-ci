"""Compare paired Agentd semantics, retaining all execution-specific counters."""
from copy import deepcopy
from pathlib import Path
import json
import unittest

HERE = Path(__file__).resolve().parent


def normalized(data):
    data = deepcopy(data)
    for field in ("elapsed_ns", "binary_bytes"):
        if data.pop(field) <= 0:
            raise ValueError(field)
    for name in ("main", "mid_request", "interrupted", "opposite"):
        for field in ("sent", "received", "wall_ns"):
            if data[name]["module"].pop(field) <= 0:
                raise ValueError(field)
    return data


class Replica(unittest.TestCase):
    def test_agreement(self):
        ref = json.loads((HERE/"results.json").read_bytes())
        for mode in ("0022", "0077"):
            out = json.loads((HERE/("replica-" + mode + ".json")).read_bytes())
            self.assertEqual(normalized(ref), normalized(out))


if __name__ == "__main__":
    unittest.main()
