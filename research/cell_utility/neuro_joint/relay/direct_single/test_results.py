from hashlib import sha256
from unittest import TestCase

from .replay import METHODS,MODES,REPEATS,STAGES
from .report import HERE,read


class Archive(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read("results.json")

    def test_binding(self):
        self.assertEqual(self.data["source"],read("source.json"))
        for key,v in self.data["source"]["code"].items():
            self.assertEqual(sha256((HERE/key).read_bytes()).hexdigest(),v)
        self.assertEqual(self.data["repeats"],REPEATS)
        for key,v in (("stages",STAGES),("modes",MODES),("methods",METHODS)):
            self.assertEqual(self.data[key],list(v))
        self.assertEqual(len(self.data["panels"]),12)
        checked = self.data["source"]["images"]["tests"]
        self.assertEqual(checked["bits"],list(range(8)))
        self.assertEqual(checked["bytes"],list(range(8)))
        self.assertEqual(checked["modes"],list(range(4)))
        self.assertEqual(len(checked["steps"]),6)
        self.assertEqual(checked["ties"],32)
        self.assertEqual(checked["illegal"],31)

    def test_traffic(self):
        self.assertEqual(self.data["panels"],read("../direct_absolute/results.json")["panels"])
        star = read("../direct_bitstar/results.json")["panels"]
        ref = read("../direct_cache/results.json")["panels"]
        for key,group in self.data["panels"].items():
            self.assertEqual(len(group),8)
            for first,modes in enumerate(group):
                self.assertEqual(set(modes),set(MODES))
                for mode,path in modes.items():
                    earlier = star[key][first][mode]
                    self.assertEqual(path["digest"],earlier["digest"])
                    self.assertEqual(len(path["waves"]),4)
                    previous = ref[key][first][mode]["paths"]["normal"]
                    total = 0
                    for seq,wave in enumerate(path["waves"]):
                        root,_,credit,fee,balance,_,_ = earlier["ledger"][seq]
                        self.assertEqual(wave["root"],root)
                        f = wave["fees"]
                        self.assertEqual(set(f),{"raw","absolute"})
                        self.assertEqual(sum(map(sum,f["raw"]))+840,fee)
                        for policy,(up,down) in f.items():
                            self.assertEqual(len(up),7)
                            self.assertEqual(len(down),7)
                            self.assertEqual(len(set(down)),1)
                            prior = previous[policy]["waves"][seq]
                            for sizes,stage in zip((up,down),prior,strict=True):
                                self.assertEqual(sum(sizes),stage[-1])
                                self.assertEqual(max(sizes),stage[6])
                                self.assertEqual(min(sizes)>20,True)
                        for d,(old,new) in enumerate(zip(f["raw"],f["absolute"],strict=True)):
                            for a,b in zip(old,new,strict=True):
                                self.assertLessEqual(b+d+1,a)
                        total += credit-sum(map(sum,f["absolute"]))-840
                        self.assertGreaterEqual(total,balance+21*(seq+1))

    def test_clock(self):
        for file in ("timing.json","timing_repeat.json"):
            clock = read(file)
            self.assertTrue(min(clock["build"]["table"])>0)
            if "raw_sha256" in clock:
                self.assertEqual(clock["keys"],list(self.data["panels"]))
                self.assertEqual(set(clock["metrics"]),set(MODES))
                self.assertEqual(len(bytes.fromhex(clock["raw_sha256"])),32)
                for mode in clock["metrics"].values():
                    self.assertEqual(set(mode),set(METHODS))
                    for axes in mode.values():
                        self.assertEqual(len(axes),2)
                        for rows in axes:
                            self.assertEqual(len(rows),96)
                            for row in rows:
                                self.assertEqual(len(row),len(clock["fields"]))
                                self.assertTrue(min(row)>0)
                continue
            self.assertEqual(set(clock["panels"]),set(self.data["panels"]))
            for group in clock["panels"].values():
                self.assertEqual(len(group["roots"]),8)
                for entry in group["roots"]:
                    self.assertEqual(set(entry),set(MODES))
                    for path in entry.values():
                        self.assertEqual(len(path),4)
                        for wave in path:
                            self.assertEqual(set(wave["trials"]),set(METHODS))
                            for trials in wave["trials"].values():
                                self.assertEqual(len(trials),REPEATS)
                                for trial in trials:
                                    self.assertEqual(len(trial),2)
                                    for d in trial:
                                        self.assertEqual(len(d),2*len(STAGES))
                                        self.assertTrue(all(v>0 for v in d))
