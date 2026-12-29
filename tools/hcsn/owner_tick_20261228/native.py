"""Compute the physical PRED candidate with HIA and stream-verify every checkpoint byte."""
from pathlib import Path
from hashlib import sha256
import ctypes as ct
import json
import tempfile
import numpy as np
from ..standalone_20261228.hcsn import Model
from .successor import edit


class Native:
    def __init__(self,folder):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        source=Path(__file__).with_name('edit.hepta').read_bytes()
        path=Path(folder)/'child.so'
        built=build_core(assemble_program(source),path,backend='native',kind='shared',
                         foreign_buffer_exports=(('prediction_child',65536),))
        if not built['ok'] or built['artifact_sha256']!=sha256(path.read_bytes()).hexdigest():
            raise ValueError('native build')
        self.report={k:built[k] for k in ('profile','target','core_sha256','artifact_sha256',
                                         'artifact_bytes','machine_text_bytes','implementation_sha256')}
        self.report['source_sha256']=sha256(source).hexdigest()
        self.lib=ct.CDLL(str(path.resolve()))
        self.fn=self.lib.prediction_child
        self.fn.argtypes=(ct.c_void_p,ct.c_uint64)*2+(ct.c_uint64,)
        self.fn.restype=ct.c_uint64

    def apply(self,w,b,successes):
        if (w.shape not in ((1024,),(2048,),(2560,)) or w.dtype!='<f4' or float(b)!=.5
                or type(successes)!=int or not 0<=successes<=4):
            raise ValueError('expected PRED channel')
        src=w.view('<u4').astype('<u8')
        e=(src>>23)&255
        if np.any((e==255)|((e<2)&((src&0x7fffffff)!=0))):
            raise ValueError('requires normal parent and child or signed zero')
        dst=np.empty(len(src)+1,dtype='<u8')
        status=self.fn(src.ctypes.data,src.nbytes,dst.ctypes.data,dst.nbytes,successes)
        if status or dst.max()>0xffffffff:
            raise ArithmeticError('HIA word')
        return dst.astype('<u4').view('<f4')


def process(native,model,expected,output):
    prefix=sha256()
    suffix=[]
    for k in model.tensors:
        data=model.tensor(k)
        if k=='heads.PRED.weight' or suffix:
            suffix.append((k,data))
        else:
            prefix.update(data.data)
    def complete(row):
        h=prefix.copy()
        for name,t in suffix:
            if row is not None and name.startswith('heads.PRED.'):
                t=t.copy()
                if name.endswith('.weight'):
                    t[0]=row[:-1]
                else:
                    t[0]=row[-1]
            h.update(t.data)
        return h.hexdigest()
    if len(suffix)!=10 or complete(None)!=expected:
        raise ValueError('frozen model changed')
    w,b=suffix[0][1],suffix[1][1]
    results=[]
    for s in range(5):
        actual=native.apply(w[0],b[0],s)
        (w1,b1),_=edit((w,b),[1]*s+[0]*(4-s))
        want=np.r_[w1[0],b1[0]]
        if want.tobytes()!=actual.tobytes():
            raise ArithmeticError('F32 mismatch')
        path=output/f'{model.size}.s{s}.f32'
        with path.open('xb') as f:
            f.write(actual.tobytes())
        changed=np.count_nonzero(actual.view('<u4')!=np.r_[w[0],b[0]].view('<u4'))
        results.append(dict(successes=s,patch=sha256(path.read_bytes()).hexdigest(),bytes=path.stat().st_size,
                            weight_sha256=complete(actual),changed=int(changed),bias=float(actual[-1])))
    return dict(size=model.size,base=expected,tensors=len(model.used),rows=results)


def main(models,edits,output):
    output.mkdir(parents=True)
    research=Path(__file__).resolve().parents[3]/'research'
    archive=research/'hcsn_role_contract_20261228/logits.jsonl'
    with tempfile.TemporaryDirectory() as tmp:
        native=Native(tmp)
        results=[]
        for line in archive.read_text().splitlines():
            a=json.loads(line)
            model=Model(models,edits,a['size'],'first')
            results.append(process(native,model,a['weight'],output))
        print(json.dumps(dict(build=native.report,results=results),indent=2,allow_nan=False))


if __name__=='__main__':
    import sys
    main(*map(Path,sys.argv[1:]))
