"""Fictional, locally authored checks only. No benchmark files or expected scores."""
import unittest
from prepare_bind import alias, rename
from symbolic_bind import run


class Checks(unittest.TestCase):
    story = [
        'Etta moved to the depot.',
        'Etta got the wrench there.',
        'Etta took the key.',
        'Etta went to the porch.',
        'Etta left the key there.',
        'Etta travelled to the tower.',
        'Etta moved to the porch.',
        'Where was the wrench before the porch?',
        'Where was the key before the porch?',
        'Etta gave the wrench to Lin.',
        'Lin handed the wrench to Bo.',
        'Etta passed the key to Lin.',
        'Who did Etta give the wrench to?',
        'Who gave the wrench to Lin?',
        'Who received the wrench?',
        'What did Etta give to Lin?',
        'Bo went to the deck.',
        'Where is the wrench?',
        'Where is Etta?',
    ]
    wanted = ['tower', 'depot', 'lin', 'etta', 'bo', 'key', 'deck', 'porch']

    def test_events(self):
        pred, meta = run([self.story])
        self.assertEqual(pred, self.wanted)
        self.assertEqual(sum(meta.values()), 0)
        original = list(self.story)
        run([self.story], 'no_history')
        self.assertEqual(self.story, original)

    def test_identity(self):
        renamed, mapping = rename(17, self.story)
        self.assertEqual(len(mapping), 9)
        self.assertEqual(run([renamed])[0], [alias(17, name) for name in self.wanted])
        self.assertEqual(renamed[:8], rename(17, self.story[:8])[0])
        self.assertNotEqual(renamed, rename(18, self.story)[0])

    def test_reset(self):
        self.assertEqual(run([self.story, [self.story[-1]]])[0], self.wanted + [''])

    def test_controls(self):
        no_history = run([self.story], 'no_history')[0]
        self.assertEqual(no_history[:2], ['', ''])
        self.assertNotEqual(run([self.story], 'no_follow')[0], self.wanted)
        self.assertNotEqual(run([self.story], 'last_fact')[0], self.wanted)


if __name__=='__main__':
    unittest.main()
