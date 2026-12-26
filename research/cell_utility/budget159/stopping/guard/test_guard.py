from pathlib import Path
from struct import pack
from unittest import TestCase

from .native import expected,packet,MARK,WORK
from ...reproduce import read

HERE = Path(__file__).parent


class RoundTrip(TestCase):
    def test_exact_radius(self):
        old = pack("<4d",0.,-0.,.25,-0.)
        new = pack("<4d",-.125,0.,.25,-0.)
        raw = packet(old,new,.125)
        r = expected((raw,old,old,WORK,MARK))
        self.assertEqual((r[0],r[3],r[5]),(0,new,pack("<Q",1)))
        reverse = packet(new,old,.125)
        self.assertEqual(expected((reverse,new,new,WORK,MARK))[3],old)
        self.assertEqual(expected((raw,old,new,WORK,MARK))[0],5)
        self.assertEqual(expected((raw,new,new,WORK,MARK))[0],5)
        self.assertEqual(expected((raw[:-1],new,old,WORK,MARK))[0],3)
        for radius,code in ((.124,6),(-0.,4),(float("inf"),1)):
            r = expected((packet(old,new,radius),old,old,WORK,MARK))
            self.assertEqual((r[0],r[3]),(code,old))

    def test_regression(self):
        initial = read(HERE.parent/"inverse","results.json")
        current = read(HERE,"results.json")
        training = read(HERE.parent,"training.json")
        patch,trial = current["patch"],current["trial"]
        self.assertEqual(patch["digest"],initial["distance"]["digest"])
        self.assertEqual((patch["records"],patch["outside"],patch["rollbacks"]),(1827,1,1826))
        self.assertEqual(current["threshold"]["digest"],initial["inverse"]["digest"])
        self.assertEqual(sum(current["threshold"]["predicates"].values()),1011)
        self.assertEqual((trial["restored_bytes"],trial["changed_words"],trial["different"]),(32,3,10))
        for name,key in (("edited",str(trial["t"])),("restored","0")):
            r = training["archive"][key]
            self.assertEqual(trial[name]["trace"],r["trace"])
            self.assertEqual(trial[name]["metrics"],r["raw"])
        for tag in ("time","time_repeat"):
            timing = read(HERE,tag+".json")
            self.assertEqual(set(timing["timings"]),{"integer","bisect","native"})
            for t in timing["timings"].values():
                self.assertEqual(len(t),6)
                self.assertTrue(all(r["wall_ns"]>0 and r["cpu_ns"]>0 for r in t))
        self.assertEqual(sum(current[k] for k in ("adoptions","backwards","main_cloud_rows","test_queries")),0)
