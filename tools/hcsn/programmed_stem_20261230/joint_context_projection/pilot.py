"""Fixed grids on previously scored material only."""
from pathlib import Path
import json,sys,tempfile,subprocess
D=Path(__file__).resolve().parent
R=D.parent/'joint_context_rank'
sys.path.insert(0,str(R))
import score
from score import h,check,sha,run,design

def prepare(work,t):
    raw=check(R/'SHA256SUMS','6b1d02f03e74f81e6b5f041d082b040ef0bf52cc226c0b862d59b6b895887284')
    for line in raw.decode().splitlines():
        ref,name=line.split()
        assert name==Path(name).name
        check(R/name,ref)
    score.seal()
    project,body=design.prepare(work,t)
    return project,body.split('struct Forecast')[0]+(D/'pool.rs').read_text()
def main(work,out):
    with tempfile.TemporaryDirectory(dir=work/'joint_context_projection') as tmp:
        stage=Path(tmp)
        _,src=prepare(work,stage)
        np=h.inputs.np
        design.build(stage,src+(D/'sample.rs').read_text(),'sample')
        report=dict(fields=['selected','wins','losses','nll_ratio','brier_ratio','nll_forward','brier_forward','nll_reverse','brier_reverse'])
        for ix,label in enumerate('ABCDEF'):
            if ix<4:
                name='REGISTER.json' if ix<2 else 'FOLLOWUP_REGISTER.json'
                book=json.loads((R/name).read_bytes())
                plan=book['streams'][ix%2]
                seq=score.stream(work,book,plan)
            else:
                plan=h.REG['streams'][ix%2]
                seq=h.stream(work,plan)
            response=subprocess.run([stage/'sample'],input=seq,stdout=subprocess.PIPE,cwd=stage,timeout=300,check=True)
            data=np.frombuffer(response.stdout,'<f8').reshape(-1,23)
            starts=np.array([s['t'] for s in plan['pieces']])
            walls=np.isin(data[:,0],(starts[:,None]+np.arange(8)).ravel())
            grid={}
            for voter in ('both','four','all'):
                votes=(data[:,8]*data[:,9]>0 if voter=='both' else data[:,9]>0 if voter=='four' else data[:,0]>=0)
                for cut in [.15,.20,.25,.30,.35,.4,.5,1.]:
                    for ratio in [0.,.25,.5,.75]:
                        take=votes&(data[:,5]<=cut)&(data[:,6]>=ratio*data[:,5])
                        v=data[take]
                        grid[f'{voter}_{cut}_{ratio}']=[len(v),int(v[:,1].sum()),int(v[:,2].sum()),*np.round(v[:,[14,15,17,18,20,21]].sum(axis=0),7).tolist()]
            report[label]=dict(n=len(data),trace=sha(response.stdout),grid=grid,
                     splice_wins=int(data[walls,1].sum()),multi_pooled=int((data[:,11]>2).sum()))
            print(label,grid['both_1.0_0.0'],flush=True)
        run.write(out,'PILOT.json',report)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    main(*[Path(a).resolve() for a in sys.argv[1:]])
