"""Tiny positive control: no dataset, model, readout kernel, user files or network required."""
from pathlib import Path
import runpy
import json
import subprocess
import sys
import tempfile
import unittest

HERE=Path(__file__).resolve().parent
api=runpy.run_path(str(HERE/'restart.py'))
swap=HERE.parent/'switch'/'swap.py'
handoff=HERE.parent/'cold_handoff'/'handoff.py'
if len(sys.argv)==3:
    swap,handoff=(Path(x).resolve() for x in sys.argv[1:])
    del sys.argv[1:]


class Restart(unittest.TestCase):
    def test_reference_pointers(self):
        verify=runpy.run_path(str(HERE/'verify.py'))
        observed=HERE.parent/'recap318'/'observed.json'
        if observed.is_file() and (HERE.parent/'recap319'/'measurements.json').is_file():
            self.assertEqual(verify['reference'](HERE.parent),verify['REFERENCE'])
            for s in json.loads(observed.read_bytes())['switches']:
                self.assertEqual(verify['pointer'](s['seq']),(s['version'],s['ptr']))
        else:
            self.assertEqual([verify['pointer'](i)[0] for i in (1,2,3)],['old','new','old'])
        self.assertEqual(len({verify['pointer'](i)[1] for i in (1,2,3)}),3)

    def test_writer_restart(self):
        lib=api['api_from'](swap,handoff)
        with tempfile.TemporaryDirectory(dir=HERE) as temp:
            d=Path(temp)
            v={}
            for k,body in [('old',b'first'),('new',b'second')]:
                h=api['digest'](body)
                v[k]=dict(expanded=h,receipt=api['digest'](k.encode()))
                lib.create(lib.blob(d,h),body)
            lib.create(d/'contract.json',api['wire'](dict(versions=v)))
            lib.create(d/'gate',b'')
            lib.create(d/'rollback.json',api['wire']([v['old']['expanded']]))
            lib.stamp(d)
            cmd=[sys.executable,'-IB',api['SELF'],'worker',swap,handoff,d]
            def command(action):
                item=api['writer'](cmd,action)
                self.assertLess(item['start'],item['end'])
                return item
            def hold():
                with api['pinned'](d) as fd:
                    code=('import os,sys; f=open("active","rb"); print("pin",flush=True); '
                          'sys.stdin.readline(); print(f.read().decode()); '
                          'print(os.read(int(sys.argv[1]),32).decode())')
                    p=subprocess.Popen([sys.executable,'-ISBO','-c',code,str(fd)],cwd=d,
                        stdin=subprocess.PIPE,stdout=subprocess.PIPE,pass_fds=(fd,))
                    self.assertEqual(p.stdout.readline(),b'pin\n')
                return p
            def release(child,seq,item):
                with child:
                    output,_=child.communicate(b'read\n',timeout=5)
                    self.assertEqual(child.returncode,0)
                raw,body=output.splitlines()
                self.assertEqual(json.loads(raw)['seq'],seq)
                self.assertEqual(body,item)
            a=command('old')
            first=hold()
            b=command('new')
            release(first,1,b'first')
            self.assertEqual(command('collect')['remaining'],['new','old'])
            second=hold()
            c=command('old')
            self.assertEqual(command('collect')['busy'],['new'])
            release(second,2,b'second')
            self.assertEqual(command('collect')['removed'],['new'])
            last=command('reopen')
            self.assertEqual(last['remaining'],['old'])
            self.assertEqual(last['ptr'],c['ptr'])
            self.assertEqual([a['seq'],b['seq'],c['seq']],[1,2,3])
            self.assertEqual(len({a['ptr'],b['ptr'],c['ptr']}),3)


if __name__=='__main__':
    unittest.main()
