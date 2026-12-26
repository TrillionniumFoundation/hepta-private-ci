from unittest import TestCase

from . import live as l


class TestLive(TestCase):
    def test_rewire(self):
        w=l.w
        def block(k,src):
            return w.FIXTURE.pack(k-1,src,1)+bytes([k+src]+[0]*84+[1])
        blocks={i:b"".join(block(i,j) for j in range(3)) for i in l.d.ORIGINAL}
        tree=l.Live(blocks)
        try:
            for epoch in range(3):
                if epoch:
                    tree.move(tuple(reversed(tree.route)))
                stats=tree.read(1,(0,w.VOID,w.VOID),None)
                self.assertEqual(stats[0],sum(i*i for i in range(1,25)))
                for i in l.d.ORIGINAL:
                    self.assertEqual(tree.read(i+1,(0,i-1,1),i)[0],2*i+1)
            logs,_=tree.finish()
        except BaseException:
            tree.abort()
            raise
        self.assertEqual(len(logs),25)
        for epoch in (0,1):
            self.assertEqual(sum(item[-1] for parts in logs.values() for item in parts[epoch]
                                if item[0]==l.d.MOVE),24*(2*w.HEADER.size+24))
        self.assertEqual(sum(item[-1] for parts in logs.values() for item in parts[2] if not item[0]),360)
