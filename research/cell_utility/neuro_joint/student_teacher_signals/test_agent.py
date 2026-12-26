from random import Random
from unittest import TestCase

from . import agent as a


class Socket:
    def __init__(self,data):
        self.data = data
        self.sent = []

    def send_bytes(self,raw):
        self.sent.append(raw)

    def poll(self,*args):
        return self.data is not None

    def recv_bytes(self,capacity):
        return self.data


def open_member(allow=True):
    packet = a.x.codec.pack(a.r.MODEL,(32,0,0,0,0),0)
    conn = {i:Socket(packet) for i in range(1,a.P)}
    member = a.Member(0,conn)
    enroll = a.ENROLL+bytes([0,int(allow)])+bytes(i//16 for i in a.ALL)+bytes(a.ALL)
    response = member.handle(enroll)
    if a.READY.unpack(response)[0]!=1:
        raise AssertionError
    return member,enroll


def run_to_exchange(member):
    for pos in range(1,a.B+1):
        result = member.handle(a.STEP.pack(a.EVENT,pos,0))
    if result!=a.NEED:
        raise AssertionError


class Status(TestCase):
    def test_lifecycle(self):
        member,enroll = open_member()
        run_to_exchange(member)
        self.assertEqual(member.handle(a.FWD),a.YES)
        self.assertEqual(a.READY.unpack(member.handle(a.REV))[0],33)
        self.assertEqual(member.sent,[47,47])
        self.assertTrue(all(len(s.sent)==2 for s in member.links.values()))
        for pos in range(33,a.N+1):
            result = member.handle(a.STEP.pack(a.EVENT,pos,0))
        self.assertEqual(result,a.DONE)
        output = member.handle(a.READ)
        expected = a.r.simulate(bytes(a.P*a.N),[i//16 for i in a.ALL],list(a.ALL))
        self.assertEqual(list(a.STOPS.unpack_from(output)),[expected["records"][k]["first"][0] for k in a.METHODS])
        self.assertEqual(member.handle(a.CLEAR),a.YES)
        self.assertEqual(member.handle(a.READ),a.NO)
        self.assertEqual(member.handle(enroll),a.NO)
        self.assertIsNone(member.pair)

    def test_denial(self):
        member,_ = open_member(False)
        run_to_exchange(member)
        self.assertEqual(member.handle(a.FWD),a.NO)
        self.assertTrue(all(not s.sent for s in member.links.values()))
        for wrong in (a.FWD,a.REV,a.READ,a.STEP.pack(a.EVENT,2,0),a.STEP.pack(a.EVENT,1,4)):
            member,_ = open_member()
            self.assertEqual(member.handle(wrong),a.NO)
            self.assertIsNone(member.pair)
        member,_ = open_member()
        first = a.STEP.pack(a.EVENT,1,0)
        member.handle(first)
        self.assertEqual(member.handle(first),a.NO)

    def test_damaged(self):
        for damaged in (None,bytes(6),bytes([255])*6):
            member,_ = open_member()
            run_to_exchange(member)
            member.links[9].data = damaged
            self.assertEqual(member.handle(a.FWD),a.NO)
            self.assertIsNone(member.pair)
        member,_ = open_member()
        run_to_exchange(member)
        self.assertEqual(member.handle(a.FWD),a.YES)
        self.assertEqual(member.handle(a.FWD),a.NO)

    def test_unordered(self):
        rng = Random(826)
        users = [j//16 for j in a.ALL]
        order = list(a.ALL)
        rng.shuffle(users)
        rng.shuffle(order)
        events = bytes(rng.choice(a.ALPHABET) for _ in range(a.P*a.N))
        prefix = a.r.project(events)[:,:a.B]
        frames = {j:a.r.packet(prefix[j]) for j in a.ALL}
        tables,_ = a.r.broadcast(prefix,users,order)
        for me in (0,4,19,47):
            pairs = a.neighbors(me,users,order,frames)
            self.assertEqual(pairs,a.neighbors(me,users,order,dict(reversed(frames.items()))))
            self.assertEqual(pairs,tuple(tuple(values[me]) for values in tables.values()))
