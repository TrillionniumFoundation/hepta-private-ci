"""Diagnostics only on the previously scored six novels. No fresh register accepted."""
from pathlib import Path
import os,sys,json,subprocess,tempfile
D=Path(__file__).resolve().parent
PREV=D.parent/'joint_context_return'
sys.path.insert(0,str(PREV))
import harness as h
from harness import check,sha,run

def prepare(work,stage):
    check(PREV/'SHA256SUMS','f01190cc3572491e5ae11518b7cf8207e4f483ceb22b328bbfced7181bd293ad')
    h.seal()
    os.environ['TMPDIR']=tempfile.tempdir=str(stage)
    project=h.build(work,stage)
    main=(stage/'main.rs').read_text()
    (stage/'kn.rs').open('a').write((D/'support.rs').read_text())
    return project,main

def build(stage,src,name):
    (stage/(name+'.rs')).write_text(src)
    subprocess.run(['rustc','--edition','2024','-C','opt-level=3','-C','overflow-checks=on','-A','dead_code',name+'.rs','-o',name],cwd=stage,check=True)

def probe(stage,work,plan):
    seq=h.stream(work,plan)
    out=subprocess.run([stage/'probe'],input=seq,cwd=stage,capture_output=True,timeout=360,check=True)
    np=h.inputs.np
    row=np.frombuffer(out.stdout,'<f8').reshape(-1,23)
    t=row[:,21].astype(int)
    y=np.frombuffer(seq,'u1')[t]
    joins=np.unique(np.concatenate([s['t']+np.arange(8) for s in plan['pieces']]))
    good=~np.isin(t,joins)
    new=(row[:,22]==1)&good
    leader=row[:,6]==y
    would=row[:,7]==y
    flip=row[:,20]==1
    fixed=row[:,8]==y
    assert np.all(np.diff(t)>0)
    assert not np.any(leader&new&flip)
    assert not np.any(would&~new&good)
    assert not np.any((np.abs(row[:,3]-1/16)>1.e-12)&flip&((row[:,3]<1/16)!=(row[:,8]==row[:,7])))
    def pair(cond):
        move=cond&flip
        gain=move&would
        cost=move&leader
        return [int(v.sum()) for v in [move,gain&new,cost,(gain&~good),(cost&~good)]]
    def test(k):
        return row[:,k+1]>row[:,k]
    gates={'all':np.ones(len(t),bool),'one':row[:,5]==1,'multi':row[:,5]>1,'shallow':test(9),'short':test(11),
           'near':test(13),'suffix':test(15),'pool':test(17),'aligned':row[:,19]==row[:,7],
           'short_and_shallow':test(9)&test(11),'suffix_and_shallow':test(9)&test(15),
           'shallow_strong':row[:,10]>2*row[:,9],'short_strong':row[:,12]>2*row[:,11]}
    d=[1/16,1/8,1/4,1/2,1.]
    grid={name:[pair(g&(row[:,3]<v)) for v in d] for name,g in gates.items()}
    b=[leader&new,(~flip)&new&~leader,flip&new&would&fixed,flip&new&would&~fixed,flip&new&~would]
    assert np.array_equal(np.sum(b,axis=0),new.astype(int))
    return dict(total=len(seq),familiar=len(row),novel=int(new.sum()),counts=[int(m.sum()) for m in b],
                axes=['threshold','filter'],limits=d,grid=grid,trace=sha(out.stdout),
                previous_loose_hits_change=int(fixed.sum()-leader.sum()),
                potential_beyond_ratio=int((new&~would&(row[:,19]==y)).sum()))

def main(work,out):
    with tempfile.TemporaryDirectory(dir=work/'joint_context_rank') as tmp:
        stage=Path(tmp)
        _,base=prepare(work,stage)
        build(stage,base.split('struct Proposal')[0]+(D/'probe.rs').read_text(),'probe')
        payload={'partitions':['already_correct','old_top_outside_missed','switch_at_1_16','needs_more','outside_rank_missed'],
                 'fields':['sites','new_gains','seen_or_join_losses','join_gains','join_losses']}
        for name,plan in zip('AB',h.REG['streams'],strict=True):
            payload[name]=probe(stage,work,plan)
        run.write(out,'DIAGNOSTIC.json',payload)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    main(*[Path(arg).resolve() for arg in sys.argv[1:]])
