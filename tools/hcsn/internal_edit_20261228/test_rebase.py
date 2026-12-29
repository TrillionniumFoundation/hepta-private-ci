from hashlib import sha256
import unittest
import numpy as np
from .rebase import reconstruct


class Tests(unittest.TestCase):
    def test_partial_replay(self):
        parent = np.zeros((32,32),np.float32)
        journal = np.ones((64,32),np.float32)
        lanes = np.arange(64)%4
        state = parent.copy()
        hashes = []
        for i,col in enumerate(lanes):
            state[(np.arange(32)//2)%4==col] += np.array([1,-1]*4)[:,None]
            if i>=3:
                hashes.append(sha256(state.tobytes()).hexdigest())
        ids = np.array(hashes)
        for step in [0,1,17,60,17,0]:
            replay = reconstruct(parent,journal,lanes,ids,step)
            self.assertEqual(sha256(replay.tobytes()).hexdigest(),hashes[step])
        self.assertFalse(parent.any())
        altered = journal.copy()
        altered[6,0] = -3
        with self.assertRaises(ValueError):
            reconstruct(parent,altered,lanes,ids,60)
        with self.assertRaises(ValueError):
            reconstruct(parent,journal,lanes,ids,-1)
