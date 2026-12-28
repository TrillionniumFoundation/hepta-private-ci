"""Process exits, wrong heads, duplicate use and serial ordering on public data."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import sqlite3
import subprocess
import sys
import unittest


from massive_data import ROOT
from massive_online import fixed
from massive_projection import Projection, advance, genesis
from massive_updates import Local


def push(view,events):
    previous = expected = view.head()
    for x in events:
        expected = advance(expected,x)
    return view.project(previous,events,expected)


def sample(base):
    return [("enable",1,True,True),
            ("observed",1,1,7,int(base.owner[3]),3,True,True)]


def crash(folder,mode):
    _,_,base = fixed(ROOT, True)
    view = Projection(folder,base)
    before = view.head()
    if mode == "during":
        # Exit after SQLite changed the SQL rows but before updating/committing the cursor.
        apply = view._apply
        def stop(order,event):
            apply(order,event)
            os._exit(73)
        view._apply = stop
    push(view,[("withdraw",1,1)])
    if view.head() != before:
        os._exit(74)
    raise RuntimeError("withdrawal not committed")


class Recovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _,_,cls.base = fixed(ROOT,True)
        cls.events = sample(cls.base)

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.view = Projection(self.folder,self.base,create=True)
        self.addCleanup(self.view.close)
        self.first = push(self.view,self.events)

    def test_restart_withdraw_regrant(self):
        self.view.close()
        v = Projection(self.folder,self.base)
        self.addCleanup(v.close)
        self.assertEqual(v.inspect(self.first)[:2],(1,1))
        v.predict_once(self.first,10,7)
        stale = self.first
        after = push(v,[("withdraw",1,1),("enable",1,True,False)])
        with self.assertRaisesRegex(ValueError,"stale view"):
            v.predict_once(stale,11,7)
        with self.assertRaisesRegex(ValueError,"stale epoch"):
            push(v,[self.events[1]])
        with self.assertRaisesRegex(ValueError,"no learned leaf"):
            v.predict_once(after,11,7)
        self.assertEqual(v.inspect(after),(0,0,0.,1))
        action = self.events[1]
        current = push(v,[("observed",1,4,*action[3:])])
        self.assertIn(v.predict_once(current,11,7),range(60))
        with self.assertRaises(sqlite3.IntegrityError):
            v.predict_once(current,10,7)

    def test_batch_rolls_back(self):
        old = self.view.inspect(self.first)
        cases = [
            [("withdraw",1,1),("enable",2,False,False)],
            [("enable",2,True,True),("observed",2,3,7,int(self.base.owner[0]),0,True,True)],
            [("observed",1,1,8,int(self.base.owner[0]),0,False,True)],
            [("withdraw",True,1)],
            [("observed",1,1,8,int(self.base.owner[0]),0,1,False)],
        ]
        for chunk in cases:
            with self.assertRaises(ValueError):
                push(self.view,chunk)
            self.assertEqual(self.view.inspect(self.first),old)
        with self.assertRaises(sqlite3.IntegrityError):
            push(self.view,[self.events[1]])
        with self.assertRaisesRegex(ValueError,"owner head"):
            self.view.project(self.first,[("withdraw",1,1)],replace(self.first,version=3))
        self.assertEqual(self.view.inspect(self.first),old)
        with self.assertRaisesRegex(ValueError,"parent"):
            self.view.project(genesis(self.base),self.events,self.first)

    def test_exit_before_and_after_commit(self):
        last = advance(self.first,("withdraw",1,1))
        self.view.close()
        for mode,code,target,counts in [("during",73,self.first,(1,1)),("after",74,last,(0,0))]:
            run = subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),
                                  "exit-test",str(self.folder),mode],check=False,timeout=45)
            self.assertEqual(run.returncode,code)
            view = Projection(self.folder,self.base)
            try:
                self.assertEqual(view.head(),target)
                self.assertEqual(view.inspect(target)[:2],counts)
                if mode=="after":
                    with self.assertRaisesRegex(ValueError,"stale view"):
                        view.predict_once(self.first,100,7)
            finally:
                view.close()

    def test_exactly_one_local_consumer(self):
        def use(_):
            v = Projection(self.folder,self.base)
            try:
                return v.predict_once(self.first,11,7)
            except sqlite3.IntegrityError:
                return None
            finally:
                v.close()
        with ThreadPoolExecutor(max_workers=6) as pool:
            outputs = list(pool.map(use,range(12)))
        self.assertEqual(sum(v is not None for v in outputs),1)
        self.assertEqual(self.view.inspect(self.first)[3],1)

    def test_feature_binding(self):
        old = self.base
        x = old.x.copy()
        x[0,0] += 1
        other = Local(x,old.owner,old.leaf.fit.base,old.leaf.fit.ridge)
        with self.assertRaisesRegex(ValueError,"other model"):
            Projection(self.folder,other)
        with self.assertRaises(FileExistsError):
            Projection(self.folder,old,create=True)
        with TemporaryDirectory() as t:
            with self.assertRaises(sqlite3.OperationalError):
                Projection(t,old)

    def test_partial_approval(self):
        def event(who,epoch,row):
            return ("observed",who,epoch,row,int(self.base.owner[1]),1,True,False)
        current = push(self.view,[event(1,1,8),("enable",2,True,False),event(2,4,9)])
        self.assertEqual(self.view.inspect(current)[:2],(2,1))
        self.assertEqual(self.view.db.execute("SELECT service,intent FROM seen WHERE who=2").fetchall(),
                         [(None,None)])

    def test_reopened_consumers_are_serialized_with_withdrawal(self):
        def race(i):
            v = Projection(self.folder,self.base)
            try:
                if i==4:
                    return push(v,[("withdraw",1,1)]).version
                try:
                    v.predict_once(self.first,i,7)
                    return "used"
                except ValueError as e:
                    if str(e)!="stale view":
                        raise
                    return "stale"
            finally:
                v.close()
        with ThreadPoolExecutor(max_workers=5) as pool:
            result = list(pool.map(race,range(14)))
        self.assertEqual(result[4],3)
        self.assertEqual(self.view.inspect(self.view.head()),(0,0,0.,result.count("used")))
        self.assertEqual(self.view.db.execute("SELECT count(*) FROM used WHERE at_version!=2").fetchone(),(0,))
        with self.assertRaisesRegex(ValueError,"stale view"):
            self.view.predict_once(self.first,18,7)


if __name__=="__main__":
    if sys.argv[1:2]==["exit-test"]:
        crash(*sys.argv[2:])
    else:
        unittest.main()
