from unittest import TestCase
import numpy as np
from .source import parse,inputs,ID,K


def item(role,*labels):
    return {"speaker":role,"text":"Three places at 5?","apis":[{"name":t} for t in labels]}


def sample(user="find_movies"):
    return {"utterances":[item("user",user),item("assistant","resolve_location"),
                          item("assistant","check_tickets"),item("user"),item("assistant")]}


class Capture(TestCase):
    def test_no_future(self):
        x,y=inputs(parse([sample()]),0)
        a,b=inputs(parse([sample("book_tickets")]),0)
        self.assertTrue(np.array_equal(x[0],a[0]))
        self.assertFalse(np.array_equal(x[1],a[1]))
        self.assertEqual(y.tolist(),[ID["find_movies"],0])
        self.assertEqual(b.tolist(),[ID["book_tickets"],0])
        self.assertTrue(np.array_equal(inputs(parse([sample()]),0,False)[0],
                                       inputs(parse([sample("book_tickets")]),0,False)[0]))

    def test_scope(self):
        z=parse([sample(),sample()])
        x,y=inputs(z,1)
        self.assertEqual(z["offset"].tolist(),[0,2,4])
        self.assertEqual(x[:,:11].sum(axis=1).tolist(),[0,1,0,1])
        self.assertEqual(y.tolist(),[ID["resolve_location"],0]*2)
        self.assertEqual(inputs(parse([sample("new")]),0)[1][0],K)

    def test_gap(self):
        z=parse([{"utterances":[item("assistant"),item("user","check_tickets"),
                                item("user"),item("assistant"),item("user")]}])
        self.assertEqual(z["y"].tolist(),[[0,0]])
