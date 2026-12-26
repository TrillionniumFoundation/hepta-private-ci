from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from dispatch_journal import Journal
from dispatch_policy import Policy, diagram, validate
from head_profile import Head, Q, sha, shared
from prefix import HERE


def make(margin=0, stop=0, child=0):
    encoder = sha(b"test")
    def head(name, u, w):
        return Head(name, 1, encoder, 1, 2, (w, -w, 0, 0), (0, 0, 0, u), 0).sealed()
    return Policy(head("router", stop, Q), (("one", head("a", child, Q)),
                  ("two", head("b", child, -Q))), "defer", sha(b"in"), sha(b"out"), margin)


def item(p, n=Q, key="request"):
    return key, shared(1, p.router.encoder, p.cells, (n,), (n,))


def crash(path, mode):
    import os
    p = make()
    book = Journal(path, p, diagram(p))
    row = item(p)
    if mode == "pending":
        book.writer.execute("BEGIN")
        book.writer.execute("INSERT INTO route VALUES (?,?,?,NULL)",
                            (book.request(row[0]), book.graph_key, b"uncommitted"))
    else:
        book.stage([row])
        if mode == "completed":
            book.complete([row])
    os._exit(38)


class Durable(unittest.TestCase):
    def test_process_exit(self):
        for mode in ("pending", "chosen", "completed"):
            with self.subTest(mode=mode), TemporaryDirectory() as tmp:
                path = str(Path(tmp)/"log")
                result = subprocess.run([sys.executable, "-B", "-c",
                    "import sys,test_dispatch_journal as test; test.crash(*sys.argv[1:])",
                    path, mode], cwd=HERE, check=False)
                self.assertEqual(result.returncode, 38)
                p = make()
                with Journal(path, p, diagram(p)) as book:
                    row = book.read(book.request("request"))
                    if mode == "pending":
                        self.assertIsNone(row)
                        with self.assertRaises(ValueError):
                            book.complete([item(p)])
                        book.stage([item(p)])
                    else:
                        self.assertEqual(row[2] is None, mode == "chosen")
                    result = book.complete([item(p)])
                    self.assertEqual(result[0][-2:], (0, "one"))
                    self.assertEqual(result, book.complete([item(p)]))

    def test_rollback_and_visibility(self):
        p = make()
        with TemporaryDirectory() as tmp, Journal(Path(tmp)/"x", p, diagram(p)) as j:
            with self.assertRaises(ValueError):
                j.stage([item(p), item(p, -Q)])
            self.assertIsNone(j.read(j.request("request")))
            j.writer.execute("BEGIN")
            j.writer.execute("INSERT INTO route VALUES (?,?,?,NULL)",
                             (j.request("request"), j.graph_key, b"uncommitted"))
            with self.assertRaises(ValueError):
                j.selected(*item(p))
            j.writer.rollback()
            j.stage([item(p)])
            with self.assertRaises(ValueError):
                j.stage([item(p, key="new"), item(p, -Q)])
            self.assertIsNone(j.read(j.request("new")))
            for altered in (item(p, -Q), item(p, key="other"),
                            ("request", replace(item(p)[1], cells=p.cells[::-1]))):
                with self.assertRaises(ValueError):
                    j.complete([altered])
            self.assertIsNone(j.read(j.request("request"))[2])

    def test_ties_cutoffs_and_abstention(self):
        cases = [(make(), 0, "one", 0), (make(1), 0, "defer", None),
                 (make(2*Q), Q, "one", 0), (make(stop=1), Q, "defer", None),
                 (make(child=1), Q, "one", None), (make(), -Q, "two", 0)]
        for p, n, edge, output in cases:
            with TemporaryDirectory() as tmp, Journal(Path(tmp)/"x", p, diagram(p)) as j:
                j.stage([item(p, n)])
                self.assertEqual(j.complete([item(p, n)])[0][-2:], (output, edge))

    def test_no_alternate_graph(self):
        p = make()
        graph = diagram(p)
        self.assertEqual(len(graph["edges"]), 7)
        for mutate in (lambda g: g["capability_set"].append("unused"),
                       lambda g: g["edges"].reverse(),
                       lambda g: g["nodes"][0].update(role="effect"),
                       lambda g: g["edges"][0].update(to_port="other"),
                       lambda g: g.update(max_activations=4)):
            changed = deepcopy(graph)
            mutate(changed)
            with self.assertRaises(ValueError):
                validate(p, changed)
        for alternate in (replace(p, margin=1), replace(p, edges=p.edges[::-1]),
                          replace(p, output_schema=sha(b"new"))):
            self.assertNotEqual(p.key, alternate.key)
            with self.assertRaises(ValueError):
                validate(alternate, graph)
        with self.assertRaises(ValueError):
            replace(p, defer="one")
        with self.assertRaises(ValueError):
            replace(p, edges=p.edges*2)
        with self.assertRaises(ValueError):
            diagram(replace(p, defer="emit-0"))


if __name__ == "__main__":
    unittest.main()
