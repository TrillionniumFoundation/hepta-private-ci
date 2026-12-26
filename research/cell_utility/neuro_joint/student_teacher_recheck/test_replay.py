from unittest import TestCase

from . import replay as r


def pad(data):
    return r.np.array(data+[0]*(r.N-len(data)),dtype=r.np.uint8)


class Replay(TestCase):
    def test_usage(self):
        result=r.usage(pad([1,1,3,2,2]))
        self.assertEqual((result["wire"],result["verify"],result["active"],result["initial"]),(725,1,2,2))
        self.assertEqual(r.usage(pad([1,3]))["rejected"],1)
        for invalid in ([3],[1,3,1],[1,3,3],[1,1,4],[1]*16+[3],[1,2,1]):
            with self.assertRaises(ArithmeticError):
                r.usage(pad(invalid))

    def test_delay(self):
        masks=dict(unverified=pad([1,2]),delay=pad([1,3,2,2]),check=pad([1,3]))
        z=r.timing(masks)
        self.assertEqual([z[x] for x in ("net_wait_loss","net_veto_loss","extended","veto")],[-1,2,1,1])

    def test_price(self):
        key="sample"
        u=r.usage(pad([1,3,2]))
        summary=r.price({key:u},{key:[dict(cpu=10**9)]*9},dict(tree="2",extra_choice="1"),64)
        self.assertEqual(summary[key]["cpu"],"1/8")
