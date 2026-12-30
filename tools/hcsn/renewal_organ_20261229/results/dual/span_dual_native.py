"""Validate and time C17 scalar replay. No writes outside private temporary build."""
from pathlib import Path
import sys,ctypes as native,statistics,tempfile,subprocess,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from span_dual import *

def make(root):
    so=root/'state.so'
    subprocess.run(['cc','-O3','-fno-fast-math','-ffp-contract=off','-std=c17',
      '-Wall','-Wextra','-Werror','-fPIC','-shared',str(Path(__file__).with_name('span_dual.c')),
      '-o',str(so)],check=True)
    lib=native.CDLL(str(so))
    fun=lib.run_dual
    fun.argtypes=[native.c_size_t]+[native.c_void_p]*5+[native.c_int]
    fun.restype=native.c_int
    return fun
def execute(fun,width):
    cell=Store(maps(width))
    weights=np.ascontiguousarray(np.array(cell.maps).T,dtype='f4')
    table=np.vstack([np.column_stack(row)for row in cell.bands])
    assert weights.shape==(17698,5) and table.shape==(325952,2) and table.dtype==np.dtype('f4')
    rng=np.random.default_rng(73390)
    events=rng.integers((0,0,0,0),(21,3,17,4),size=(65536,4),dtype='u1')
    events[:,3]=(events[:,3]==0)
    events[::29,0]=49
    n=len(events)
    y=np.empty(n,dtype='u4');tr=np.empty((n,2),dtype='f4')
    def launch(flag=0,capture=False):
        err=fun(n,events.ctypes.data,y.ctypes.data,tr.ctypes.data if capture else None,
             weights.ctypes.data,table.ctypes.data,flag)
        if err:raise ArithmeticError(err)
    launch(0,True)
    answers=y.copy()
    for j in range(4096):
        gap,cmd,value,denied=map(int,events[j])
        s,i,l,k=cell.operate(gap,(cmd-1 if cmd else None),value,bool(denied))
        assert (s|(i<<5)|(l<<10)|(k<<15))==answers[j]
        assert np.array_equal(cell.state,tr[j])
    launch(1)
    assert np.array_equal(y,answers)
    timings={}
    for mode in (0,1):
        times=[]
        for k in range(9):
            t0=time.process_time_ns();t1=time.perf_counter_ns()
            for j in range(3):launch(mode)
            times.append(((time.process_time_ns()-t0)/(3*n),(time.perf_counter_ns()-t1)/(3*n)))
        timings['explicit'if mode else'fp32']=dict(cpu_ns=statistics.median(x for x,w in times),
            wall_ns=statistics.median(w for x,w in times))
    return dict(events=n,crossed_states=4096,sha=hashlib.sha256(answers.tobytes()).hexdigest(),
        timings=timings,commits=int(((events[:,1]!=0)&(events[:,3]==0)).sum()))
def main():
    assert __debug__
    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)as td:
        fun=make(Path(td))
        return dict(compiler=subprocess.check_output(['cc','--version'],text=True).splitlines()[0],
                    widths={k:execute(fun,k)for k in (1024,2048,2560)})
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,separators=(',',':')))
