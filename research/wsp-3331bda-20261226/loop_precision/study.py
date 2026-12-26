"""Small development slice, then a disjoint training-only comparison."""
from execution import (Runner,DEFAULT,MODES,DATA,source,csv_rows,verify,base,w_hash,
                       PINS,PINS_LOCAL,digest,np,json,time,Path,HERE,Counter,sys)
from concurrent.futures import ProcessPoolExecutor
import hashlib

DEVELOP = tuple(k for k in MODES if not k.endswith('_raw'))
CONFIRM = ('b_shift','b_square_center','b_gauge','h_shift','h_gauge')


def trial(task):
    root,mode,records=task
    t=time.process_time()
    model=Runner(root,mode)
    generic,_=source(root)
    cpu=time.process_time()-t
    count=Counter(n=0,shortest=0,tie=0,valid=0,exact=0,score_overflow=0,
                  nonfinite_state=0,nonfinite_output=0,cap=0)
    flags=[]
    stamp=hashlib.sha256()
    loops=[]
    for q,label in records:
        ans,i,status=model.solve(q)
        count['n']+=1
        if status=='ok':
            checks,_=verify(q,ans,30)
            assert tuple(generic.maze_check(q,ans,30))==checks
            count['valid']+=int(checks[0])
            count['shortest']+=int(checks[1])
            count['tie']+=int(checks[2])
        else:
            count[status]+=1
        count['exact']+=int(label==ans)
        flags.append(str(int(label==ans)))
        stamp.update(ans.encode('ascii'))
        count['cap']+=int(i==1800)
        loops.append(i)
    return dict(geometry=model.report,counts=dict(count),flags=''.join(flags),
                output=stamp.hexdigest(),loops=loops,init_cpu_s=cpu,
                evaluation_cpu_s=time.process_time()-t-cpu)


def run(root):
    items=csv_rows(root,'train')
    dev=tuple(items[:4])
    later=tuple(items[24:36])
    assert len(set(q for q,a in dev+later))==16
    start=time.perf_counter()
    sealed=digest(b''.join([p.read_bytes() for p in (HERE/'PROTOCOL.md',
                        HERE/'execution.py',HERE/'study.py')]))
    audit={}
    development,confirm={},{}
    with ProcessPoolExecutor(2) as pool:
        jobs=[(root,k,dev if k in DEVELOP else ()) for k in MODES]
        for k,res in zip(MODES,pool.map(trial,jobs),strict=True):
            audit[k]=res.pop('geometry')
            if k in DEVELOP:
                development[k]=res
        for name in ('b_gauge','h_gauge'):
            c=audit[name]['counts']
            assert c['onehot']==c['unique']==3600 and not c['pos_inf']+c['neg_inf']
            assert development[name]['counts']['exact']==4
        jobs=[(root,k,later) for k in CONFIRM]
        for k,res in zip(CONFIRM,pool.map(trial,jobs),strict=True):
            assert res.pop('geometry')==audit[k]
            confirm[k]=res
    assert w_hash(base(root))==audit['fp32']['weights']
    return dict(commit=PINS['commit'],dataset_sha256=DATA['train'],source_sha256=PINS_LOCAL,
                maze_npz_sha256=PINS['sha256']['weights/networks/maze.npz'],seal=sealed,
                modes=audit,development=dict(indices=list(range(4)),runs=development),
                confirmation=dict(indices=list(range(24,36)),runs=confirm),
                numpy=np.__version__,wall_s=time.perf_counter()-start,workers=2)


if __name__=='__main__':
    root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else DEFAULT
    print(json.dumps(run(root),allow_nan=False,sort_keys=True,indent=2))
