"""Same aggregate result with and without memoizing the unchanged vocabulary size."""
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path
import unittest,math
from fast import StaticVocabulary
from counter import compute,CAP,END,EXIT,ARMS,SLOTS,sha,TASKS


class Toy:
    def __init__(self):
        self.count=0

    def __len__(self):
        self.count+=1
        return max(END)+100

    def __call__(self,z):
        return z

    def encode(self,s,add_special_tokens=False):
        assert s==' '
        return [1]

    def decode(self,z,skip_special_tokens=False):
        return ''.join(' ' if v==1 else str(v-15) for v in z)


class Fixture:
    PIN=TASKS
    END=END
    THINK_END=EXIT
    LENGTH=CAP
    GROUP=5
    OUT=None

    @staticmethod
    def groups(tasks):
        for j in SLOTS:
            yield j,tasks[j:j+5]

    @staticmethod
    def probes():
        return [dict(query='x',target='0') for _ in range(40)]

    @staticmethod
    def digest(rows):
        return TASKS

    @staticmethod
    def batch(tok,rows,mode):
        assert len(tok(rows))==5
        return {'input_ids':SimpleNamespace(numpy=lambda:SimpleNamespace(tobytes=lambda:b''))}

    @staticmethod
    def outcome(ids,limit,on,tok,target):
        assert len(ids)==(CAP if on else 2)
        return dict(tokens=min(len(ids),limit),stop=int(not on),exit_think=int(not on),
                    format=int(not on),correct=int(not on))


def batches():
    data={}
    for k in ARMS:
        for j in SLOTS:
            data[k,'next',j]=dict(argmax=[15]*5,restricted=[0]*5,scores=[[-math.log(10)]*10]*5)
            data[k,'off',j]=dict(inputs=sha(b''),ids=[[15,END[1]]]*5)
            data[k,'on',j]=dict(inputs=sha(b''),ids=[[1]*CAP]*5)
    return data,{}


class Cache(unittest.TestCase):
    def test_same_result(self):
        fixture=Fixture()
        tok=Toy()
        fast=Toy()
        with patch('counter.load',side_effect=lambda out:batches()):
            a=compute(fixture,tok)
            b=compute(fixture,StaticVocabulary(fast))
        self.assertEqual(a,b)
        self.assertEqual(tok.count,20800)
        self.assertEqual(fast.count,1)


if __name__=='__main__':
    unittest.main()
