from unittest import TestCase,mock

from host import LEARN,SHADOW
from ..student_teacher_dual.test_session import FRAMES
from . import cell as m

APPROVAL = dict(positions=True,retain=True,aggregate=True,calibrate=True)


def enroll():
    device = m.Device(0)
    return device,device.grant(**APPROVAL)


def play(device,ticket,trial=0,terminal=lambda:True,frames=lambda:FRAMES):
    return device.record(ticket,"gpt",0,trial,frames,terminal,approved=True)


class Controls(TestCase):
    def test_separate(self):
        for k in APPROVAL:
            with self.assertRaises(ValueError):
                m.Device(0).grant(**dict(APPROVAL,**{k:False}))
        device,ticket = enroll()
        for other in (LEARN,SHADOW,m.Permit(ticket.slot),enroll()[1],None):
            with self.assertRaises(PermissionError):
                play(device,other,frames=lambda:self.fail("position read"))
        with self.assertRaises(ValueError):
            device.record(ticket,"gpt",0,1,lambda:self.fail("position read"),lambda:True)

    def test_abort(self):
        device,ticket = enroll()
        with self.assertRaises(ValueError):
            play(device,ticket,frames=lambda:FRAMES[:3])
        with self.assertRaises(ValueError):
            play(device,ticket,frames=lambda:(*FRAMES,None))
        with self.assertRaises(ValueError):
            play(device,ticket,terminal=lambda:None)
        self.assertFalse(device.seen or device.local)
        self.assertEqual(play(device,ticket,terminal=lambda:False),0)
        self.assertFalse(device.local)
        with self.assertRaises(ValueError):
            play(device,ticket,frames=lambda:self.fail("duplicate"))
        self.assertEqual(play(device,ticket,1),2)

    def test_revoked_in_flight(self):
        device,ticket = enroll()
        def stop():
            yield FRAMES[0]
            device.revoke(ticket)
            yield FRAMES[1]
            self.fail("read after withdrawal")
        with self.assertRaises(PermissionError):
            play(device,ticket,frames=stop)
        self.assertFalse(device.seen or device.local)
        device,ticket = enroll()
        play(device,ticket)
        def terminal():
            device.revoke(ticket)
            return True
        with self.assertRaises(PermissionError):
            play(device,ticket,1,terminal)
        self.assertFalse(device.seen or device.local)

    def test_recompute(self):
        device,ticket = enroll()
        play(device,ticket)
        packet, = device.seal(ticket)
        devices = {0:(device,ticket)}
        bank = m.l.Ledger({(0,"gpt")})
        self.assertTrue(bank.receive(packet))
        first,cost = m.assemble(bank,devices,{})
        self.assertEqual(cost["contacts"],1)
        with mock.patch.object(device,"answer",side_effect=AssertionError("unchanged device")):
            again,cost = m.assemble(bank,devices,first)
        self.assertEqual(cost["reused"],1)
        self.assertEqual(again,first)
        with mock.patch.object(device,"answer",side_effect=RuntimeError("offline")):
            with self.assertRaises(RuntimeError):
                m.assemble(bank,devices,{})
        device.revoke(ticket)
        with self.assertRaises(PermissionError):
            m.assemble(bank,devices,first)
        bank.withdraw([(0,"gpt")])
        self.assertFalse(bank.receive(packet))
        self.assertFalse(m.assemble(bank,devices,first)[0])

    def test_coarse_fallback(self):
        device,ticket = enroll()
        play(device,ticket)
        packet, = device.seal(ticket)
        table = {k:{} for k in m.MASKS}
        empty = m.projection((packet,),table)
        fine = empty[0][0]
        coarse = fine.split(".")[0]
        table[1][coarse] = "first"
        self.assertNotEqual(m.projection((packet,),table),empty)
        for key,_ in empty:
            table[1][key] = "none"
        self.assertEqual(m.projection((packet,),table),empty)
