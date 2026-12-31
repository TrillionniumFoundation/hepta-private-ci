"""Exercise the prefix hit credit with deliberately hostile outcomes derived from the old A input."""
import sys,subprocess,tempfile
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import score
from score import design,h,run,sha
def test(work,out):
    with tempfile.TemporaryDirectory(dir=work/'joint_context_rank') as t:
        stage=Path(t)
        score.build(work,stage)
        score.np=h.inputs.np
        old=h.stream(work,h.REG['streams'][0])
        top=(stage/'switch.rs').read_text().split('fn main()')[0]
        design.build(stage,top+(D/'stress.rs').read_text(),'stress')
        r=subprocess.run([stage/'stress'],input=old,cwd=stage,capture_output=True,check=True,timeout=600)
        count,changed,empty,dual,free=map(int,r.stderr.split())
        assert len(r.stdout)==len(old)
        assert sum(a!=b for a,b in zip(old,r.stdout))==changed
        archive,_=score.evaluate(stage,r.stdout,'control')
        scores=archive[:,:39].copy().reshape(-1,13,3)
        scores[:,:,2]=scores[:,:,2]==score.np.frombuffer(r.stdout,'u1')[:,None]
        accounts=score.inspect_loss(archive,scores)
        assert accounts['dual']['totals'][2]==dual-16 and accounts['dual_free']['totals'][2]==free-16
        assert (not empty and dual>0) or (empty and dual==0)
        run.write(out,'STRESS.json',dict(source='previous-A',n=len(old),digest=sha(r.stdout),opportunities=count,
                    altered=changed,empty_after=empty,accounts=accounts))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    test(*[Path(x).resolve() for x in sys.argv[1:]])
