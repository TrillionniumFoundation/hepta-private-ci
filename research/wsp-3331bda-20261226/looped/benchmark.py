"""Verification harness for the original maze weights, grid and full runners."""
import os
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[key]='1'
from pathlib import Path
import csv,sys,hashlib,time,json,statistics,importlib,platform
from collections import Counter,deque
from concurrent.futures import ProcessPoolExecutor
import numpy as np

HERE=Path(__file__).resolve().parent
PINS=json.loads((HERE/'pins.json').read_bytes())
DATA={'test':'5120d52088fb3f8036e62e90103808a79ba58847d8601f9451f40991b0903a62',
      'train':'25f9e39b5aee16967da41ba63b2d1d75cf608c2360d8a1419d827f9859dbafa0'}
def digest(b):
    return hashlib.sha256(b).hexdigest()

def csv_rows(path,split):
    f=path/(split+'.csv')
    assert digest(f.read_bytes())==DATA[split]
    with f.open(newline='') as fp:
        data=list(csv.DictReader(fp))
    assert len(data)==1000
    return [(t['question'],t['answer']) for t in data]

def source(root):
    for f in ('weights/run.py','weights/run_grid.py','weights/networks/maze.json','weights/networks/maze.npz'):
        assert digest((root/f).read_bytes())==PINS['sha256'][f]
    sys.path.insert(0,str(root/'weights'))
    import run,run_grid
    for mod in run,run_grid:
        assert Path(mod.__file__).resolve().parent==(root/'weights').resolve()
    return run,run_grid

def neighbors(i,n):
    r,c=divmod(i,n)
    if r<n-1: yield i+n
    if c: yield i-1
    if c<n-1: yield i+1
    if r: yield i-n

def distances(q,n):
    assert len(q)==n*n and set(q)<=set('SG #') and q.count('S')==q.count('G')==1
    goal=q.index('G')
    d={goal:0}
    todo=deque([goal])
    while todo:
        i=todo.popleft()
        for j in neighbors(i,n):
            if j not in d and q[j]!='#':
                d[j]=d[i]+1
                todo.append(j)
    return d

def verify(q,a,n):
    d=distances(q,n)
    i=q.index('S')
    length=d[i]
    ref=list(q)
    while d[i]:
        i=next(t for t in neighbors(i,n) if d.get(t)==d[i]-1)
        if d[i]:
            ref[i]='o'
    compatible=len(a)==len(q) and all(x==y or x==' ' and y=='o' for x,y in zip(q,a))
    marked={j for j,ch in enumerate(a) if ch in 'oSG'}
    # Follow the single unvisited neighbor, rejecting branches and unvisited fragments.
    pos=q.index('S')
    seen={pos}
    valid=compatible
    while valid and pos!=q.index('G'):
        points=set(neighbors(pos,n))&marked
        choices=points-seen
        if len(points)!=(1 if len(seen)==1 else 2) or len(choices)!=1:
            valid=False
            break
        pos=choices.pop()
        seen.add(pos)
    valid=valid and seen==marked and len(set(neighbors(pos,n))&marked)==1
    return (valid,valid and len(seen)==length+1,a==''.join(ref)),length

def init(root,mode):
    global generic,grid,weights,method
    generic,grid=source(root)
    method=mode
    weights=generic.load('maze') if mode=='full' else grid.load()

def solve(q):
    start=time.perf_counter()
    if method=='full':
        io=weights['cfg']['io']
        ids=generic.generate(weights,generic.prompt('maze',io,q))
        a=generic.answer('maze',io,ids).replace('\n','')
        cycles=generic.loops(weights['cfg']['loops'],900,900)
    else:
        rows=[q[j:j+30] for j in range(0,900,30)]
        out,cycles=grid.solve(weights,rows)
        a=''.join(out)
    elapsed=time.perf_counter()-start
    checks,length=verify(q,a,30)
    assert tuple(generic.maze_check(q,a,30))==checks
    return a,cycles,length,checks,elapsed

def execute(root,folder,mode,workers):
    if not __debug__:
        raise RuntimeError('enable checks')
    start=time.perf_counter()
    split='test' if mode=='test' else 'train'
    items=csv_rows(folder,split)[:1000 if mode=='test' else 8]
    codes=hashlib.sha256()
    count=Counter()
    failures=[]
    times=[]
    steps=[]
    lengths=[]
    comparisons=[]
    if mode=='full':
        _,window=source(root)
        mat=window.load()
    with ProcessPoolExecutor(workers,initializer=init,initargs=(root,mode)) as pool:
        for i,res in enumerate(pool.map(solve,(x for x,_ in items),chunksize=1)):
            a,steps_i,length,(valid,shortest,tie),elapsed=res
            q,known=items[i]
            assert len(a)==900
            codes.update(a.encode())
            count.update(n=1,valid=int(valid),shortest=int(shortest),tie=int(tie),exact=int(a==known))
            if not (valid and shortest and tie and a==known):
                failures.append(i)
            steps.append(steps_i)
            lengths.append(length)
            times.append(elapsed)
            if mode=='full':
                rows=[q[j:j+30] for j in range(0,900,30)]
                fast,k=window.solve(mat,rows)
                comparisons.append(dict(index=i,fast_steps=k,same=''.join(fast)==a))
            if (i+1)%50==0 or mode=='full':
                print(mode,i+1,dict(count),round(time.perf_counter()-start,2),file=sys.stderr,flush=True)
    def desc(values):
        return dict(min=min(values),max=max(values),median=statistics.median(values),mean=statistics.mean(values))
    summary=dict(split=split,commit=PINS['commit'],csv=DATA[split],source=digest(Path(__file__).read_bytes()),
         mode=mode,python=platform.python_version(),numpy=np.__version__,workers=workers,
         n_unique=len(set(x[0] for x in items)),counts=dict(count),output=codes.hexdigest(),
         exceptional_indices=failures,loops=desc(steps),lengths=desc(lengths),
         all_wall_seconds=time.perf_counter()-start,single_wall_seconds=desc(times),
         comparisons=comparisons)
    return summary
if __name__=='__main__':
    root,data,mode,workers=sys.argv[1:]
    assert mode in ('test','full')
    print(json.dumps(execute(Path(root).resolve(),Path(data).resolve(),mode,int(workers)),sort_keys=True))
