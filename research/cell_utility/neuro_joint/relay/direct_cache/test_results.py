from hashlib import sha256
from unittest import TestCase

from .report import HERE,read
from .replay import FIELDS,MODES,STAGES
from .wire import DOWN,LIMITS,LOSSES,POLICIES,UP


class Archive(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read("results.json")

    def test_binding(self):
        data = self.data
        self.assertEqual(data["source"],read("source.json"))
        for key,v in data["source"]["code"].items():
            self.assertEqual(sha256((HERE/key).read_bytes()).hexdigest(),v)
        for key,values in (("fields",FIELDS),("stages",STAGES),("losses",LOSSES),
                           ("modes",MODES),("policies",POLICIES)):
            self.assertEqual(data[key],list(values))
        self.assertEqual(len(data["panels"]),12)

    def check_wave(self,seq,mode,policy,loss,wave,control,charge):
        self.assertEqual(len(wave),2)
        self.assertEqual(charge,840+sum(v[-1] for v in wave))
        for d,stage in enumerate(wave):
            self.assertEqual(len(stage),len(FIELDS))
            base,eligible,used,lost,request,reply,longest,peak,total = stage
            possible = policy not in ("raw","absolute") and seq>1 and (mode=="fixed" or d==DOWN)
            self.assertEqual(eligible,7 if possible else 0)
            self.assertTrue(0<=lost<=used<=eligible)
            self.assertTrue(7*longest>=base>0)
            self.assertTrue(7*peak>=total>=peak>=longest)
            self.assertEqual(total,base+request+reply)
            self.assertEqual(request,lost*21)
            self.assertTrue(lost*57<=reply<=lost*162)
            if policy in LIMITS:
                self.assertLessEqual(base+used*LIMITS[policy],control[d][0])
            if not lost:
                self.assertEqual(longest,peak)
            if seq not in (2,4) or loss=="normal":
                self.assertEqual(lost,0)
            elif d==UP:
                self.assertEqual(lost,used)
            else:
                self.assertLessEqual(lost,2)
            if d==DOWN and policy=="raw":
                self.assertEqual(base,7*164)
            if d==DOWN and policy!="raw":
                self.assertLessEqual(base,7*162)

    def check_paths(self,entry,old,mode):
        self.assertEqual(entry["digest"],old["digest"])
        paths = entry["paths"]
        self.assertEqual(set(paths),set(LOSSES))
        for policy in (*LIMITS,"absolute","raw"):
            self.assertEqual([a[:3] for wave in paths["loss"][policy]["waves"] for a in wave],
                             [a[:3] for wave in paths["normal"][policy]["waves"] for a in wave])
        for loss,cases in paths.items():
            self.assertEqual(set(cases),set(POLICIES))
            self.assertEqual(cases["raw"]["fees"],[v[3] for v in old["ledger"]])
            if mode!="fixed" or loss=="normal":
                self.assertEqual(cases["one"],cases["adaptive"])
            for p,v in cases.items():
                self.assertEqual(len(v["fees"]),4)
                spent = 0
                balances = []
                waves = zip(v["waves"],cases["absolute"]["waves"],v["fees"],old["ledger"],strict=True)
                for t,(wave,absolute,charge,original) in enumerate(waves,1):
                    self.check_wave(t,mode,p,loss,wave,absolute,charge)
                    if loss=="normal" or p in ("raw","absolute"):
                        self.assertLessEqual(charge,original[3])
                    if p=="absolute":
                        self.assertLessEqual(charge+21,original[3])
                    spent += charge
                    balances.append(sum(k[2] for k in old["ledger"][:t])-spent)
                first = next((i for i,vv in enumerate(balances,1) if vv<0),0)
                self.assertEqual(v["stop"],[first,balances[first-1] if first else min(balances)])

    def test_accounting(self):
        old = read("../direct_bitstar/results.json")["panels"]
        self.assertEqual(set(self.data["panels"]),set(old))
        for key,group in self.data["panels"].items():
            self.assertEqual(len(group),8)
            for slot,entries in enumerate(group):
                self.assertEqual(set(entries),set(MODES))
                for mode,entry in entries.items():
                    self.check_paths(entry,old[key][slot][mode],mode)

    def test_timing(self):
        for file in ("timing.json","timing_repeat.json"):
            clock = read(file)
            self.assertEqual(set(clock["panels"]),set(self.data["panels"]))
            for group in clock["panels"].values():
                self.assertEqual(len(group["roots"]),8)
                for by_mode in group["roots"]:
                    self.assertEqual(set(by_mode),set(MODES))
                    for paths in by_mode.values():
                        self.assertEqual(set(paths),set(LOSSES))
                        for choices in paths.values():
                            self.assertEqual(set(choices),set(POLICIES))
                            for waves in choices.values():
                                self.assertEqual(len(waves),4)
                                for w in waves:
                                    self.assertEqual(len(w),3)
                                    for wall,cpu in w:
                                        self.assertTrue(wall>0 and cpu>0)
