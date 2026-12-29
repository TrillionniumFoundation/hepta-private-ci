"""Width-only replay of the frozen causal experiment with byte-exact real tensors."""
import argparse
import ctypes as ct
import inspect
import json
from pathlib import Path
import resource
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'learn_delay_20261229'
sys.path.insert(0,str(OLD))
from delay import check,sha,np
import delay
import check_native

PINS={
  '0.1B':(1024,24,'d3968a3fe59cae347683c3e441c0467b9b0d0de8e66408de8850ff232b1c2a66'),
  '0.5B':(2048,30,'926795d0a9d531885b2dcce9ab1598a4a5b6fe4155bc153e0a9edc6e9aee2be6'),
  '1B':(2560,38,'63d28cdb5316bd98f942b9cd0a9619130d3e473733ea17a0f5805d1dc8364700')
}
CODE={'delay.py':'fccf99cf3eaec38fae036c087c3e137357ca0064d1f54f05c4d0acc8b09fe6ee',
      'delayed.cpp':'6153ea4b88186027871ba061215e3682b3238c71b198316fc7bfa4407af2e16a',
      'check_native.py':'7f32883533302e8a7fbb73d9f1b0bdbb2c0016c9072d3c6d535b04ebf086ce41'}


def cache(path,size,dll):
    from tools.hcsn.stem_host_20261228.model import Stem
    roll=dll.substitute
    roll.argtypes=[ct.c_void_p,ct.c_void_p,ct.c_void_p,ct.c_int,ct.c_int,ct.c_int]
    roll.restype=None

    class Compact(Stem):
        def __init__(self):
            super().__init__(path,size,'first')
            n=self.width
            with np.load(self.root/'factors.npz',allow_pickle=False) as bank:
                mat=bank['basis']
            self.cores={'drive':(.08*(.25*mat).astype('<f4')),
                        'time':(.16*(.125*mat[:,::-1]).astype('<f4')),
                        'gate':(.2*(.125*mat).astype('<f4'))}
            self.cores={name:np.ascontiguousarray(a,dtype='<f4') for name,a in self.cores.items()}
            rows=np.arange(8)
            signs=1-2*(rows%2)
            lanes=rows//2
            self.corr={'drive':np.ascontiguousarray(.4*signs[:,None]*mat[:,lanes].T*4/(n**.5),dtype='<f8'),
                       'time':np.ascontiguousarray(4*mat[:,4+lanes].T*4/(n**.5),dtype='<f8')}
            self.known={}
            self.out_weight=None
            self.checked=set()

        def material(self,j,k):
            n=self.width
            r,c={'drive':(17*j+1,31*j+3),'time':(29*j+5,-11*j),'gate':(37*j+7,23*j+9)}[k]
            out=np.empty((n,n),dtype='<f4')
            correction=self.corr.get(k)
            roll(out.ctypes.data,self.cores[k].ctypes.data,
                 correction.ctypes.data if correction is not None else None,n,r%n,c%n)
            return out

        def tensor(self,key):
            first=key not in self.checked
            if first:
                original=super().tensor(key)
                self.checked.add(key)
            if key.startswith('blocks.') and key.endswith('.weight') and key not in self.edited:
                _,index,k,_=key.split('.')
                if k=='out':
                    if self.out_weight is None:
                        self.out_weight=original
                    arr=self.out_weight
                else:
                    arr=self.material(int(index),k)
            else:
                if first:
                    self.known[key]=original
                arr=self.known[key]
            if first:
                check(arr.shape==original.shape and arr.dtype==original.dtype and
                      np.array_equal(arr.view('<u4'),original.view('<u4')),key+' exact restoration')
            else:
                self.used.add(key)
                if key in self.edited:
                    self.modified.add(key)
                if self.stream_hash is not None:
                    self.stream_hash.update(arr.data)
            arr.flags.writeable=False
            return arr

    return Compact()


def change(source,old,new,count=1):
    check(source.count(old)==count,'adaptation site '+old)
    return source.replace(old,new)


def run(repo,path,size):
    for filename,pin in CODE.items():
        check(sha((OLD/filename).read_bytes())==pin,'source drift')
    width,layers,parent=PINS[size]
    count=16+8*layers
    algorithm=inspect.getsource(delay.evaluate)
    algorithm=change(algorithm,'==208','=='+str(count),2)
    algorithm=change(algorithm,'1025',str(width+1),2)
    algorithm=change(algorithm,'(24,2,92)',f'({layers},2,92)')
    algorithm=change(algorithm,'4100',str(4*(width+1)))
    worker=change(inspect.getsource(check_native.Worker),'1025',str(width+1),2)
    cpp=change((OLD/'delayed.cpp').read_text(),'W=1024','W='+str(width))
    cpp=change(cpp,'        A<A<Row,6>,92> writes{};','        static A<A<Row,6>,92> writes{};')
    # Change only dimensions and static storage. The original scoring functions
    # and the holdout protocol are shared exactly, with their sources pinned.
    sys.path.insert(0,str(repo.resolve()))
    with TemporaryDirectory() as folder:
        trial=Path(folder)
        native=trial/'native.cpp'
        binary=trial/'check'
        shared=trial/'restore.so'
        native.write_text(cpp)
        for cmd in [['-shared','-fPIC',str(HERE/'roll.cpp'),'-o',str(shared)],
                    [str(native),'-o',str(binary)]]:
            subprocess.run(['g++',*check_native.FLAGS,*cmd],check=True)
        model=cache(path,size,ct.CDLL(str(shared)))
        check(model.expected==parent and model.layers==layers and model.width==width,'identity')
        ns={**vars(delay),'PARENT':parent,'cache_model':lambda directory:model}
        exec(compile(algorithm,'frozen-dimension-adaptation','exec'),ns)
        port=dict(vars(check_native))
        exec(compile(worker,'frozen-width-adaptation','exec'),port)
        with subprocess.Popen([str(binary)],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
            reader=port['Worker'](proc)
            try:
                result=ns['evaluate'](repo,path,reader)
            finally:
                if proc.poll() is None:
                    proc.kill()
        check(model.checked==set(model.tensors) and reader.next==47,'complete')
        check(reader.nscalar==1472*6*(width+1),'C++ candidate bytes')
    if size=='0.1B':
        check(result==json.loads((delay.OUT/'RESULT.json').read_bytes()),'frozen 0.1B')
    return dict(size=size,root=parent,checked_tensors=count,matched_parameters=reader.nscalar,
                native_simple_peak=max(reader.comparators),native_steps=reader.next,
                cpp=sha(cpp.encode()),evaluation_source=sha(algorithm.encode()),worker=sha(worker.encode()),
                replay=result)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('weights',type=Path)
    p.add_argument('size',choices=PINS)
    a=p.parse_args()
    start=time.monotonic()
    raw=run(a.repo,a.weights,a.size)
    print(json.dumps(raw,indent=2,sort_keys=True))
    print(json.dumps(dict(size=a.size,peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                          seconds=round(time.monotonic()-start,4))),file=sys.stderr)
