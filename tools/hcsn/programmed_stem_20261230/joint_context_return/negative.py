"""Post hoc stress test on fixed binary distributions embedded into the 256-way output."""
import json,tempfile,subprocess,sys
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import harness

def test():
    src=harness.seal()
    original=(D/'patch.rs').read_text()
    pricing=original.split('impl State')[0]+original[original.index('fn moved'):original.index('fn emit')]
    data={}
    with tempfile.TemporaryDirectory() as dirname:
        d=Path(dirname)
        (d/'route.rs').write_bytes((harness.OLD/'route.rs').read_bytes())
        test='#![allow(dead_code)]\nmod kn { pub type Law=[f64;256]; }\nuse kn::Law;\nmod route;\n'
        (d/'binary.rs').write_text(test+pricing+(D/'binary.rs').read_text())
        subprocess.run(['rustc','--edition','2024','-C','opt-level=3','-C','overflow-checks=on','binary.rs'],cwd=d,check=True)
        for row in subprocess.check_output([d/'binary'],cwd=d,timeout=80).decode().splitlines():
            name,*params=row.split('|')
            n,delta,changed,total,paused,cap,gap,excess=map(json.loads,params)
            assert max(changed[1:])==0 and gap<1e-11 and excess<1e-9
            data[name]=dict(n=n,delta_nll_brier=delta,changed_first=changed,sum_delta=total,
                          paused=paused,budget_limited=cap,max_bound_gap=gap,max_budget_excess=excess)
        assert data['tie']['paused']==16 and data['tie']['changed_first'][0]==16
        assert data['known']['delta_nll_brier'][0][0]>10000 and data['known']['delta_nll_brier'][2][0]<=4.0000001
    return dict(source=src,cases=data)

if __name__=='__main__':
    if not __debug__:raise RuntimeError
    print(json.dumps(test(),sort_keys=True,indent=1))