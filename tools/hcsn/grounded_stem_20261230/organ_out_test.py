"""Offline receipt controls for frozen hardware-independent functional contracts."""
import itertools
import unittest
import os
from pathlib import Path
import organ_out_trial as t
from organ_out_trial import cell,tx,rx

KEY=(1,2,1)
GOOD=(*KEY,1,1)
STOP=(*KEY,2,3)


class Organs(unittest.TestCase):
    def test_original_guard(self):
        guard=cell.Budget()
        self.assertEqual(guard.remaining(2**32-1,[2**32-1,0,0,0]),0)
        self.assertEqual(guard.remaining(13,[1,2,3,4]),3)
        for x in ([1,2,3,8],[2**32-1,1,0,0]):
            with self.assertRaises(t.HIAProgramTrap):
                guard.remaining(13,x)
        for x in ([0,0,0],[-1,0,0,0],[True,0,0,0],[2**32,0,0,0]):
            with self.assertRaises(ValueError):
                guard.remaining(13,x)

    def test_boolean_law(self):
        for bits in itertools.product((0,1),repeat=6):
            event=cell.code(KEY,bits)
            y=[sum(a*b for a,b in zip(w,event,strict=True)) for w in cell.COEFF[:3]]
            ix=[i for i,score in enumerate(y) if score>=2048]
            self.assertEqual(ix,{(1,1,1,0,0,0):[0],(1,1,0,1,0,0):[1],(1,0,0,0,1,1):[2]}.get(bits,[]))

    def test_ack_context(self):
        self.assertEqual(cell.revoke(KEY,GOOD,1)[5],1)
        for bad in (None,STOP,(1,2,2,1,1)):
            self.assertEqual(cell.revoke(KEY,bad,1)[5],0)
        for bad in [(1,0,1),(1,3,2),(1,2,True)]:
            with self.assertRaises(ValueError):
                cell.code(bad,(1,1,1,0,0,0))

    def test_localized_visible_channels(self):
        for state in rx.STATES:
            portions=tx.lines(state)[1]
            self.assertEqual(rx.read_text(tx.accessible(state[0],portions)),state)
            self.assertEqual(rx.parse_pixels(tx.frame(portions,state[-1],3),3),state)
        with self.assertRaises(ValueError):
            tx.lines((1,2,1,1,3))

    @unittest.skipUnless(os.getenv('HCSN_WEIGHTS'),'requires the physical parent')
    def test_real_cell(self):
        m=cell.Cell(Path(os.environ['HCSN_WEIGHTS']))
        result,_=m.forward([cell.observed(KEY,5,5,1),cell.revoke(KEY,GOOD,1),
                            cell.revoke(KEY,None,1),cell.observed(KEY,5,5,0)])
        self.assertEqual(result,[GOOD,STOP,None,None])
        with self.assertRaises(ValueError):
            m.forward([(1,)*13])

    @unittest.skipUnless(os.getenv('ORGAN_OUT_TTS'),'requires local speech bank')
    def test_receipt_ledger(self):
        book=rx.Ledger()
        old,new=tx.render(GOOD),tx.render(STOP)
        with self.assertRaises(ValueError):
            book.accept(new,STOP)
        self.assertEqual(book.accept(old,GOOD),GOOD)
        with self.assertRaises(ValueError):
            book.accept(dict(new,audio=old['audio']),STOP)
        self.assertEqual(book.last[KEY],GOOD)
        self.assertEqual(book.accept(new,STOP),STOP)
        with self.assertRaises(ValueError):
            book.accept(old,GOOD)
        self.assertEqual(book.last[KEY],STOP)


if __name__=='__main__':
    unittest.main()
