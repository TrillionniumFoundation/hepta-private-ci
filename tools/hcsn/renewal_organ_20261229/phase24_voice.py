"""Six-frame sound drives through the unchanged eight-step HIA object."""
from pathlib import Path
from hashlib import sha256
import json,time,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import history_voice_infer as v
from phase24_run import Phase,sha,need,ELF
import numpy as np
def stamp(a):return sha(a.astype('<i4').tobytes())
def main(elf,source):
    tic=time.monotonic()
    need(sha(Path(v.__file__).read_bytes())=='27392b611909eb2b6e7bc353e25d2ca728a36bbca507363e382f05d510ac4479')
    need(sha(source.read_bytes())=='924c1a82be310ee4bcb47ad61614b0e764b9b288ffa51da0fead43a8cec5e60c')
    kernel=Phase(elf)
    x=np.fromfile(source,dtype='<f4').reshape(4620,6,16)
    a=v.phonetic_drive(x)
    b=v.phonetic_drive(x.astype(float))
    proof=dict(diagnostic=stamp(a),actual=stamp(b),distinct=int((a!=b).sum()),
               examples=int((a!=b).reshape(len(a),-1).any(1).sum()),largest=int(abs(a-b).max()))
    impl=v.bank
    ref=v.inference(x)
    log={True:sha256(),False:sha256()}
    counts={True:0,False:0}
    def run(seq,feedback):
        truth=impl(seq,feedback)
        allout=b''.join(kernel.run(row+[[0,0],[0,0]],feedback) for row in seq.tolist())
        actual=np.frombuffer(allout,dtype='<i8').reshape(len(seq),8,24,4)[:,:6,:,2:]
        need(np.array_equal(truth,actual))
        counts[feedback]+=len(seq)
        if len(seq)>1 and len(seq)!=1080:
            log[feedback].update(actual.astype('<i4').tobytes())
        return actual
    v.bank=run
    try:result=v.inference(x)
    finally:v.bank=impl
    need(set(result)==set(ref) and all(np.array_equal(result[k],ref[k])for k in ref))
    tag=lambda y:'enabled' if y else 'silent'
    return dict(drives=proof,tensors={tag(k):o.hexdigest()for k,o in log.items()},
        forwards={tag(k):z for k,z in counts.items()},integers=sum(counts.values())*6*48,
        predictions={k:sha(vv.tobytes())for k,vv in result.items()},source=sha(Path(__file__).read_bytes()),
        elf=ELF,weights=sha(kernel.weights),seconds=time.monotonic()-tic)
if __name__=='__main__':print(json.dumps(main(*map(Path,sys.argv[1:])),indent=1,sort_keys=True))
