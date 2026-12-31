"""Build the pre-registered fusion with the previous reader, and run an old-stream smoke check."""
from pathlib import Path
import sys,subprocess,tempfile,time
D=Path(__file__).resolve().parent
OLD=D.parent/'joint_context_copy'
sys.path.insert(0,str(OLD))
import resume
old=resume.bench.engine
run=old.run
inputs=resume.inputs
check=old.check
sha=old.sha
ARMS=old.ARMS+'mean anchor global local trust chain fusion'.split()
COST='issue_ns settle_ns peak_pairs inline_bytes key_size pair_size ring_capacity tables_capacity'.split()
def build(root,temp):
    for row in check(OLD/'SHA256SUMS','5414be6be3dc42afc0e957b7c9d05e3a4e296e7dc7b6936b7a341c7ad36fb310').decode().splitlines():
        digest,name=row.split()
        assert Path(name).name==name
        check(OLD/name,digest)
    old.build(root,temp)
    original=(temp/'readout.rs').read_text()
    prefix,_=original.split('fn restore(')
    (temp/'fusion.rs').write_text(prefix+(D/'fusion.rs').read_text())
    subprocess.run(['rustc','--edition','2024','-C','opt-level=3','-C','overflow-checks=on','-A','dead_code','fusion.rs','-o','fused'],cwd=temp,check=True)
    return inputs.np

def invoke(temp,seq,kind):
    np=inputs.np
    begin=time.monotonic()
    with tempfile.TemporaryFile(dir=temp)as f:
        subprocess.run([temp/'fused',kind],input=seq,cwd=temp,check=True,timeout=600,stdout=f)
        assert f.tell()==len(seq)*98*8
        data=np.memmap(f,mode='r',dtype='<f8',shape=(len(seq),98))
    cost=dict(zip(COST,map(int,(temp/'fusion_cost').read_text().split()),strict=True))
    cost['seconds']=time.monotonic()-begin
    return data,cost
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable checks')
    root=Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(dir=root/D.name)as tmp:
        temp=Path(tmp)
        np=build(root,temp)
        seq=old.old()[0][:8192]
        a,stats=invoke(temp,seq,'control')
        b,_=old.evaluate(temp,seq,'control')
        assert np.array_equal(a[:,:55],b)
        print(stats,flush=True)
