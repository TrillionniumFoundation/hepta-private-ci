"""Two-teacher, two-stage public menu replay. No raw requests or remote model calls."""
from collections import Counter
from hashlib import sha1,sha256
from pathlib import Path
import base64
import json
import os
import sys
import zlib
import numpy as np

HOME = Path(__file__).resolve().parent
N,DEV,SIZE = 712,1184,3504
LANGS = ["en-US","de-DE","es-ES","fr-FR","zh-CN","ja-JP","ko-KR","ar-SA","pt-PT","tr-TR"]


def check(ok,why="inconsistent public archive"):
    if not ok:
        raise ValueError(why)


def encode(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")


def digest(obj):
    return sha256(encode(obj)).hexdigest()


def documents(root):
    pin = json.loads((HOME/"menu_inputs.json").read_bytes())
    files = {}
    for key,h in pin["files"]:
        check(Path(key).name==key and key not in files)
        buf = (root/key).read_bytes()
        check(sha1(b"blob %d\0"%len(buf)+buf).hexdigest()==h,key)
        files[key[:-5]] = json.loads(buf)
    check(len(files)==29)
    return files


def unpack(files,key,field):
    prefix = "massive_"+key+"_"+field
    meta = files["massive_"+key]["streams"][field]
    data = bytearray()
    parts = sorted(k for k in files if k.startswith(prefix+"_"))
    for j,name in enumerate(parts):
        check(name==prefix+"_%02d"%j)
        offset,h,text = files[name]
        buf = base64.b64decode(text,validate=True)
        check(offset==len(data) and sha256(buf).hexdigest()==h)
        data.extend(buf)
    check(len(data)==meta["stored_bytes"] and sha256(data).hexdigest()==meta["stored_sha256"])
    dim = {"action":[SIZE,2,9],"domain":[SIZE,18],"features":[SIZE,63]}[field]
    check(meta["shape"]==dim)
    obj = zlib.decompressobj()
    raw = obj.decompress(data,1024*1024)
    check(obj.eof and not obj.unused_data and not obj.unconsumed_tail)
    check(sha256(raw).hexdigest()==meta["unpacked_sha256"])
    return np.frombuffer(raw,dtype="i1" if field=="features" else "<i4").reshape(dim)


def layout(panel):
    check(panel["locales"]==LANGS and len(panel["actions"])==60 and len(panel["domains"])==18)
    allrows = []
    past = set()
    for stage,width in (("train",1),("dev",4),("test",10)):
        within = Counter()
        data = []
        for i,y in panel["ids"][stage]:
            check(i not in past and 0<=y<60)
            past.add(i)
            allowed = (within[y]%4,) if width==1 else range(width)
            data.extend([str(i),k,y] for k in allowed)
            within[y] += 1
        data.sort(key=lambda v:(sha256(("massive-528c-93/"+v[0]).encode()).digest(),v[1]))
        check(digest(data)==panel["samples"][stage]["selection"])
        allrows.extend(data)
    ids,lang,y = np.array(allrows,dtype=int).T
    check(len(ids)==SIZE and np.array_equal(np.bincount(lang[:N]),[178]*4))
    check(len(set(ids[DEV:]))==232 and len(set(ids[N:DEV]))==118)
    return ids,lang,y


def top(s):
    return np.argmax(s-np.arange(s.shape[1])[None,:]*1e-10,axis=1)


def teacher(files,key,menu):
    info = files["massive_"+key]
    check(info["key"]==key and info["panel"]==sha256(encode(files["massive_panel"])+b"\n").hexdigest())
    x = unpack(files,key,"features")
    check(np.max(np.abs(x.astype(int)))<=124)
    d = unpack(files,key,"domain").astype(np.int64)
    a = unpack(files,key,"action").astype(np.int64)
    check(not d[:,0].any() and not a[:,:,0].any())
    route = [d.argmax(axis=1),(N*d-d[:N].sum(axis=0)).argmax(axis=1)]
    check(np.bincount(route[1][:N],minlength=18).tolist()==info["calibration"])
    answer = []
    for j,r in enumerate(route):
        t = np.full(SIZE,-1,dtype=int)
        for k,labels in enumerate(menu):
            ids = np.flatnonzero(r==k)
            m = len(labels)
            check(not a[ids,j,m:].any())
            arr = a[ids,j,:m]
            training = ids<N
            n = int(training.sum())
            if j and n>=2:
                arr = n*arr-arr[training].sum(axis=0)
            t[ids] = labels[arr.argmax(axis=1)]
        check(min(t)>=0)
        answer.append(t)
    same = route[0]==route[1]
    check(np.array_equal(a[same,0],a[same,1]))
    return np.column_stack([x.astype(float)/31,np.ones(SIZE)]),answer


def coefficients(x,y,c,select):
    u = x[select]
    t = np.eye(c)[y[select]]
    return np.linalg.solve(4*np.eye(x.shape[1])+u.T@u,u.T@t)


def lossgrad(parameters,x,t):
    w,b,h,c = parameters
    z = np.tanh(x@w+b)
    residual = z@h+c-t
    back = (residual@h.T)*(1-z*z)
    jac = (x.T@back,back.sum(axis=0),z.T@residual,residual.sum(axis=0))
    val = (np.square(residual).sum()+4*sum(np.square(v).sum() for v in parameters))/2
    return val,[g+4*q for g,q in zip(jac,parameters,strict=True)]


def nonlinear(x,y,c,select):
    u,t = x[select,:-1],np.eye(c)[y[select]]
    gen = np.random.default_rng(9300)
    param = [gen.normal(size=(u.shape[1],32))/np.sqrt(u.shape[1]),np.zeros(32),
             gen.normal(size=(32,c))/np.sqrt(32),np.zeros(c)]
    m,v = [np.zeros_like(z) for z in param],[np.zeros_like(z) for z in param]
    for step in range(1,81):
        _,gradient = lossgrad(param,u,t)
        for k,g in enumerate(gradient):
            m[k] = 0.9*m[k]+0.1*g
            v[k] = 0.999*v[k]+0.001*g*g
            param[k] -= 0.02*(m[k]/(1-0.9**step))/(np.sqrt(v[k]/(1-0.999**step))+1e-8)
    w,b,h,c0 = param
    return np.tanh(x[:,:-1]@w+b)@h+c0


def compose(first,second,owners):
    active = owners[None,:]==top(first)[:,None]
    check(active.any(axis=1).all())
    return top(np.where(active,second,-np.inf))


def predict(x,teachers,owners,y,lang,ids):
    check(len(y)==N)
    domain = owners[y]
    trial = {k:np.asarray(t[:N],dtype=int) for k,t in teachers.items() if k in ("m","s")}
    partial = {k:owners[t]==domain for k,t in trial.items()}
    whole = {k:t==y for k,t in trial.items()}
    counts = {}
    routes = dict(teachers)
    def solve(target,c,which):
        return x@coefficients(x[:N],target,c,which)
    def fit(key,prefix,done):
        check(np.all(~done|prefix))
        counts[key] = [int(prefix.sum()),int(done.sum()),len(set(domain[prefix])),len(set(y[done]))]
        final = solve(y,60,done)
        routes[key] = compose(solve(domain,18,prefix),final,owners)
        routes[key+"_whole"] = compose(solve(domain,18,done),final,owners)
        routes[key+"_flat"] = top(final)
    for k in trial:
        fit(k+"_fit",partial[k],whole[k])
    pre = partial["s"]|partial["m"]
    ok = whole["s"]|whole["m"]
    fit("union",pre,ok)
    routes["adam"] = compose(nonlinear(x,domain,18,np.flatnonzero(pre)),
                             nonlinear(x,y,60,np.flatnonzero(ok)),owners)
    routes["common"] = np.full(SIZE,np.bincount(y[ok],minlength=60).argmax(),dtype=int)
    fit("supervised",np.ones(N,dtype=bool),np.ones(N,dtype=bool))
    local = np.where(lang<4,lang,ids%4)
    for k in range(4):
        fit("own"+str(k),pre&(lang[:N]==k),ok&(lang[:N]==k))
    for suffix in ("","_whole","_flat"):
        routes["local"+suffix] = np.choose(local,[routes.pop("own"+str(k)+suffix) for k in range(4)])
    return routes,counts


def tables(routes,ids,lang,y,owners,remove):
    index = np.arange(len(y))
    pools = dict(dev=(index>=N)&(index<DEV),seen=(index>=DEV)&(lang<4),new=(index>=DEV)&(lang>=4))
    pools["fresh"] = pools["new"]&~remove
    pools["test"] = index>=DEV
    outputs = {}
    for key,mask in pools.items():
        table = {}
        for k,actions in routes.items():
            hit = actions==y
            ref = routes["union"]==y
            delta = ref.astype(int)-hit.astype(int)
            grouped = [int(delta[mask&(ids==i)].sum()) for i in np.unique(ids[mask])]
            n = int(hit[mask].sum())
            check(sum(grouped)==int(ref[mask].sum())-n)
            table[k] = dict(correct=n,domain=int((owners[actions[mask]]==owners[y[mask]]).sum()),
                each=[int(hit[mask&(lang==k)].sum()) for k in range(10)],
                changed=[int((delta[mask]>0).sum()),int((delta[mask]<0).sum())],
                by_id=[sum(z>0 for z in grouped),sum(z<0 for z in grouped),sum(z==0 for z in grouped)])
        outputs[key] = dict(n=int(mask.sum()),rows=table)
    return outputs


def report(root,seal=None):
    files = documents(root)
    panel = files["massive_panel"]
    owners = np.asarray(panel["owners"])
    ids,lang,y = layout(panel)
    menu = [np.flatnonzero(owners==k) for k in range(18)]
    x,m = teacher(files,"m",menu)
    _,s = teacher(files,"s",menu)
    teachers = dict(m=m[1],m_raw=m[0],s=s[1],s_raw=s[0])
    routes,counts = predict(x,teachers,owners,y[:N],lang,ids)
    check(all(v.shape==(SIZE,) and min(v)>=0 and max(v)<60 for v in routes.values()))
    pending = {k:v[N:].tolist() for k,v in routes.items()}
    stamp = digest(pending)
    if seal:
        with seal.open("xb") as f:
            f.write(encode(pending))
            f.flush()
            os.fsync(f.fileno())
    remove = np.zeros(SIZE,dtype=bool)
    remove[DEV:] = np.array([v=="1" for v in panel["normalized"]])
    scores = tables(routes,ids,lang,y,owners,remove)
    check(stamp==digest({k:v[N:].tolist() for k,v in routes.items()}))
    board = scores["new"]["rows"]
    us,other = board["union"],board["union_whole"]
    win = us["correct"]>other["correct"] and min(a-b for a,b in zip(us["each"][4:],other["each"][4:],strict=True))>=0
    passed = win and us["correct"]>=board["adam"]["correct"]
    takeover = passed and all(us["correct"]>board[k]["correct"] for k in ["m","s","local","union_flat"])
    return dict(receipt=stamp,counts=counts,scores=scores,eligible=passed,takeover=takeover,production=False)


if __name__=="__main__":
    print(encode(report(*map(Path,sys.argv[1:]))).decode())
