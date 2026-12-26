import unittest

from . import check_branch as b


class Full(unittest.TestCase):
    def test_all_winners(self):
        x=[(0,)*85,(1,)+(0,)*84,(0,1)+(0,)*83]
        rows=[[0,0,0],[0,0,1],[0,0,1]]
        keys=[(x,rows)]
        proof=[None,[[0,1]]]
        self.assertEqual(b.read(keys,[],[0,[proof,proof]],set(),b.Counter()),{0,1})
        self.assertRaises(ArithmeticError,b.read,keys,[],[0,[proof]],set(),b.Counter())
        bad=[None,[[0,0]]]
        self.assertRaises(ArithmeticError,b.read,keys,[],[0,[proof,bad]],set(),b.Counter())
