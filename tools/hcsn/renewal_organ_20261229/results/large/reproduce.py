"""Private CPU replay from published pins. Invoke with python3 -I -B. No downloads."""
import os,sys,hashlib,argparse,json
from pathlib import Path
os.umask(0o077)
os.environ.update(OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
HERE=Path(__file__).resolve().parent
SIZES={'01':'0.1B','05':'0.5B','1':'1B'}
def require(ok,why):
    if not ok:raise ValueError(why)
def hashfile(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def source(tools):
    clock=HERE.parent/'clock'
    sources=json.loads((clock/'clock_sources.json').read_bytes())['sources']
    sources['direct_stem_20261227/upstream/model.py']=[None,'3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3',None]
    for rel,(_,pin,_)in sources.items():
        require(hashfile(tools/'hcsn'/rel)==pin,rel)
    grammar=HERE/'grammar'
    require(hashfile(grammar/'scan_machine.py')==hashfile(HERE/'scan_machine.py'),'vocabulary')
    sys.path[:0]=[str(HERE),str(grammar),str(clock),str(tools)]
def private(path):
    path.mkdir(mode=0o700,parents=True,exist_ok=True)
    require(path.is_dir()and path.stat().st_uid==os.getuid()and not path.stat().st_mode&0o077,'private work required')
    require(not path.is_relative_to(HERE.parent.parent),'output must be outside the source release')
    return path
def fresh(work,step,tag):
    d=work/('large34'+step+tag)
    d.mkdir(mode=0o700)
    return d
def audit(d,name,tag):
    p=d/(name+'.json')
    target=HERE/(name+tag+'.json')
    require(hashfile(p)==hashfile(target),'receipt mismatch '+p.name)
    print('verified',target.name,hashfile(p),flush=True)
def project(work,raw):
    import large_episodes as e
    from large_grade import RAW
    require(raw is not None and hashfile(raw)==RAW,'SCAN tasks.txt')
    path=work/'scan_events.jsonl'
    with path.open('xb')as f:
        for line in raw.read_bytes().splitlines():
            require(line.startswith(b'IN: ')and line.count(b' OUT: ')==1,'format')
            tokens=e.sm.encode(line[4:].split(b' OUT: ',1)[0].decode('ascii'))
            f.write(e.encode_output(tokens))
    print('projected',len(e.events(path)),hashfile(path))
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('task',choices=('project','pilot','grade','full','confirm','drift','pizza','contracts'))
    p.add_argument('tools',type=Path,help='verified tools folder containing hcsn')
    p.add_argument('work',type=Path)
    p.add_argument('--raw',type=Path,help='original SCAN tasks.txt')
    p.add_argument('--deps',type=Path,help='folder containing pinned hepta package')
    p.add_argument('--pizza',type=Path,help='private PIZZA copy containing corpus and published locks')
    p.add_argument('--size',choices=tuple(SIZES),action='append')
    a=p.parse_args()
    work=private(a.work.resolve())
    source(a.tools.resolve())
    import large_lanes as lane,large_episodes as ep,large_grade as judge
    import large_full,large_exact
    if a.task=='contracts':
        print('table validation',large_exact.table_tests())
        for tag,size in SIZES.items():
            pilot=json.loads((HERE/('pilot'+tag+'.json')).read_bytes())
            require(hashfile(HERE/('pilot'+tag+'.json'))==judge.PILOT[tag],'pilot')
            require(hashfile(HERE/('reset'+tag+'.json'))==judge.RESET[tag],'reset')
            require(hashfile(HERE/('child_'+size+'.npz'))==pilot['package']['sha256'],'reader')
            print('pinned',size)
        return
    if a.task=='project':return project(work,a.raw)
    ev=work/'scan_events.jsonl'
    if a.task in ('grade','confirm'):
        require(a.deps is not None and a.raw is not None,'--deps and --raw')
    if a.task=='grade':
        require(not a.size,'grade requires three pilots')
        d=fresh(work,'grade','')
        judge.grade(d,work,a.raw,ev,a.deps)
        return audit(d,'grades','')
    for tag in a.size or SIZES:
        size=SIZES[tag]
        if a.task=='pilot':
            r=fresh(work,'lane',tag)
            lane.vector_test(r,size)
            audit(r,'lanes',tag)
            d=fresh(work,'reset',tag)
            ep.replay_reset(r/'signals.npy',ev,d,size)
            audit(d,'reset',tag)
            d=fresh(work,'pilot',tag)
            ep.pilot(ev,d,size)
            audit(d,'pilot',tag)
        elif a.task=='full':
            d=fresh(work,'full',tag)
            pin=json.loads(judge.read(HERE/('pilot'+tag+'.json'),judge.PILOT[tag]))['package']['sha256']
            large_full.run(ev,d,size,HERE/('child_'+size+'.npz'),pin)
            audit(d,'full',tag)
        elif a.task=='confirm':
            r=work/('large34full'+tag)
            d=fresh(work,'judge',tag)
            judge.confirm(d,r,a.raw,ev,a.deps,r/'full.json',hashfile(HERE/('full'+tag+'.json')))
            audit(d,'full_grade',tag)
        elif a.task=='drift':
            d=fresh(work,'drift',tag)
            large_exact.test(d,size)
            audit(d,'drift',tag)
        elif a.task=='pizza':
            require(a.pizza is not None,'--pizza')
            import large_pizza
            d=fresh(work,'piz',tag)
            large_pizza.run(d,a.pizza,size)
            audit(d,'pizza_dense',tag)
if __name__=='__main__':main()
