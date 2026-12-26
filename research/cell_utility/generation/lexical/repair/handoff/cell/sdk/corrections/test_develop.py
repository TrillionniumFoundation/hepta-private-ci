import unittest
import zlib

from ..telemetry.corpus import PRIMARY
from .develop import evaluate, switch, synthetic
from .pipe import checked_schema, reader
from .teaching import freeze, lessons, request_mode


class Teaching(unittest.TestCase):
    def test_known_version_and_unknown(self):
        with self.assertRaises(ValueError):
            checked_schema(b"\x01\x00"+zlib.compress(b""))
        self.assertEqual(request_mode("P", 1, 255), "unknown")
        self.assertEqual(request_mode("LP", 1, 0), "unknown")
        self.assertEqual(request_mode("P", 255, 255), "unknown")
        self.assertEqual(request_mode("LP", 1, 1), "LP")

    def test_switch(self):
        rows = synthetic()
        self.assertEqual(len(rows), 36)
        for row in rows:
            if row["rule"] == "count" and row["warm"] == 64:
                self.assertIsNone(row["stable_after"])
            if row["rule"] == "D":
                self.assertLessEqual(row["stable_after"], 3)

    def test_pipe(self):
        data = {k: (((((1, y), (1, 1), (4, 0)), ((1, 2),)), (), (((1, y),),), ()),)*37
                for y, k in enumerate(PRIMARY)}
        roles = {k: 0 for k in PRIMARY}
        frozen = freeze(data, roles)
        for key, obj in frozen.items():
            self.assertEqual(obj["costs"]["LL"]["events"], 185)
            self.assertEqual(obj["costs"]["LAB"]["clipped"], 185)
            self.assertEqual(obj["costs"]["LP"]["remote"], 2)
        self.assertEqual(lessons(data, {**roles, "o4": 6}, "gpt", "LP")["rows"], [])
        with reader([str(i) for i in range(13)]) as pipe:
            out = evaluate("gpt", data, data["gpt"], roles, pipe)
        for mode, item in out["main"].items():
            self.assertEqual(item["wire"]["parts"]["framing"], 74)
            self.assertEqual(item["wire"]["parts"]["payload"], item["payload"])
            self.assertEqual(item["wire"]["warm"], 31+74+item["payload"])
        self.assertEqual(out["main"]["P"]["wire"]["external"], 131)
        self.assertEqual(out["main"]["LP"]["wire"]["external"], 88)
        self.assertEqual(out["main"]["unknown"]["wire"]["external"], 1)
        self.assertEqual(switch("gpt", data, data, roles)["D"]["tail"]["events"], 75)
