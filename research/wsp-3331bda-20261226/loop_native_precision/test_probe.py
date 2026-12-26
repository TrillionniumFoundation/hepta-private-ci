from pathlib import Path
from unittest import TestCase,main
from unittest.mock import patch
import io
import os
import sys
import json
sys.path.insert(0,str(Path(__file__).resolve().parent))
import probe as p
import check
import oracle
import numpy as np

ROOT=Path(os.environ.get('LOOP_MAZE_DIR','/tmp/loop-wsp-faa5fa4f'))
HERE=Path(__file__).resolve().parent


class Audit(TestCase):
    def test_input(self):
        p.np=np
        weights,full,_=p.read(ROOT)
        orig=Path.open
        compact=b''.join((ROOT/'train.csv').read_bytes().splitlines(keepends=True)[:4])
        self.assertEqual(len(compact),5451)
        def sample(path,*args,**kwargs):
            if path.name=='train.csv':
                if args and args[0]=='rb':
                    return io.BytesIO(compact)
                return io.StringIO(compact.decode(),newline='')
            return orig(path,*args,**kwargs)
        with patch.object(Path,'open',sample):
            w,rows,received=p.read(ROOT)
            self.assertEqual(rows,full)
            self.assertEqual(received,p.TRAIN_THREE)
            self.assertTrue(all(np.array_equal(w[k],v) for k,v in weights.items()))
            compact=compact[:-1]
            with self.assertRaises(ValueError):
                p.read(ROOT)

    def test_output(self):
        data=check.check(HERE/'smoke.json')
        self.assertEqual(data['backend'],'numpy_storage_emulator')
        self.assertTrue(data['common36_verified'])
        self.assertEqual(data['runs']['fp16_shift_raw']['status'],'nonfinite_softmax')
        self.assertEqual(data['runs']['fp16_shift_addmm']['exact'],3)
        self.assertEqual(data['runs']['bf16_shift_raw']['exact'],0)

    def test_native(self):
        report=check.check(HERE/'torch.json')
        self.assertEqual(report['backend'],'torch_cpu')
        self.assertTrue(report['common36_verified'])
        self.assertEqual(report['runs']['fp16_original_raw']['invalid'],2812)
        self.assertEqual(report['runs']['fp16_shift_raw']['invalid'],762)
        self.assertEqual(report['runs']['fp16_shift_addmm']['exact'],3)
        self.assertEqual(report['runs']['bf16_shift_raw']['exact'],0)
        self.assertEqual(report['runs']['bf16_shift_addmm']['exact'],0)

    def test_nan_sign(self):
        import compare
        data=compare.compare(ROOT)
        self.assertEqual(data,json.loads((HERE/'comparison.json').read_bytes()))

    def test_logic(self):
        ref=oracle.reference(ROOT)
        self.assertEqual(ref,json.loads((HERE/'oracle.json').read_bytes()))


if __name__=='__main__':
    main()
