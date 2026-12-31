"""Assemble the frozen baseline with the bounded readouts and replay the old failure first."""
from pathlib import Path
import json,hashlib,sys,subprocess,tempfile,time
D=Path(__file__).resolve().parent
OLD=D.parent/'joint_context_domain'
PREV=D.parent/'joint_context_return'
sys.path.insert(0,str(PREV))
import harness as h
from harness import check,sha,run
STOPS=[32768,131072]
ARMS='share10 copy field lexical no_scope no_cursor wide dictionary attention gated_attention'.split()
PROBE='hard_reads_ns dictionary_ns attention_ns field_write_ns history_write_ns peak_assignments peak_tokens peak_keys entry_size field_inline pair_size kernel_size memory_inline dictionary_pair'.split()
def check_old():
    table=check(OLD/'SHA256SUMS','ca16b70fa4aa6e76e16bf59c5a7a5a0045b0ab64dc5cbc7d21498645b541c2a3')
    for line in table.decode().splitlines():
        digest,name=line.split()
        assert name==Path(name).name
        check(OLD/name,digest)
    h.seal()
def old():
    data=(OLD/'VALUES.txt').read_bytes().splitlines()
    seq=b''.join(b'token = '+w+b'        token = '+w+b'       \n' for w in data)
    assert sha(seq)==json.loads((OLD/'REGISTER.json').read_bytes())['streams']['fresh']['stream_sha256']
    items=[dict(mode='legacy',source=64*k+8,target=64*k+40,gap=32,width=16)for k in range(len(data))]
    return seq,items
def build(work,temp):
    check_old()
    projection=h.build(work,temp)
    base=(temp/'main.rs').read_text().split('const CREDIT:')[0]
    (temp/'readout.rs').write_text(base+(D/'field.rs').read_text()+(D/'runtime.rs').read_text())
    subprocess.run(['rustc','--edition','2024','-C','opt-level=3','-C','overflow-checks=on','-A','dead_code','readout.rs','-o','reader'],check=True,cwd=temp)
    return projection
def evaluate(stage,seq,mode):
    np=h.inputs.np
    start=time.monotonic()
    with tempfile.TemporaryFile(dir=stage) as file:
        subprocess.run([stage/'reader',mode],cwd=stage,input=seq,stdout=file,check=True,timeout=800)
        assert file.tell()==len(seq)*55*8
        result=np.memmap(file,mode='r',dtype='<f8',shape=(len(seq),55))
    stats=dict(zip(PROBE,map(int,(stage/'cost').read_text().split()),strict=True))
    stats.update(wall_s=time.monotonic()-start)
    return result,stats
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable checks')
    work=Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(dir=work/'joint_context_copy') as tmp:
        temp=Path(tmp)
        build(work,temp)
        a=old()[0]
        out,_=evaluate(temp,a,'control')
        np=h.inputs.np
        y=np.frombuffer(a,'u1')
        for j,name in enumerate(ARMS):
            b=(out[:,j*5+2]==y).reshape(-1,64)
            print(name,*[int(v) for x in (b[:,8:24],b[:,40:56]) for v in (x.sum(),x.all(axis=1).sum())])
