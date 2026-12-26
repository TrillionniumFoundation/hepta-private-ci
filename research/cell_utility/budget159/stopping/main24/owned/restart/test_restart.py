from unittest import TestCase

from .run import HERE,EDGE,SUCCESS,DIRECTIONS,read,verify


class RecoveryTests(TestCase):
    def test_coverage(self):
        records = read(HERE,"results.json")
        self.assertEqual(set(records),set(EDGE+SUCCESS))
        original = read(HERE.parents[4]/"recheck","milestone24.json")["rebuilt"]["original"]
        for key,entry in records.items():
            r = entry["terminal"]
            verify(key,r,entry["events"])
            if key in SUCCESS:
                self.assertEqual(r,dict(state="closed",active=0,pending=None,completed=2,restored=original))
            else:
                i = DIRECTIONS.index(r["pending"])
                self.assertEqual((r["active"],r["completed"],r["restored"]),(1,i,None))
            with self.assertRaises(ValueError):
                verify(key,r,entry["events"]+[entry["events"][-1]])

    def test_projection(self):
        records = read(HERE,"results.json")
        for direction in DIRECTIONS:
            before,after = (records[direction+"-"+k] for k in ("call","return"))
            self.assertEqual(before["terminal"],after["terminal"])
            self.assertEqual(before["events"]+[direction+"-return"],after["events"])
        for name in ("time.json","time_repeat.json"):
            measured = read(HERE,name)["case_ns"]
            self.assertEqual(set(measured),set(records))
            self.assertGreater(min(measured.values()),0)
