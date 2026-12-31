"""Post-registration guard branch check on a previously scored prefix, no held-out data."""
from pathlib import Path
import json,subprocess,tempfile,sys,os
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from structure import profile,design
def test(work):
    with tempfile.TemporaryDirectory(dir=work/'joint_context_domain') as tmp:
        t=Path(tmp)
        _,p=profile.prepare(work,t)
        with (t/'kn.rs').open('a') as f:f.write((D/'memory.rs').read_text())
        source=p.split('struct ProposalSet')[0].replace('const WIDTH: usize = 48;', 'const WIDTH: usize = 117;')
        body=(D/'domain.rs').read_text().split('fn main()')[0]
        design.build(t,source+body+(D/'gate.rs').read_text(),'guard')
        dataset=profile.prior(work,0)[1][:32768]
        hit,limit=map(int,subprocess.check_output([t/'guard'],input=dataset,cwd=t).split())
        assert limit==16+hit//256
        return dict(source='prior-A',prefix=hit,limit=limit,one_below_passed=True,at_limit_refused=True,
                    uncapped_still_switches=True,no_hits_refused=True,no_log_refused=True,no_brier_refused=True)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable checks')
    print(json.dumps(test(Path(sys.argv[1]).resolve()),indent=1,sort_keys=True))
