from hashlib import sha256
from unittest import TestCase

from .bridge import prepare
from .hot_train import fit
from .hot_receiver import code,decode,LABELS
from .hot_run import deploy,install
from .hot_score import account


class Batch(TestCase):
    def setUp(self):
        self.items=[[(i%6,t,g*3+t,int((g+i)%4<2)) for t in range(3) for i in range(24)]
                    for g in range(8)]
        self.model,self.details=fit(self.items[::2],7)
        self.test=self.items[1::2]

    def test_isolation(self):
        for g in range(len(self.test)):
            changed=self.test.copy()
            changed[g]=[(h,t,u,1-v) for h,t,u,v in changed[g]]
            def capture(items):
                digest=sha256()
                stats=deploy(prepare(items[:g+1]),7,self.model,digest)
                return digest.hexdigest(),stats
            self.assertEqual(capture(changed),capture(self.test))
        self.assertEqual(fit(self.items[::2],7),(self.model,self.details))

    def test_prefix_accounting(self):
        for trial in (self.test,self.test[::-1]):
            warm=deploy(prepare(trial),7,self.model,sha256())
            rebuilt=[deploy(prepare(trial[:j+1]),7,self.model,sha256()) for j in range(len(trial))]
            self.assertEqual(warm[3:6],[sum(v[i] for v in rebuilt) for i in range(3)])
        study=[(1,3,5,7),(1,5,7,3)]
        case="service"
        receipt=install(self.items,case,0,7,self.model,study)
        table=account(case,self.items,0,7,self.model,study,self.details,receipt)
        self.assertEqual(len(table),34)
        self.assertLess(table["all"][11],table["all"][10])

    def test_encoding(self):
        for tag,raw in zip(LABELS,self.model,strict=True):
            self.assertEqual(code(7,tag,decode(7,tag,raw)),raw)
            self.assertRaises(ValueError,decode,7,tag,raw+b"\x00")
