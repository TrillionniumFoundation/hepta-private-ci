from copy import deepcopy
from struct import pack
from types import SimpleNamespace
from unittest import TestCase

from .run import HERE,CHECK,INSTALL,PINS,WRITER,read,expected,pin,prepare,recover


class OwnedTests(TestCase):
    def test_service(self):
        r = read(HERE,"results.json")
        self.assertEqual(r["installation"],INSTALL)
        q = r["qualification"]
        self.assertEqual((q["source"],q["core"],q["elf"]["sha256"]),PINS[WRITER][1:4])
        self.assertEqual(q["generation"],dict(generation="1",epoch="1"))
        self.assertEqual(q["vm_steps"],[167076,167076])
        s = dict(r["service"])
        buffers = s.pop("buffers")
        self.assertEqual(s,dict(active=0,pending=0,completed=2,closed=True))
        note = read(CHECK,"milestone24.json")["rebuilt"]
        for k,x,y in [("forward","original","candidate"),("inverse","candidate","original")]:
            row = buffers[k]
            self.assertEqual([t["argument"] for t in row],list(range(5)))
            self.assertEqual([t["byte_length"] for t in row],[56,32,32,3168,8])
            self.assertEqual([v["sha256"] for v in row[1:3]],[note[x]["sha256"],note[y]["sha256"]])
            self.assertEqual(row[4]["sha256"],pin(pack("<Q",1))["sha256"])

    def test_actor(self):
        lock = read(HERE.parent,"choices.json")
        r = read(HERE,"results.json")
        self.assertEqual(r["observations"],dict(worlds=2048,changed=702,trace=lock["trace"],
            states={k:lock["tree_counts"][k+"_states"] for k in ("primary","parent")}))
        self.assertEqual((r["production_writes"],r["payments"]),(0,0))
        for suffix in ("","_repeat"):
            t = read(HERE,"time"+suffix+".json")
            self.assertGreater(t["exchange_ns"],sum(t["invoke_ns"].values()))

    def test_evidence(self):
        x,y = pack("<4d",0,0,0,3),pack("<4d",0,.25,0,3)
        truth = expected(prepare(x,y))
        lease = dict(id="l",artifact="a",generation="1")
        row = dict(artifact="a",generation="1",buffers=[],termination_confirmed=True,
                   status="returned",values=[0])
        def get(ref,kind):
            self.assertEqual(kind,"invocation-buffer")
            i = ref["i"]
            return truth[i+1],dict(artifact="a",generation="1",function=WRITER,lease="l",
                                   argument=i,termination_confirmed=True)
        svc = SimpleNamespace(store=SimpleNamespace(get=get))
        for i,b in enumerate(truth[1:]):
            h = pin(b)["sha256"]
            row["buffers"].append(dict(argument=i,artifact=dict(i=i,sha256=h),sha256=h,
                                   byte_length=len(b),kind="readbuf" if i<2 else "mutbuf"))
        self.assertEqual(recover(svc,lease,row,truth,[])[0],y)
        for k,v in [("generation",1),("artifact","b"),("termination_confirmed",False),
                    ("status","unknown"),("values",[False])]:
            with self.assertRaises(ValueError):
                recover(svc,lease,dict(row,**{k:v}),truth,[])
        for k,v in [("argument",3),("sha256","bad"),("kind","readbuf"),("byte_length",24)]:
            edited = deepcopy(row)
            edited["buffers"][2][k] = v
            with self.assertRaises(ValueError):
                recover(svc,lease,edited,truth,[])
