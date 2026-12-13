"""Prospective chronological panels and a separate synthetic stress panel."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from acquire import *
from ledger import sha


def fetch_chrono(folder, paths):
    repo, pin = SOURCES["data"]
    if not folder.exists():
        sp.run(["git","init","-q",folder],check=True)
        def git(*args, **kw):
            sp.run(["git", "-C", folder, *args], check=True, **kw)
        git("remote","add","origin", f"https://github.com/{repo}.git")
        git("fetch","--quiet","--depth=1","--filter=blob:none","origin",pin)
        git("sparse-checkout","set","--no-cone","--stdin",input="".join("/"+p+"\n" for p in paths).encode())
        git("checkout","-q","--detach",pin)


def chrono(folder, task):
    name, clock, target, *drop = task
    path = "csv/"+name+".csv"
    pin = SOURCES["data"][1]
    raw = (folder/path).read_bytes()
    obj = sp.check_output(["git","-C",folder,"rev-parse",pin+":"+path]).decode().strip()
    assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest() == obj
    data = frame(raw,"data")
    n0 = len(data)
    f = data.drop(columns=drop).dropna(subset=[clock,target]).copy()
    if not pd.api.types.is_numeric_dtype(f[clock]):
        d = pd.to_datetime(f[clock],utc=True)
        f[clock] = d.astype("int64")/86400e9
        f["_mo"], f["_day"] = d.dt.month, d.dt.dayofweek
    f = f.sort_values(clock,kind="stable")
    y = f.pop(target)
    sel = ~f.duplicated()
    y = y[sel].to_numpy()
    f = f[sel]
    nums = np.array([pd.api.types.is_numeric_dtype(f[k]) for k in f])
    x = f.to_numpy(dtype=object)
    t = f[clock].to_numpy()
    assert np.all(t[1:] >= t[:-1])
    # Select splits by row-count quantiles without cutting any time block.
    bounds = np.flatnonzero(t[1:] > t[:-1])+1
    group = "births" if "births" in name.lower() else name.split("/")[0]
    index = ["time",group,name,path,sha(raw),target,"median",n0,len(y),len(nums)]
    splits = []
    for rep, cut in enumerate((.40,.45,.50,.55)):
        split1,split2 = [bounds[np.argmin(abs(bounds-len(t)*v))] for v in (cut,cut+.2)]
        seed = int(sha(f"chrono:{name}:{rep}".encode())[:8],16)
        rng = np.random.default_rng(seed)
        batches = [rng.permutation(np.arange(a,b))[:cap] for a,b,cap in
                   [(0,split1,480),(split1,split2,240),(split2,len(t),240)]]
        assert all(t[a].max() < t[b].min() for a,b in zip(batches,batches[1:])), name
        dates = [float(v) for j in batches for v in (t[j].min(),t[j].max())]
        splits.append((seed,batches,dates))
    return index,x,y,nums,splits


def synthetic(i):
    # Independent project draws within each of twelve mechanism x shift combinations.
    group, ticket = divmod(i,8)
    fun, shift = divmod(group,2)
    name = f"sim/{fun}/{shift}/{ticket}"
    seed = int(sha(f"sim10:{name}".encode())[:8],16)
    rng = np.random.default_rng(seed)
    m = int(rng.choice([192,320,512,800]))
    width = int(rng.choice([6,12,30,50]))
    x = rng.normal(size=(m,width))
    v = rng.normal(size=(width,3))
    score = x@(v/np.linalg.norm(v,axis=0))
    a,b,c = score.T
    u,v,w = x[:,:3].T
    signal = [a, u+.3*v, np.sign(u)*np.sign(v), np.sin(3*a)+.25*b,
              (u*u+v*v-1.4)/1.6, np.sign(w)*a+.3*np.sign(u)*b][fun]
    # Shift affects only the final audit block. No test-specific tuning.
    late = m*3//4
    z = signal.copy()
    z[late:] = signal[late:]*(1-.65*shift)+shift*.65*c[late:]
    y = (z+rng.uniform(.15,.85)*rng.normal(size=m)>0).astype(int)
    index = ["sim",f"f{fun}-s{shift}",name,"derived",sha(x.astype("<f8").tobytes()+y.astype("<i8").tobytes()),
             "decision","class",m,m,width]
    plans = []
    for rep in range(4):
        k = seed ^ (rep+1)
        j = np.random.default_rng(k).permutation(late)
        plans.append((k,[j[:m//2],j[m//2:],np.arange(late,m)],[]))
    return index,x,y,np.ones(width,dtype=bool),plans


def job(args):
    folder, task, screen = args
    idx,x,y,nums,splits = synthetic(task) if isinstance(task,int) else chrono(folder,task)
    scores, windows, costs = [],[],[]
    for rep,(seed,batches,dates) in enumerate(splits):
        n,g,h = map(len,batches)
        assert min(n,g,h) >= 15, (idx[2],n,g,h)
        order = np.concatenate(batches)
        assert len(set(order)) == len(order)
        z = y[order]
        if idx[6] == "median":
            z = (z > np.median(z[:n])).astype(int)
        assert len(set(z[:n])) == 2, (idx[2],rep,"training target")
        t0 = time.process_time_ns()
        A,B = encode(x[order[:n]], x[order[n:]], nums)
        prep = time.process_time_ns()-t0
        if dates:
            windows.append([idx[2],rep,n,g,h,*dates])
        if screen:
            continue
        gate, audit = [], []
        t0 = time.process_time_ns()
        for j in ACTIONS:
            pred = model(j,seed).fit(A,z[:n]).predict(B)
            good = pred == z[n:]
            gate.append(int(good[:g].sum()))
            audit.append(int(good[g:].sum()))
        costs.append([idx[2],rep,prep,time.process_time_ns()-t0])
        scores.append([*idx[:3],rep,n,g,h,seed,*gate,*audit])
    return idx, scores, windows, costs


def generate(folder,screen,workers):
    tasks = [line.split() for line in (HERE/"chronology.txt").read_text().splitlines()]
    fetch_chrono(folder, ["csv/"+r[0]+".csv" for r in tasks])
    tasks.extend(range(96))
    with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as p:
        rows, scores, windows, costs = zip(*p.map(job, [(folder,t,screen) for t in tasks]))
    old = read(HERE.parent/"index.csv")+read(HERE.parent/"history-index.csv")
    for i,k in [(2,"project"),(4,"sha256")]:
        assert not set(row[i] for row in rows).intersection(m[k] for m in old)
        assert len(set(row[i] for row in rows)) == len(rows)
    if screen:
        save(HERE/"index.csv",HEADER,rows)
        save(HERE/"windows.csv","project rep n_fit n_gate n_audit f0 f1 g0 g1 a0 a1".split(),sum(windows,[]))
    else:
        assert [list(map(str,z)) for z in rows] == [[m[k] for k in HEADER] for m in read(HERE/"index.csv")]
        save(HERE/"held.csv.gz",COLUMNS,sum(scores,[]))
        save(HERE/"times.csv","project rep prep_ns total_ns".split(),sum(costs,[]))
    print("projects",len(rows),"clusters",len({r[1] for r in rows}),"fits",6*sum(map(len,scores)))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder",type=Path)
    p.add_argument("--screen",action="store_true")
    p.add_argument("--jobs",type=int,default=2)
    a = p.parse_args()
    generate(a.folder,a.screen,a.jobs)
