from unittest import TestCase
from types import SimpleNamespace
from . import replay as r


class Reconstruction(TestCase):
    def test_boundaries(self):
        t,axes,score=r.d.roster()
        cuts=r.g.HEADER.unpack(t[r.d.SPEC][:24])[-2:]
        for z in [cuts[0]-1,cuts[0],cuts[1]-1,cuts[1]]:
            keys=r.live.prev.construct(score,1290,z)
            self.assertEqual(sum(score[k] for k in keys),z)

    def test_lookup(self):
        t,axes,score=r.d.roster()
        model=SimpleNamespace(axes=axes,score=score)
        for i,u in enumerate([*axes[0],1070]):
            for j,v in enumerate([*axes[1],1070]):
                self.assertEqual(r.lookup(u+1070,v+1070,model),score[i*8+j])
