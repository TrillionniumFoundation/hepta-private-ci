import unittest
import numpy as np

if __package__:
    from .visible import BLOCK,fields,memory_rows
else:
    from visible import BLOCK,fields,memory_rows


class Visible(unittest.TestCase):
    vocab = ["help","check","book","price"]+["absent"]*49

    def test_prefix(self):
        user = dict(role="user",content="help")
        ordinary = dict(role="assistant",content="check price")
        msgs = [user,ordinary,dict(role="user",content="book?"),ordinary]
        a,b = list(memory_rows(msgs,self.vocab))
        self.assertEqual((a[0],b[0]),(1,3))
        c,f,e,r = b[1].reshape(4,BLOCK)
        self.assertEqual(list(c[:4]),[0,0,1,0])
        self.assertEqual(list(f[:4]),[1,0,0,0])
        self.assertEqual(list(e[:4]),[1,0,1,0])
        self.assertEqual(list(r[:4]),[0,1,0,1])
        self.assertFalse(a[1][-BLOCK:].any())
        for i,z in (a,b):
            stop = msgs[:i]+[dict(role="assistant")]
            self.assertTrue(np.array_equal(z,list(memory_rows(stop,self.vocab))[-1][1]))

    def test_hidden(self):
        a = dict(role="assistant",content="help",tool_calls=[{}])
        rows = [dict(role="user",content="check",tool_calls=[{}]),a,
                dict(role="tool",content="price"),a]
        self.assertTrue(all(not x.any() for _,x in memory_rows(rows,self.vocab)))
        self.assertFalse(next(memory_rows([a],self.vocab))[1].any())

    def test_shape(self):
        z = fields("also $4 or 12@host?",self.vocab)
        self.assertEqual(len(z),BLOCK)
        self.assertTrue(z[-6:].all())
        with self.assertRaises(ValueError):
            fields("",[])
