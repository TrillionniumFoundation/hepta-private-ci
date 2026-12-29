import unittest
import numpy as np
from .circuit import N,H,HH,Memory,dictionary,table,inputs
from .interpret import stream


class Tests(unittest.TestCase):
    def test_orthogonal(self):
        for v in (H,HH):
            np.testing.assert_array_equal(v@v.T,np.eye(len(v)))

    def test_program(self):
        m = Memory(dictionary())
        for i in range(N):
            for j in range(N):
                m.put('pair',(i+j)%N,i,j)
        m.put('pair',None,3,6)
        m.put('single',0,5)
        self.assertEqual(m.get('single',5),0)
        for i in range(N):
            for j in range(N):
                self.assertEqual(m.get('pair',i,j),None if (i,j)==(3,6) else (i+j)%N)

    def test_stories(self):
        story = [
            'Ana moved to the bay.', 'Ana got the ball.', 'Ana went to the beach.',
            'Where was the ball before the beach?', 'Ana dropped the ball.',
            'Ana moved to the kitchen.', 'Where is the ball?', 'Where is Ana?',
            'Ana handed the cup to Pat.', 'Who gave the cup?', 'Who received the cup?',
            'What did Ana give to Pat?', 'Who did Ana give the cup to?']
        answers,stats = stream([story,['Where is Ana?']],dictionary())
        self.assertEqual(answers,['bay','beach','kitchen','ana','pat','cup','pat',''])
        self.assertEqual(stats['abstentions'],1)
        null = table(np.zeros((272,4)))
        self.assertFalse(any(stream([story],null)[0]))

    def test_features(self):
        x = inputs()
        self.assertTrue(np.unique(x.reshape(len(x),-1),axis=0).shape[0]==272)
        self.assertTrue(np.all(x[:,-1]==x[0,-1]))
