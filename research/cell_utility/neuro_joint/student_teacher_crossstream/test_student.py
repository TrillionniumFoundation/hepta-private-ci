"""No projected endpoint reads hidden labels."""
import unittest

from .student import State,encode,decode,predict,select,schedule,decision,LEVELS,MASKS


class Student(unittest.TestCase):
    def test_schedule(self):
        group=[list(range(100*t,100*t+96)) for t in range(3)]
        for mask in MASKS:
            chosen=schedule(group,mask)
            self.assertEqual(len(set(chosen)),24)
            self.assertEqual(sum(1<<(q//100) for q in chosen),mask*(24//mask.bit_count()))
        group[1]=group[1][:23]
        self.assertEqual(schedule(group,1),[])
        self.assertEqual(select(list(range(8)),2),[2,6])

    def test_delete_one_preserve_rest(self):
        bank={i:(b"Q",int(i>0)) for i in range(24)}
        cell=State()
        cell.update("R",encode("R",bank))
        self.assertEqual(decision(cell.table,b"Q"),(2,1))
        del bank[0]
        bank[25]=(b"Z",0)
        cell.update("R",encode("R",bank))
        self.assertEqual(cell.table[b"Q"],(23,0))
        self.assertEqual(decision(cell.table,b"Q"),(3,1))
        cell.update("R",encode("R",{}))
        self.assertFalse(cell.table)
        self.assertFalse(cell.data)

    def test_pure_and_price_tie(self):
        self.assertEqual(decision({43:(1,4)},43),(0,1))
        self.assertEqual(decision({},43),(0,0))
        self.assertEqual(predict({(name,i):{} for name in LEVELS for i in MASKS},(3,b"Q")),bytes(6))

    def test_invalid_packet(self):
        for raw in (b"",bytes([0,1]),bytes([24,1])):
            with self.assertRaises(ValueError):
                decode("H",raw)
