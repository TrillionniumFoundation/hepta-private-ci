from unittest import TestCase
from .per_query import trie,direct


class Prefix(TestCase):
    def test_delayed_separation(self):
        groups=[[(1,0,i,v),(2+i,0,i,1)] for i,v in enumerate((1,0))]
        args=(groups,[0,1],[b"\x01\x01"]*2)
        self.assertEqual(trie(*args),direct(*args))
        self.assertEqual(trie(*args),[3,1,0,4,3,2,8,3,1,11,0,0,12])

    def test_tie(self):
        args=([[(1,0,i,int(i==0))] for i in range(5)],list(range(5)),[b"\x01"]*5)
        self.assertEqual(trie(*args),direct(*args))
        self.assertEqual(trie(*args),[1,1,1,5,1,0,0,0,0,0,0,0,4])
