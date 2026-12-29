"""Synthetic parser checks with no corpus, answering service or device."""
import inspect
import unittest

if __package__:
    from .frontend import Parser,LEXICON
else:
    from frontend import Parser,LEXICON

IDS=[('River Elm','Q90001'),('Elm','Q90002'),('Été','Q90003'),('Ash','Q90004'),('Ash','Q90005')]
PROPS=[(str(n),pid) for n,(pid,_) in enumerate(LEXICON) if pid!='LANG']


class Checks(unittest.TestCase):
    def setUp(self):
        self.p=Parser(IDS,PROPS)

    def test_query_only(self):
        self.assertEqual(tuple(inspect.signature(self.p.parse).parameters),('question',))
        with self.assertRaises(TypeError):
            self.p.parse('Who is River Elm?', hops=3)
        for q in [None,'x'*8193,{}]:
            with self.assertRaises(ValueError):
                self.p.parse(q)

    def test_depth_is_not_fixed(self):
        for q,seq in [
            ('Who is the spouse of River Elm?',('P26',)),
            ('Where was the author of River Elm born?',('P50','P19')),
            ('Which continent contains the country of citizenship of the spouse of River Elm?',
             ('P26','P27','P30')),
            ('Who founded the religion of the spouse of the author of River Elm?',
             ('P50','P26','P140','P112')),
            ('Who is the spouse of the spouse of River Elm?',('P26','P26')),
            ("River Elm’s spouse's place of birth?",('P26','P19')),
            ('Who is the spouse of River Elm and what is their religion?',('P26','P140')),
        ]:
            with self.subTest(q=q):
                self.assertEqual(self.p.parse(q),('Q90001',seq))

    def test_normalization(self):
        self.assertEqual(self.p.parse('Who is the spouse of Ete?'),('Q90003',('P26',)))
        self.assertEqual(self.p.parse('Who is the spouse of river elm?'),
                         Parser(IDS[::-1],PROPS[::-1]).parse('Who is the spouse of River Elm?'))

    def test_no_guess(self):
        for q,reason in [
            ('Who founded Cedar?', 'no_name'),
            ('Who founded Ash?', 'ambiguous_name'),
            ('What about Elm?', 'no_predicate'),
        ]:
            self.assertIsNone(self.p.parse(q))
            self.assertEqual(self.p.explain(q)['reason'],reason)
        self.assertIsNone(Parser(IDS,[]).parse('Who founded Elm?'))

    def test_majority(self):
        a='Who founded Elm?'
        b='Who was the founder of Elm?'
        c='Who founded River Elm?'
        self.assertEqual(self.p.consensus([a,b,c]),('Q90002',('P112',)))
        self.assertIsNone(self.p.consensus([a,c]))
        self.assertIsNone(self.p.consensus([a]))
        self.assertIsNone(self.p.consensus([a,b,c,'Who founded Ash?']))


if __name__=='__main__':
    unittest.main()
