"""Purely local functional checks using two small synthetic sources and caller projections."""
import base64
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import file_prefix as fp

DATA = b"alpha\nbeta\ngamma\ndelta\nomega\n"
A = fp.sha(b"example-A")
B = fp.sha(b"example-B")


def plan():
    descriptor = {
        "bytes": len(DATA), "content": fp.sha(DATA),
        "spans": [[0,5], [6,10], [11,16], [17,22], [23,28]],
    }
    return {
        "rule": fp.RULE, "batch": fp.sha(b"local-batch-01"),
        "principal": fp.sha(b"synthetic-school"), "generation": 9,
        "model": fp.sha(b"fixture-model-v1"), "producer": fp.sha(b"fixture-lexical-v1"),
        "files": {A:descriptor.copy(), B:descriptor.copy()},
    }


def event(file_id, n, prev, lexical):
    name = f"local-example-{file_id[:8]}-{n}"
    return {
        "file_id": file_id, "ordinal": n, "previous": prev, "source": DATA,
        "request": {"principal_id":"synthetic-school", "request_id":name,
                    "model":"fixture-model-v1", "worker_generation":9,
                    "payload_digest":fp.sha(name.encode())},
        "lexical": lexical, "producer": plan()["producer"],
    }


def trial():
    """Every action launches one new interpreter with the same plan, never a worker."""
    with tempfile.TemporaryDirectory() as root:
        db = Path(root)/"events.sqlite"
        manifest = plan()
        pin = fp.digest(manifest)
        log = []

        def invoke(op, item, refusal=None):
            cmd = [sys.executable, "-IBO", str(HERE/"file_prefix.py"), "--observe-only",
                   "--journal", str(db), "--plan-sha256", pin, op]
            raw = fp.encode(item)
            before = fp.sha(db.read_bytes()) if db.exists() else None
            completed = subprocess.run(cmd, input=raw, capture_output=True, timeout=20)
            after = fp.sha(db.read_bytes())
            err = completed.stderr.decode().strip()
            same = before == after
            if refusal is None:
                fp.need(completed.returncode == 0 and not err, "child status")
                result = json.loads(completed.stdout)
                fp.need(result is not None and not result.get("authority"), "authority")
                if op == "read":
                    fp.need(same, "read changed database")
            else:
                fp.need(completed.returncode == 1 and not completed.stdout and err == refusal,
                        "expected refusal")
                fp.need(same, "refusal changed database")
                result = None
            log.append({"op":op, "exit":completed.returncode, "reason":err,
                        "input_sha256":fp.sha(raw), "unchanged":same, "receipt":result})
            return result

        def send(key, n, prev, lexical, reason=None):
            item = event(key, n, prev, lexical)
            item["source_b64"] = base64.b64encode(item.pop("source")).decode()
            return invoke("observe",item,reason)

        invoke("create",manifest)
        a0 = send(A,0,fp.initial(pin,A),0)
        send(A,2,a0["head"],1,"gap")
        a1 = send(A,1,a0["head"],0)
        b0 = send(B,0,fp.initial(pin,B),1)
        send(A,2,a0["head"],1,"prefix")
        a2 = send(A,2,a1["head"],1)
        fp.need(a2["shadow"] == 0 and a2["votes"] == [2,1,0], "prefix plurality")
        retry = send(A,1,a0["head"],0)
        fp.need(retry == a1 and log[-1]["unchanged"], "old retry")
        a3 = send(A,3,a2["head"],1)
        a4 = send(A,4,a3["head"],2)
        fp.need([a3["shadow"],a4["shadow"]] == [1,2], "tie rule")
        for old in [a2,b0,a4]:
            read = invoke("read", {"file_id":old["file"],"ordinal":old["ordinal"],
                                   "expected":old["head"]})
            fp.need(read == old, "later read")
        body = db.read_bytes()
        for needle in [DATA,b"synthetic-school",b"local-example-",b"fixture-model-v1"]:
            fp.need(needle not in body, "raw test input persisted")
        return {"launches":len(log),"events":log,"plan":manifest,"stored":6,
                "synthetic":True,"worker_runs":0,"model_calls":0,"authority":False}


class Tests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name)/"local.db"
        self.plan = plan()
        self.pin = fp.digest(self.plan)
        fp.create(self.db,self.plan,self.pin)

    def test_subprocess(self):
        d = trial()
        self.assertEqual(d["launches"],13)
        self.assertEqual([r["reason"] for r in d["events"] if r["exit"]], ["gap","prefix"])

    def test_mandatory_binding(self):
        initial = fp.initial(self.pin,A)
        for key in ["principal_id","worker_generation","model"]:
            x = event(A,0,initial,0)
            x["request"][key] = 10 if key=="worker_generation" else "other"
            self.assertRaises(fp.Refused,fp.observe,self.db,self.pin,**x)
        for key,value in [("source",DATA.upper()), ("producer",fp.sha(b"other")),
                          ("lexical",False), ("ordinal",1), ("previous",fp.initial(self.pin,B))]:
            x = event(A,0,initial,0)
            x[key] = value
            self.assertRaises(fp.Refused,fp.observe,self.db,self.pin,**x)
        x = event(A,0,initial,0)
        alt = dict(self.plan,generation=10)
        self.assertRaises(fp.Refused,fp.observe,self.db,fp.digest(alt),**x)
        first = fp.observe(self.db,self.pin,**x)
        self.assertEqual(first["votes"],[1,0,0])
        self.assertEqual(first["observation"]["piece"],fp.sha(b"alpha"))
        self.assertRaises(fp.Refused,fp.read,self.db,self.pin,A,0,initial)

    def test_identity(self):
        x = event(A,0,fp.initial(self.pin,A),2)
        first = fp.observe(self.db,self.pin,**x)
        for alt in [dict(x,lexical=1),
                    dict(x,request=dict(x["request"],payload_digest=fp.sha(b"other"))),
                    dict(x,ordinal=1,previous=first["head"]),
                    dict(x,file_id=B,previous=fp.initial(self.pin,B))]:
            self.assertRaises(fp.Refused,fp.observe,self.db,self.pin,**alt)
        self.assertEqual(fp.read(self.db,self.pin,A,0,first["head"]),first)
        self.assertRaises(FileExistsError,fp.create,self.db,self.plan,self.pin)

    def test_new_plan(self):
        alt = dict(self.plan,batch=fp.sha(b"next"),generation=10)
        pin = fp.digest(alt)
        second = self.db.with_name("new.db")
        fp.create(second,alt,pin)
        x = event(A,0,fp.initial(pin,A),1)
        x["request"]["worker_generation"] = 10
        first = fp.observe(second,pin,**x)
        self.assertEqual(first["votes"],[0,1,0])
        self.assertRaises(fp.Refused,fp.read,self.db,self.pin,A,0,first["head"])
        self.assertRaises(fp.Refused,fp.read,second,self.pin,A,0,first["head"])

    def test_rule(self):
        for word in itertools.product(range(3),repeat=5):
            prev = None
            for n,x in enumerate(word):
                obs = {"request":fp.sha(bytes([n])), "binding":fp.sha(bytes([x])),
                       "previous":prev["head"] if prev else fp.initial(self.pin,A),
                       "piece":fp.sha(bytes([n,x])), "lexical":x}
                prev = fp.advance(self.pin,A,self.plan["files"][A],n,prev,obs)
                hist = [word[:n+1].count(i) for i in range(3)]
                top = [k for k in range(3) if hist[k]==max(hist)]
                self.assertEqual(prev["shadow"],top[0] if len(top)==1 else x)

    def test_spans(self):
        for spans in [[[0,4],[3,7]], [[5,5]], [[0,len(DATA)+1]], []]:
            alt = plan()
            alt["files"][A]["spans"] = spans
            self.assertRaises(fp.Refused,fp.validate,alt,fp.digest(alt))


if __name__ == "__main__":
    if sys.argv[1:] == ["--transcript"]:
        print(json.dumps(trial(),sort_keys=True,indent=2))
    else:
        unittest.main()
