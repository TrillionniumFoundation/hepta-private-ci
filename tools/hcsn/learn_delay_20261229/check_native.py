"""C++ receives no future feedback. A checked response precedes every next observation."""
import argparse
from contextlib import contextmanager
from pathlib import Path
import json
import struct
import subprocess
from tempfile import TemporaryDirectory

from delay import HERE,OUT,ARMS,SIMPLE,Q,sha,check,evaluate,np

FLAGS=['-std=c++17','-Wall','-Wextra','-Werror','-O2','-ffp-contract=off']


class Worker:
    def __init__(self,proc):
        self.p=proc
        self.next=0
        self.request=None
        self.nscalar=0
        self.comparators=[]

    def send(self,raw):
        self.p.stdin.write(raw)

    def receive(self,dtype,shape):
        size=int(np.prod(shape))*np.dtype(dtype).itemsize
        data=self.p.stdout.read(size)
        check(len(data)==size,'early native exit')
        return np.frombuffer(data,dtype=dtype).reshape(shape)

    def begin(self,heads):
        self.send(heads.tobytes())

    def step(self,j,bits,hidden,scores):
        check(j==self.next and self.request is None,'next step while response pending')
        self.send(struct.pack('<q',j))
        self.send(np.asarray(bits,dtype='<i8').tobytes())
        self.send(np.asarray(hidden,dtype='<f4').tobytes())
        self.p.stdin.flush()
        reference=self.receive('<i8',(92,28))
        check(np.array_equal(reference,scores),'head arithmetic')
        if j>=31:
            self.request=j
        else:
            self.next+=1

    def issue(self,j,rows,observed,fixed):
        check(j==self.next==self.request,'wrong issued step')
        loaded=self.receive('<f4',(92,6,1025))
        packet=self.receive('<i8',(92,6))
        cheap=self.receive('<f8',(92,3))
        check(loaded.tobytes()==rows.tobytes(),'F32 bytes')
        check(np.array_equal(packet,observed),'posterior Q24')
        for i,k in enumerate(ARMS):
            check(np.array_equal(packet[:,i]/Q,fixed[k]),'wrong readout')
        for i,k in enumerate(SIMPLE):
            check(np.allclose(cheap[:,i],fixed[k],rtol=0.,atol=1e-15),'cheap comparator')
            self.comparators.append(float(abs(cheap[:,i]-fixed[k]).max()))
        self.nscalar+=rows.size
        self.request=None
        self.next+=1

    def finish(self):
        check(self.next==47 and self.request is None and self.nscalar==1472*6*1025,'steps')
        self.p.stdin.close()
        check(self.p.stdout.read()==b'' and self.p.wait(timeout=15)==0,'trailing native bytes')


def cross(repo,weights):
    src=HERE/'delayed.cpp'
    with TemporaryDirectory() as td:
        exe=Path(td)/'delayed'
        subprocess.run(['g++',*FLAGS,str(src),'-o',str(exe)],check=True)
        with subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as p:
            try:
                w=Worker(p)
                replay=evaluate(repo,weights,w)
            finally:
                if p.poll() is None:
                    p.kill()
    old=(OUT/'RESULT.json').read_bytes()
    check(replay==json.loads(old),'result reproduction')
    return dict(source_sha256=sha(src.read_bytes()),flags=FLAGS,reference_sha256=sha(old),
        q24_head_count=w.next*92*28,q24_successors=1472*6,arms=list(ARMS),
        matched_f32_parameters=w.nscalar,matched_f32_bytes=4*w.nscalar,
        simple=list(SIMPLE),simple_peak_difference=max(w.comparators),
        steps_before_target=47,forecasts_before_target=1472,python_result_equal=True,
        full_trunk_in_cpp=False,production=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo',type=Path)
    parser.add_argument('weights',type=Path)
    args=parser.parse_args()
    print(json.dumps(cross(args.repo,args.weights),indent=2,sort_keys=True))
