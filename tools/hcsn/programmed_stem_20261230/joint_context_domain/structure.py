"""Assemble the old frozen executables and the domain intervention in a private scratch directory."""
from pathlib import Path
import tempfile,sys,json,time,resource,subprocess
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import pilot_domain as profile
from pilot_domain import h,sha,R,P,run,check,design
import bench
import judge
import streams
ARMS='pool near growing share10 unbound_s bounded_s group union majority unanimous uncapped geometric two online'.split()
FIELDS='t elapsed_us after_sample_us rss_kib peak_kib inline_bytes queue_bytes rows pairs capacity logical_bytes serial_bytes near_raw_rows near_raw_pairs near_kn_rows near_kn_pairs full_raw_rows full_raw_pairs full_kn_rows full_kn_pairs'.split()
def build(work,t):
    projection,base=profile.prepare(work,t)
    src=base.replace('const WIDTH: usize = 48;', 'const WIDTH: usize = 117;')
    design.build(t,src+(P/'controller.rs').read_text(),'project')
    with (t/'kn.rs').open('a') as f:f.write((D/'memory.rs').read_text())
    design.build(t,src.split('struct ProposalSet')[0]+(D/'domain.rs').read_text(),'domain')
    return projection

def evaluate(t,seq,mode,np):
    start=time.monotonic()
    begin=resource.getrusage(resource.RUSAGE_CHILDREN)
    with tempfile.TemporaryFile(dir=t) as f:
        subprocess.run([t/'domain',mode],input=seq,cwd=t,stdout=f,check=True,timeout=850)
        size=f.tell()
        assert size==len(seq)*117*8
        stats=np.memmap(f,mode='r',dtype='<f8',shape=(len(seq),117))
    end=resource.getrusage(resource.RUSAGE_CHILDREN)
    probe=[dict(zip(FIELDS,map(int,line.split()),strict=True))for line in (t/'volumes.dat').read_text().splitlines()]
    return stats,dict(seconds=time.monotonic()-start,cpu_s=end.ru_utime+end.ru_stime-begin.ru_utime-begin.ru_stime,
                    output_bytes=size,observations=probe)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    work=Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(dir=work/'joint_context_domain') as tmp:
        stage=Path(tmp)
        build(work,stage)
        bench.np=np=h.inputs.np
        seq=profile.prior(work,0)[1][:32768]
        raw,cost=evaluate(stage,seq,'control',np)
        prior,_=bench.evaluate(stage,seq,'control')
        assert np.array_equal(prior[:,np.r_[0:18,21:24]],raw[:,:21])
        print('old A verified',len(seq),cost['observations'][-1]['serial_bytes'])
