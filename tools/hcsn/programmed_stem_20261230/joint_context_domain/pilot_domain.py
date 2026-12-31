"""Development exclusively on eight previously scored streams. Keep records in memory."""
from pathlib import Path
import json,sys,subprocess,tempfile
D=Path(__file__).resolve().parent
P=D.parent/'joint_context_projection'
R=P.parent/'joint_context_rank'
sys.path.insert(0,str(P))
import pilot
from pilot import design,sha,run,h,check,score

def prepare(work,stage):
    lock=check(P/'SHA256SUMS','d6e4856ac3381ee1e47e92910d9a429cd6ae73de4a09869eddfaed81c716f754')
    for line in lock.decode().splitlines():
        digest,name=line.split()
        assert name==Path(name).name
        check(P/name,digest)
    return pilot.prepare(work,stage)

def prior(work,k):
    if k<4:
        name='REGISTER.json' if k<2 else 'FOLLOWUP_REGISTER.json'
        reg=json.loads((R/name).read_bytes())
        plan=reg['streams'][k%2]
        return plan,score.stream(work,reg,plan)
    if k<6:
        plan=h.REG['streams'][k%2]
        return plan,h.stream(work,plan)
    reg=json.loads((P/'REGISTER.json').read_bytes())
    plan=reg['streams'][k%2]
    import bench
    return plan,bench.stream(work,reg,plan)

def analyze(work,out):
    with tempfile.TemporaryDirectory(dir=work/'joint_context_domain') as tmp:
        t=Path(tmp)
        _,src=prepare(work,t)
        np=h.inputs.np
        design.build(t,src+(D/'pilot_domain.rs').read_text(),'profiles')
        report=dict(fields=['switches','new_hits','lost','sum_nll','sum_brier','pool_new_missed_by_our_switch'])
        for k,label in enumerate('ABCDEFGH'):
            plan,seq=prior(work,k)
            capture=subprocess.run([t/'profiles'],input=seq,cwd=t,stdout=subprocess.PIPE,check=True,timeout=300)
            data=np.frombuffer(capture.stdout,'<f8').reshape(-1,26)
            y=data[:,23]
            old=data[:,1]==y
            new=data[:,2]==y
            pool=data[:,3]==y
            proper=(data[:,24]==0)&~np.isin(data[:,0],np.array([p['t'] for p in plan['pieces']])[:,None]+np.arange(8))
            tie=(data[:,8]>1)&(data[:,9]>1)
            grid={}
            for voters,test in [('two',tie),('one',data[:,9]>1),('none',old|~old),('majority',((data[:,8:11]>1).sum(axis=1)>=2)),
                                ('all3',tie&(data[:,10]>1)),('old',data[:,3]==data[:,2])]:
                for ratio in [0.,.25,1/3,.5,.625]:
                    for cap in [.25,1/3,.5,1.]:
                        use=test&(data[:,4]<cap)&(data[:,5]>=ratio)
                        grid[f'{voters}-{ratio:.3f}-{cap:.3f}']=[int(use.sum()),int((new&use&proper).sum()),int((old&use).sum()),
                               round(float(data[use,21].sum()),6),round(float(data[use,22].sum()),6),int((pool&~(use&new)&proper).sum())]
            print(label,len(data),int((pool&proper).sum()),flush=True)
            report[label]=dict(grid=grid,n=len(data),trace=sha(capture.stdout),pool_repairable=int((new&pool&proper).sum()),pool_help=int((pool&proper).sum()))
        run.write(out,'PROFILE.json',report)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    analyze(*[Path(s).resolve() for s in sys.argv[1:]])
