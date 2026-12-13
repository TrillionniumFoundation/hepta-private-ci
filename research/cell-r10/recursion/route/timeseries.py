"""Rolling one-step directional predictions. Intervals use observed past values, never future values."""
from pathlib import Path
import sys
ROUTE = Path(__file__).resolve().parent
sys.path.insert(0,str(ROUTE.parent/"next"))
from forward import *

WINDOWS = 6


def series(folder,row):
    name,clock,feature = row
    path = "csv/"+name+".csv"
    raw = (folder/path).read_bytes()
    pin = SOURCES["data"][1]
    obj = sp.check_output(["git","-C",folder,"rev-parse",pin+":"+path]).strip().decode()
    assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest() == obj
    df = pd.read_csv(io.BytesIO(raw))
    time_axis = df[clock]
    if not pd.api.types.is_numeric_dtype(time_axis):
        fmt = "%Y %b" if clock == "Month" else "%Y-%m-%d"
        time_axis = pd.to_datetime(time_axis,format=fmt)
    assert time_axis.is_unique and time_axis.is_monotonic_increasing
    v = df[feature].to_numpy(dtype=float)
    assert np.isfinite(v).all()
    return ["series",name.split("/")[0],name,path,sha(raw),feature,"direction",len(v),len(v)-12,23],v


def features(values):
    # Row i uses v[i:i+12], then observes the sign of v[i+12]-v[i+11].
    z = np.lib.stride_tricks.sliding_window_view(values,13)
    lag = z[:,:12].copy()
    x = np.column_stack([lag,np.diff(lag,axis=1)])
    y = (z[:,12]>z[:,11]).astype(int)
    return x,y


def schedule(n):
    # Twelve distinct consecutive blocks, two per episode. Original indexing starts 12 values earlier.
    first = int(.32*n)
    ends = np.linspace(first,n,2*WINDOWS+1,dtype=int)
    for ep in range(WINDOWS):
        a,b,c = ends[2*ep:2*ep+3]
        yield (np.arange(max(0,a-480),a),np.arange(max(a,b-240),b),np.arange(b,min(c,b+240)))


def job(args):
    root,row,screen = args
    meta,values = series(root,row)
    x,y = features(values)
    intervals, scores, cost = [],[],[]
    for ep,(train,cal,audit) in enumerate(schedule(len(x))):
        assert train.max()<cal.min() and cal.max()<audit.min()
        assert min(len(cal),len(audit))>=6 and len(set(y[train]))==2
        seed = int(sha(f"route:{meta[2]}:{ep}".encode())[:8],16)
        intervals.append([meta[2],ep,*[int(i)+12 for b in (train,cal,audit)for i in (b.min(),b.max())]])
        if screen:
            continue
        start = time.process_time_ns()
        ab = np.r_[cal,audit]
        scale = StandardScaler()
        A,B = scale.fit_transform(x[train]),scale.transform(x[ab])
        ok = []
        for j in ACTIONS:
            pred = model(j,seed).fit(A,y[train]).predict(B)
            hit = pred == y[ab]
            ok.append([int(hit[:len(cal)].sum()),int(hit[len(cal):].sum())])
        scores.append([*meta[:3],ep,len(train),len(cal),len(audit),seed,*np.array(ok).T.ravel()])
        cost.append([meta[2],ep,time.process_time_ns()-start])
    return meta,intervals,scores,cost


def run(root,screen):
    specs = [m.split() for m in (ROUTE/"series.txt").read_text().splitlines()]
    fetch_chrono(root,["csv/"+m[0]+".csv" for m in specs])
    with concurrent.futures.ProcessPoolExecutor(max_workers=2) as ex:
        index, windows, scores, cost = zip(*ex.map(job, [(root,t,screen)for t in specs]))
    old = read(ROUTE.parent/"history-index.csv")+read(ROUTE.parent/"index.csv")+read(ROUTE.parent/"next/index.csv")
    assert len(index)==len({r[4]for r in index})==43
    for j,key in [(2,"project"),(3,"path"),(4,"sha256")]:
        assert not {m[key]for m in old}.intersection(z[j]for z in index)
    if screen:
        save(ROUTE/"index.csv",HEADER,index)
        save(ROUTE/"blocks.csv","project episode train0 train1 gate0 gate1 audit0 audit1".split(),sum(windows,[]))
    else:
        assert [list(map(str,m))for m in index] == [[s[k]for k in HEADER]for s in read(ROUTE/"index.csv")]
        save(ROUTE/"episodes.csv.gz",COLUMNS,sum(scores,[]))
        save(ROUTE/"cost.csv","project episode cpu_ns".split(),sum(cost,[]))
    print("projects",len(index),"clusters",len({m[1]for m in index}),"fits",6*sum(map(len,scores)))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("--screen",action="store_true")
    a = p.parse_args()
    run(a.root,a.screen)
