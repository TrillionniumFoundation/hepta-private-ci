from hashlib import sha256
import json
from unittest import TestCase

from .lock import HERE
from .replay import FIELDS,MODES,STAGES
from .wire import LOSSES,POLICIES


def read(path):
    return json.loads((HERE/path).read_text())


class Archive(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read("results.json")

    def test_binding(self):
        self.assertEqual(self.data["source"],read("source.json"))
        for p,v in self.data["source"]["code"].items():
            self.assertEqual(sha256((HERE/p).read_bytes()).hexdigest(),v)
        for k,values in (("modes",MODES),("losses",LOSSES),("stages",STAGES),
                         ("fields",FIELDS),("policies",POLICIES)):
            self.assertEqual(self.data[k],list(values))
        self.assertEqual(len(self.data["panels"]),12)

    def check_wave(self,v,seq,policy,loss,full,difference):
        upload,declared,has,tested,n,initial,repairs,request,answer,direction,fixed,total = v
        active = seq in (2,4)
        count = 0 if seq==1 else 5 if loss=="before" and active else 7
        flags = policy in ("held","version")
        self.assertEqual(upload,full[0][-1]+7*int(policy=="version"))
        self.assertEqual(declared,count if flags else 0)
        self.assertEqual(has,int(seq>1 and not (active and loss=="root")))
        self.assertEqual(tested,has*int(policy!="absolute"))
        expected = (count if flags else 7) if tested and difference[2] else 0
        self.assertEqual(n,expected)
        self.assertEqual(repairs,2 if n==7 and active and loss in ("before","after") else 0)
        unit = full[1][-1]//7
        self.assertEqual(full[1][-1],7*unit)
        self.assertEqual(difference[0]%7,0)
        self.assertEqual(initial,(7-n)*unit+n*difference[0]//7)
        self.assertEqual(request,repairs*21)
        self.assertEqual(answer,repairs*unit)
        self.assertEqual(direction,initial+request+answer)
        self.assertEqual(fixed,840)
        self.assertEqual(total,direction+fixed+upload)

    def test_paths(self):
        cache = read("../direct_cache/results.json")["panels"]
        raw = read("../direct_bitstar/results.json")["panels"]
        for key,group in self.data["panels"].items():
            self.assertEqual(len(group),8)
            for first,modes in enumerate(group):
                self.assertEqual(set(modes),set(MODES))
                for mode,entry in modes.items():
                    old = cache[key][first][mode]
                    ledger = raw[key][first][mode]["ledger"]
                    self.assertEqual(entry["digest"],old["digest"])
                    self.assertEqual(set(entry["paths"]),set(LOSSES))
                    control = old["paths"]["normal"]
                    for loss,paths in entry["paths"].items():
                        self.assertEqual(set(paths),set(POLICIES))
                        for policy,values in paths.items():
                            balances = []
                            funds = 0
                            self.assertEqual(len(values["waves"]),4)
                            for i,v in enumerate(values["waves"]):
                                a = control["absolute"]["waves"][i]
                                d = control["wide" if policy=="wide" else "one"]["waves"][i][1]
                                self.check_wave(v,i+1,policy,loss,a,d)
                                funds += ledger[i][2]-v[-1]
                                balances.append(funds)
                                if policy=="version":
                                    self.assertEqual(v[-1],paths["held"]["waves"][i][-1]+7)
                                if policy=="held" and loss!="after":
                                    self.assertLessEqual(v[-1],control["absolute"]["fees"][i])
                                    self.assertGreaterEqual(funds,ledger[i][4]+21*(i+1))
                            first_gap = next((i for i,v in enumerate(balances,1) if v<0),0)
                            self.assertEqual(values["stop"],[first_gap,balances[first_gap-1]
                                                            if first_gap else min(balances)])

    def test_timing(self):
        for path in ("timing.json","timing_repeat.json"):
            clock = read(path)
            self.assertEqual(set(clock["panels"]),set(self.data["panels"]))
            for panel in clock["panels"].values():
                self.assertEqual(len(panel["roots"]),8)
                for entry in panel["roots"]:
                    self.assertEqual(set(entry),set(MODES))
                    for mode in entry.values():
                        self.assertEqual(set(mode),set(LOSSES))
                        for loss in mode.values():
                            self.assertEqual(set(loss),set(POLICIES))
                            for path in loss.values():
                                self.assertEqual(len(path),4)
                                for wave in ([path] if "raw_sha256" in clock else path):
                                    self.assertEqual(len(wave),len(STAGES))
                                    self.assertTrue(all(cpu>0 and wall>0 for wall,cpu in wave))
