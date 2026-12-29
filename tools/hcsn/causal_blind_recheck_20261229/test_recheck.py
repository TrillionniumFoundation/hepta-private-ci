"""Offline, synthetic-only protocol comparisons. Score producer is a separate process."""
from itertools import product
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

import recheck as rc

PRODUCER=rc.HERE.with_name("causal_blind_score_20261229")
PRODUCER_PIN="5d102851e78caaf9f0957319d58697e54a835b447f0ac0cc844c12af1f924f9c"


def fake(table,profile):
    rows=[]
    for i,project in enumerate(table[0],1):
        def event(t,past):
            rid=i*10000+t+(1000 if not past else 0)
            if past:
                start=f"2026-11-25T12:{t//60:02}:{t%60:02}Z"
                update=f"2026-11-25T13:00:{(3*t+i)%13:02}Z"
            else:
                start=f"2026-12-02T02:00:{t:02}Z"
                update=f"2026-12-02T02:00:{t+(2*i+3*t)%8:02}Z"
            ok=profile=="positive" or profile!="negative" and (i*i+t*11+5*int(past))%7>=2
            return dict(created_at=start,updated_at=update,id=rid,head_sha=f"{rid:040x}",
                        conclusion="success" if ok else "failure")
        state="ok"
        n=(i*7-1)%24+1
        if profile=="empty":
            state="unknown" if i%2 else "ineligible"
        if profile in ("positive","negative") and i>1:
            state="ineligible"
        if profile=="sparse":
            if i%3==0:
                state="unknown"
            if i%4==0:
                n=0
        rows.append(dict(order=i,repo=project["repo"],status=state,workflow=100+i if state=="ok" else None,
             history=[event(j,True) for j in range(8+i%19)] if state=="ok" else [],
             targets=[event(j,False) for j in range(n)] if state=="ok" else []))
    return rows


def producer(table,directory,profile):
    rc.commitments(PRODUCER,"SCORE.sha256",PRODUCER_PIN)
    raw=rc.canonical(fake(table,profile))
    source=directory/"FAKE.json"
    source.write_bytes(raw)
    dest=directory/"synthetic_results"
    subprocess.run([sys.executable,"-B",str(PRODUCER/"score.py"),str(source),
                   "--sha256",rc.digest(raw),"--new",str(dest)],
                   cwd=directory,check=True,timeout=120,stdout=subprocess.DEVNULL)
    return raw,dest,rc.digest((dest/"RESULTS.sha256").read_bytes())


class Independent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table=rc.frozen()

    def test_integer(self):
        self.assertEqual(rc.units(0,False),0)
        self.assertEqual(rc.units(1,False),1)
        self.assertEqual(rc.units(0x3f800000,False),rc.UNIT)
        self.assertEqual(rc.units(0x3f000000,False),rc.units(1<<23,True))
        self.assertFalse(rc.alert(rc.units(0x3f000000,False),1))
        self.assertTrue(rc.alert(rc.units(0x3effffff,False),1))
        self.assertFalse(rc.alert(rc.units(0x3f555556,False),5))
        self.assertTrue(rc.alert(rc.units(0x3f555555,False),5))
        with self.assertRaises(ValueError):
            rc.units(0x7fc00000,False)

    def test_paths(self):
        for n in range(11):
            for k in range(n+1):
                exact=sum(sum(v)>=k for v in product([0,1],repeat=n))
                self.assertEqual(exact*(1<<(48-n)),rc.upper_tail(k,n-k))
        adj=rc.corrected(dict(A=10,B=10,C=15,D=1000,E=1001,F=rc.SIGN))
        self.assertEqual(adj,dict(A=60,B=60,C=60,D=3000,E=3000,F=rc.SIGN))

    def test_disclosure_boundary(self):
        rows=fake(self.table,"positive")
        first=rows[0]
        # All histories successful. A failure becomes visible precisely at t=2.
        for j,v in enumerate(first["targets"]):
            v["updated_at"]=f"2026-12-02T02:00:{j+2:02}Z"
        first["targets"][0]["conclusion"]="failure"
        pairs,_=rc.schedule(first,set())
        self.assertEqual(pairs[:4],[(255,0),(255,1),(255,1),(254,1)])
        first["targets"][0]["updated_at"]="2026-12-02T02:00:06Z"
        pairs,_=rc.schedule(first,set())
        self.assertEqual(set(x for x,y in pairs),{255})

    def test_input_rejection(self):
        for mutate in [
            lambda x:x.pop(),
            lambda x:x[0].update(status="ineligible"),
            lambda x:x[1]["targets"][0].update(id=x[0]["history"][0]["id"]),
            lambda x:x[1]["targets"][0].update(head_sha=x[1]["history"][0]["head_sha"]),
            lambda x:x[0]["targets"][0].update(updated_at="2026-12-29T00:00:00Z"),
            lambda x:x[0]["history"].reverse(),
            lambda x:x[0].update(repo=x[1]["repo"]),
            lambda x:x[0]["targets"][0].update(id=True)]:
            case=fake(self.table,"mixed")
            mutate(case)
            with self.assertRaises(ValueError):
                rc.preprocess(case,self.table[0])

    def test_reports(self):
        for profile in ("empty","positive","negative","mixed","sparse"):
            with self.subTest(profile=profile),tempfile.TemporaryDirectory(dir=rc.HERE) as d:
                raw,dest,pin=producer(self.table,Path(d),profile)
                proof=rc.verify(raw,rc.digest(raw),dest,pin,self.table)
                self.assertEqual(proof["cells"],0 if profile=="empty" else 12)
                print("SYNTHETIC",profile,"targets",proof["targets"],"files",len(proof["files"]),
                      "identical bytes",proof["exact_bytes"])

    def test_reject_changed_report(self):
        with tempfile.TemporaryDirectory(dir=rc.HERE) as d:
            raw,dest,pin=producer(self.table,Path(d),"positive")
            summary=dest/"SUMMARY.json"
            original=summary.read_bytes()
            doc=json.loads(original)
            doc["coverage"]["successes"]+=1
            modified=rc.canonical(doc)+b"\n"
            summary.write_bytes(modified)
            with self.assertRaises(ValueError):
                rc.verify(raw,rc.digest(raw),dest,pin,self.table)
            # Changing the accompanying manifest must not mask the disagreement.
            index=dest/"RESULTS.sha256"
            rewritten=index.read_text().replace(rc.digest(original),rc.digest(modified))
            index.write_text(rewritten)
            with self.assertRaisesRegex(ValueError,"mismatched independently"):
                rc.verify(raw,rc.digest(raw),dest,rc.digest(rewritten.encode()),self.table)


if __name__=="__main__":
    unittest.main()
