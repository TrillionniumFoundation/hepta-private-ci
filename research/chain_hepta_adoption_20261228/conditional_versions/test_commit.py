"""No external processes except local writer children operating on disposable data."""
import hashlib, json, os, unittest, sys, importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import multiprocessing as mp
spec = importlib.util.spec_from_file_location('commit',Path(__file__).with_name('commit.py'))
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)


def create(d):
    (d/'gate').touch()
    v = {}
    for name in ('old','new'):
        h = c.sha(name.encode())
        (d/(h+'.bin')).write_bytes(name.encode())
        v[name] = dict(expanded=h,receipt=c.sha(('r-'+name).encode()))
    (d/'contract.json').write_bytes(c.wire(dict(versions=v)))
    (d/'active').write_bytes(c.wire(c.pointer(v,1,'old')))


def worker(d, t, pause, queue):
    parent = c.snapshot(d)
    pause.wait(timeout=10)
    reply = c.publish(d,parent,t)
    queue.put(reply)


def early(d,p,stage):
    c.publish(d,p,'new',lambda k:os._exit(73) if k==stage else None)


class Test(unittest.TestCase):
    def test_concurrent(self):
        ctx=mp.get_context('fork')
        with TemporaryDirectory() as x:
            d=Path(x)
            create(d)
            bar,q=ctx.Barrier(2),ctx.Queue()
            procs=[ctx.Process(target=worker,args=(d,t,bar,q)) for t in ('old','new')]
            for p in procs:p.start()
            rows=[q.get(timeout=15) for p in procs]
            for p in procs:
                p.join(10)
                self.assertEqual(p.exitcode,0)
            self.assertEqual(sorted(x['outcome'] for x in rows),['published','stale'])
            winner=next(r for r in rows if r['outcome']=='published')
            self.assertEqual(winner['result'],c.snapshot(d))
            self.assertEqual(winner['result'][0],2)
            self.assertEqual(rows[0]['expected'],rows[1]['expected'])

    def test_loss(self):
        for stage in ('written','replaced','synced'):
            with self.subTest(stage=stage),TemporaryDirectory() as x:
                d=Path(x)
                create(d)
                parent=c.snapshot(d)
                p=mp.get_context('fork').Process(target=early,args=(d,parent,stage))
                p.start()
                p.join(10)
                self.assertEqual(p.exitcode,73)
                r=c.reconcile(d)
                self.assertEqual(r['removed_pending'],stage=='written')
                self.assertEqual(r['seq'],1 if stage=='written' else 2)
                self.assertEqual(c.publish(d,parent,'new')['outcome'],'published' if stage=='written' else 'stale')
                self.assertEqual(c.snapshot(d)[0],2)

    def test_return_to_same_version(self):
        with TemporaryDirectory() as x:
            d=Path(x)
            create(d)
            saved=c.snapshot(d)
            for name in ('new','old'):
                self.assertEqual(c.publish(d,c.snapshot(d),name)['outcome'],'published')
            self.assertEqual(c.publish(d,saved,'new')['outcome'],'stale')
            self.assertEqual(c.snapshot(d)[0],3)

if __name__=='__main__':
    unittest.main()
