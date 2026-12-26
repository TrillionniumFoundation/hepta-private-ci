from collections import Counter,defaultdict
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest import TestCase

from prefix import encoded,root
from ..student_teacher_suffix.test_delta import synthetic
from ..student_teacher_withdraw.test_cell import enroll,play
from . import transport as io
from .rolling import d


class Dynamic(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)/"records"
        self.tally = defaultdict(Counter)

    def pipe(self,role,*slot):
        child = io.Pipe(self.tally,role,self.path,*slot)
        self.addCleanup(child.close)
        return lambda *payload:child.exchange("sample",list(payload))

    def test_device(self):
        trace = [io.pack(f) for f in synthetic(15)]
        io.write_fixture(self.path,[["gpt",0,0,True,trace]])
        local,ticket = enroll()
        play(local,ticket,frames=lambda:synthetic(15))
        packet, = local.seal(ticket)
        states = sorted(k for k,_ in packet.states if "." in k)
        call = self.pipe("device",0)
        self.assertEqual(call("enroll",True,True,True,True,False),["denied"])
        self.assertEqual(call("enroll",*([True]*5))[0],"enrolled")
        self.assertEqual(call("enroll",*([True]*5)),["denied"])
        common = d.q.universal()[0]
        before = tuple((k,(0,0,0,0)) for k in states)
        self.assertEqual(call("open",1,before[1:]),["denied"])
        status,version,epoch,entries = call("open",1,before)
        self.assertEqual((status,entries),("opened",[]))
        rng = Random(144)
        answer = {}
        for new_epoch in (3,4,6,9,11,15,16):
            after = d.q.index(tuple((k,tuple(rng.randrange(10) for _ in range(4))) for k in states),common)
            header = [0,version,epoch,new_epoch]
            import json
            payload = json.loads(d.message(header,before,after))
            call("availability",False)
            self.assertEqual(call("edit",payload),["offline"])
            call("availability",True)
            bad = [[0,version,epoch+1,new_epoch],payload[1]]
            self.assertEqual(call("edit",bad),["denied"])
            status,result = call("edit",payload)
            self.assertEqual(status,"updated")
            answer = d.apply(answer,encoded(result),header)
            self.assertEqual(answer,local.answer(ticket,after))
            self.assertEqual(call("audit")[1]["digest"],root(d.pack(answer)))
            self.assertEqual(call("edit",payload),["denied"])
            before,epoch = after,new_epoch
        call("availability",False)
        self.assertEqual(call("revoke"),["closed"])
        self.assertEqual(call("audit"),["denied"])
        self.assertEqual(call("enroll",*([True]*5)),["denied"])

    def test_consumer(self):
        io.write_fixture(self.path,[[io.pack(f) for f in synthetic(3)]])
        call = self.pipe("consumer")
        self.assertEqual(call("approve",False),["denied"])
        self.assertEqual(call("approve",True),["approved"])
        self.assertEqual(call("pause",2),["denied"])
        self.assertEqual(call("pause",1),["paused",1])
        self.assertEqual(call("predict",1),["denied"])
        models = {str(k):{"1001":"first"} for k in range(1,8)}
        fit = dict(groups=0,accepted={})
        self.assertEqual(call("publish",1,models,fit)[0],"active")
        self.assertEqual(call("publish",1,models,fit),["denied"])
        score = call("predict",1)[2]
        self.assertEqual((score["totals"]["turns"],score["totals"]["extra"]),(3,2))
        self.assertEqual(call("pause",2),["paused",2])
        self.assertEqual(call("predict",1),["denied"])
        self.assertEqual(call("predict",2),["denied"])
        self.assertEqual(call("publish",1,models,fit),["denied"])
        self.assertEqual(call("revoke"),["closed"])
        self.assertEqual(call("approve",True),["denied"])
