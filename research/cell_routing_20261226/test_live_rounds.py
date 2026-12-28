"""Public cached reference only. These tests do not count as live GPU work."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from live_round_check import check
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from live_rounds import Student, finalize, commit, counts, name, read, resume, SCHEMA
from massive_cached_check import PIN
from massive_online import fixed, shadow
from massive_data import ROOT, checked


def synthetic(student, order):
    pos = student.pos
    j, b = divmod(pos, len(student.groups))
    key = "sqm"[j]
    rows = student.groups[b]
    events = []
    for i in order:
        a = int(student.bank[key].choices[i,1])
        events.append([i,int(student.task.owner[a]),a])
    return dict(schema=SCHEMA,source=key,position=pos,parent=student.head,rows=list(rows),
                predictions=shadow(student.state,rows),calls=counts(student.task,events),
                observation_ns=1,peak=4,events=events)


class Restart(unittest.TestCase):
    def setUp(self):
        self.st = Student(*fixed(ROOT,True))
        self.log = checked(ROOT/"massive_cached.json",PIN)

    def test_cached_order(self):
        s = self.st
        with TemporaryDirectory() as d:
            root = Path(d)
            for part in self.log["results"]:
                for at in range(0,len(part["order"]),4):
                    record = synthetic(s,part["order"][at:at+4])
                    path = name(root,s.pos)
                    s.apply(record)
                    commit(path,record)
                    if s.pos in (1,43,178,301,351,534):
                        (root/".part-unpublished").write_bytes(b"uncommitted")
                        cold = resume(root)
                        self.assertEqual((cold.head,cold.summary),(s.head,s.summary))
                        s = cold
            report = s.finish()
            self.assertFalse((root/"complete.json").exists())
            with redirect_stdout(StringIO()):
                finalize(root)
            expected = (root/"complete.json").read_bytes()
            with redirect_stdout(StringIO()):
                finalize(root)
            self.assertEqual((root/"complete.json").read_bytes(),expected)
            self.assertEqual(len(report["results"]),3)
            self.assertEqual(len(check(root)["sources"]),3)
            path = name(root,531)
            with path.open("ab") as file:
                file.write(b" ")
            with self.assertRaises(ValueError):
                check(root)
            self.assertEqual(self.log["states"],report["states"])
            for actual,expected in zip(report["results"],self.log["results"],strict=True):
                for key in ("source","peak","events","status","edits","order","hits"):
                    self.assertEqual(actual[key],expected[key])
            self.assertEqual([e[:2] for e in report["revoked"]],[e[:2] for e in self.log["revoked"]])

    def test_order_and_binding(self):
        r = synthetic(self.st,self.st.groups[0])
        for k,v in [("schema","other"),("parent","x"),("source","q"),("position",True),
                    ("peak",3),("calls",[0,0,0]),("observation_ns",0),("predictions",[])]:
            bad = dict(r)
            bad[k] = v
            with self.assertRaises(ValueError):
                self.st.apply(bad)
        for idx in (0,1,2):
            bad = deepcopy(r)
            bad["events"][1][idx]+=1
            with self.assertRaises(ValueError):
                self.st.apply(bad)
        self.assertEqual(self.st.pos,0)
        self.assertFalse(self.st.state.active)
        self.st.apply(r)
        with self.assertRaises(ValueError):
            self.st.apply(r)

    def test_gap_and_duplicate(self):
        s = self.st
        with TemporaryDirectory() as d:
            path = name(Path(d),1)
            record = synthetic(s,s.groups[0])
            commit(path,record)
            with self.assertRaises(FileExistsError):
                commit(path,dict(record,peak=2))
            with self.assertRaises(ValueError):
                resume(Path(d))
            path.write_bytes(b" "+path.read_bytes())
            with self.assertRaises(ValueError):
                read(path)

    def test_unfinished(self):
        with self.assertRaises(ValueError):
            self.st.finish()
