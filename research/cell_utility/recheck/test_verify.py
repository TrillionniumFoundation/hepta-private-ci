import unittest

from .dialogue import unit,collapse
from .verify import resolve_links


class Records(unittest.TestCase):
    def test_ranges(self):
        self.assertEqual(collapse(["2_00123","1_00003","1_00001","1_00002","1_00005"]),
                         [[1,1,3],[1,5,5],[2,123,123]])
        self.assertNotEqual(unit("train","1_00001"),unit("test","1_00001"))
        for bad in (["1_00001","1_00001"],["row"],["1_1"],["0_00001"]):
            with self.assertRaises(ValueError):
                collapse(bad)

    def test_links(self):
        text = """[tag](../test.md#name) [sub](sub/a%20b)
```python
a[b](bad)
```
[d](https://example.org) [local](#anchor)
"""
        self.assertEqual(resolve_links("dir/x.md",text,{"test.md","dir/sub/a b"}),2)
        with self.assertRaises(ValueError):
            resolve_links("dir/x.md",text,{"dir/sub/a b"})

    def test_indented_code(self):
        doc = ("[real](ok.md)\n\n    x = 1\n    h[t-1](i)\n\n"
               "[b](ok.md)\n\n\ta[b](c)")
        self.assertEqual(resolve_links("a.md",doc,{"ok.md"}),2)
        for doc in ("    a[b](c)\n\n[real](missing.md)",
                    "ordinary line\n    [real](missing.md)",
                    "- list\n    [real](missing.md)"):
            with self.assertRaises(ValueError):
                resolve_links("a.md",doc,set())
