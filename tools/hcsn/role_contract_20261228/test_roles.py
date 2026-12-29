from copy import deepcopy
import json
from pathlib import Path
import unittest
from .prepare import recheck,decoded
from .verify import verify


class RoleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=Path(__file__).resolve().parents[3]/'research'
        cls.data=cls.root/'hcsn_role_contract_20261228'

    def test_all(self):
        out=verify(self.root,['0.1B','0.5B','1B'])
        self.assertEqual(len({entry['link'] for entry in out}),3)
        self.assertEqual(sum(len(x['definitions']) for x in out),33)

    def test_link(self):
        row=json.loads((self.data/'inputs.jsonl').read_text().splitlines()[0])
        rs=json.loads((self.data/'rust.jsonl').read_text().splitlines()[0])['lines']
        for i in range(11):
            damage=deepcopy(rs)
            damage[i]='definition '+'0'*64
            with self.assertRaises(ValueError):
                recheck(row,damage)

    def test_trunk(self):
        raw=json.loads((self.data/'logits.jsonl').read_text().splitlines()[0])
        prior=json.loads((self.root/'hcsn_rust_consume_20261228/forward.jsonl').read_text().splitlines()[0])
        for key in ('weight','inputs','output','logit_sha256'):
            with self.assertRaises(ValueError):
                decoded(dict(raw,**{key:'0'*64}),prior)
