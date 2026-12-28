import unittest
from .fit import eligible,collect,merge,table,same


class Visible(unittest.TestCase):
    def test_projection(self):
        sample = dict(messages=[
            dict(role="user",content="hidden"),
            dict(role="assistant",content="omitted",tool_calls=[dict(name="test")]),
            dict(role="tool",content="omitted"),
            dict(role="assistant",content="yes",extra="ignored"),
            dict(role="assistant",content=None)])
        self.assertEqual(eligible(sample),([b"yes"],1))
        with self.assertRaises(ValueError):
            collect(None,"retail","o4",True)

    def test_withdraw(self):
        a,b = [[b"abcd"],[b"abc"]],[[b"abc"],[b"yes"]]
        self.assertTrue(same(table(a+b),merge([table(a),table(b)])))
        self.assertTrue(same(table(b),merge([table(a+b),table(a)],[1,-1])))
