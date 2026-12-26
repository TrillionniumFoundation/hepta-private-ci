from dataclasses import replace
import unittest

import numpy as np

from block_edit import Local, edit, encode, improvement, table
from compact import Q


class Blocks(unittest.TestCase):
    def test_diagonal(self):
        h = np.eye(64,dtype=np.int64)*8
        b = np.zeros(64,dtype=np.int64)
        b[[6,31,55]] = (2,4,-5)
        w = np.zeros(64,dtype=np.int64)
        for mode in (2,"diagonal"):
            groups, values = edit(h,b,w,mode)
            np.testing.assert_array_equal(groups,[7,13])
            local = Local(1,b"a"*32,w)
            local.apply(local.propose(groups,values))
            self.assertEqual(improvement(h,b,w,local.w),41*Q**2//8)
            np.testing.assert_array_equal(local.cache,table(local.w))

    def test_replay_and_restore(self):
        w = np.zeros(64,dtype=np.int64)
        state = Local(5,b"a"*32,w)
        pos = np.array([2,9])
        delta = state.propose(pos,np.arange(8,dtype=np.int64))
        version = state.key
        for bad in (replace(delta, parent=b"x"), replace(delta, result=b"x"),
                    replace(delta, payload=delta.payload[:-1]),
                    replace(delta, payload=b"\0\0"+delta.payload[2:])):
            with self.assertRaises(ValueError):
                state.apply(bad)
            self.assertEqual(state.key, version)
            np.testing.assert_array_equal(state.cache,table(w))
        other = Local(5,b"b"*32,w)
        with self.assertRaises(ValueError):
            other.apply(delta)
        state.apply(delta)
        with self.assertRaises(ValueError):
            state.apply(delta)
        state.apply(state.propose(pos,np.zeros(8,dtype=np.int64)))
        self.assertNotEqual(state.key, version)
        self.assertEqual(state.epoch,7)
        np.testing.assert_array_equal(state.w,w)
        with self.assertRaises(ValueError):
            state.apply(delta)

    def test_support(self):
        for invalid in ([2,2],[8,1],[-1],[16],[0,1,3]):
            with self.assertRaises(ValueError):
                encode(np.array(invalid),np.zeros(4*len(invalid),dtype=np.int64))


if __name__ == "__main__":
    unittest.main()
