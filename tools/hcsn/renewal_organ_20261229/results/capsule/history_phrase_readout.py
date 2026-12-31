"""Exact finite text enumeration on frozen historical models.
No training. No individual labels, model predictions or identifiers are emitted.
"""
import argparse, hashlib, json, math, os, pathlib, runpy
os.umask(0o077)
os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                  CUDA_VISIBLE_DEVICES="", GIT_TERMINAL_PROMPT="0")
import numpy as np
from scipy.special import logsumexp
ROOT = pathlib.Path(__file__).resolve().parent
GROUPS = "159c0bb128cc8a68c9564349fcef15b4bd338fab469806f17a0c34ac6775935e"
STREAM = "3ed86187a73bde47d8e82403c7c889ed8e9e2d51b195723ed9329243a791969c"
GROUP_RESULT = "d35280219666fc8449a516d19dec68bc3cf9edc911440a5073722cd350a921b3"
BATCH = 8
ASM = """hia-asm.v1 hepta.hia.program.v9 hcsn_phrase_editor
fn entryval(row:i64,col:i64,size:i64) -> (i64) effects(trap) entry(start)
block start(row:i64,col:i64,size:i64)
  zero:i64 = const() {"value":0}
  width:i64 = const() {"value":12}
  scale:i64 = const() {"value":840}
  a:i64 = int.div.checked(scale,size)
  b:i64 = int.sub.checked(zero,a)
  other:i64 = int.add.checked(row,width)
  own:bool = compare.eq(row,col)
  clock:bool = compare.eq(other,col)
  val:i64 = select(own,a,zero)
  out:i64 = select(clock,b,val)
  ret(out)
end
"""


def sha(b):
    return hashlib.sha256(b).hexdigest()


def check(ok,msg="validation"):
    if not ok:
        raise ValueError(msg)


def script(name,digest):
    p = ROOT/name
    check(not p.is_symlink() and sha(p.read_bytes())==digest)
    return runpy.run_path(str(p))


meta = script("history_phrase_groups.py",GROUPS)
step = script("history_trimodal_stream.py",STREAM)
base = step["base"]
phrases = sorted(step["phrases"])
length = np.array([1+len(p) for p in phrases],np.int64)
check(len(phrases)==12 and np.all(840%length==0))


def compile_readout(path):
    h = step["load"]("history_rls_q23_hia.py",step["HIA_DEPS"])
    commit = h["deps"](path)
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_runtime import _Machine, execute_program
    program = assemble_program(ASM)
    machine = _Machine(program,1_000_000,4096,None,256)
    W = np.zeros((12,24),dtype="<i2")
    calls = public = 0
    for i in range(12):
        for j in range(24):
            args = (i,j,int(length[i]))
            W[i,j] = machine.invoke(machine.functions["entryval"],args)[0]
            calls += 1
            if j in (i,12+i,(i+1)%12):
                check(execute_program(program,"entryval",list(args))["result"]==W[i,j])
                public += 1
    D = np.diag(840//length)
    check(np.array_equal(W,np.hstack([D,-D])))
    raw = W.tobytes()
    return W,dict(program_sha256=sha(ASM.encode()),weight_sha256=sha(raw),weight_bytes=len(raw),
                  entries=int(W.size),nonzero=int((W!=0).sum()),compiler=commit,
                  calls=calls,public_controls=public,steps=machine.steps)


def score(prefix,w,arm,gain):
    # Twelve canonical token sequences. Every full-vocabulary denominator is retained.
    check(prefix.shape[1]==34 and np.all(prefix[:,0]==4) and np.all(prefix[:,33]==5))
    target = np.zeros((12,8),np.int64)
    for j,p in enumerate(phrases):
        target[j,:len(p)] = p
        target[j,len(p)] = 1
    positions = np.arange(8)[None,:]<length[:,None]
    result = []
    for i in range(0,len(prefix),BATCH):
        x = prefix[i:i+BATCH]
        n = len(x)
        z = np.hstack([np.repeat(x,12,axis=0),np.tile(target[:,:7],(n,1))])
        logits = base["forward"](z,w,arm,gain).reshape(n,12,8,90)
        check(np.isfinite(logits).all())
        picked = np.take_along_axis(logits,target[None,:,:,None],axis=3)[...,0]
        joint = np.sum((picked-logsumexp(logits,axis=3))*positions,axis=2)
        check(np.all(joint<=0.) and np.all(np.exp(joint).sum(1)<=1.+1e-10))
        result.append(joint)
    return np.vstack(result)


def ablate(prefix,which):
    x = prefix.copy()
    for i,tag in enumerate(("visual","audio")):
        sl = slice(1+16*i,17+16*i)
        if which=="reverse":
            x[:,sl] = prefix[:,sl].reshape(-1,4,4)[:,::-1,:].reshape(-1,16)
        elif which!=tag:
            x[:,sl] = 0
    return x


def edit(matrix,source,clock):
    check(source.ndim==2 and source.shape[1]==12 and clock.shape==(1,12))
    feat = np.hstack([source,np.repeat(clock,len(source),axis=0)])
    head = np.zeros((12,24),dtype="<i2")
    np.fill_diagonal(head,1)
    original = head.copy()
    check(np.array_equal(feat@head.T,source))
    head[:] = matrix
    out = feat@head.T
    head[:] = original
    check(np.array_equal(feat@head.T,source) and head.tobytes()==original.tobytes())
    check(np.max(np.abs(out-(source-clock)*(840//length)))<1e-8)
    return out


def infer(prefix,w,arm,gain,W):
    # All 12 candidates share the same visible prefix. No labels are accepted.
    null = ablate(prefix[:1],"empty")
    clock = score(null,w,arm,gain)
    observed = score(prefix,w,arm,gain)
    table = step["grammar"]()
    generated,_ = step["generate"](prefix,w,arm,gain,table,table!=-2,"base")
    lookup = {p+(1,)+(0,)*(16-len(p)):j for j,p in enumerate(phrases)}
    pred = {"greedy":np.array([lookup.get(tuple(row),-1) for row in generated])}
    raw = {"joint":observed,"per_token":observed/length,"clock":np.repeat(clock,len(prefix),axis=0),
           "subtract":observed-clock,"direct":edit(W,observed,clock)}
    for tag in ("reverse","visual","audio"):
        obs = score(ablate(prefix,tag),w,arm,gain)
        raw[tag] = edit(W,obs,clock)
    for tag,value in raw.items():
        check(np.isfinite(value).all() and value.shape==(len(prefix),12))
        pred[tag] = value.argmax(axis=1)
    return pred


METHODS = ("greedy","joint","per_token","clock","subtract","direct","reverse","visual","audio")
TESTS = tuple(m for m in METHODS if m!="direct")+("within_length",)
LENS = np.array([(length==q).sum() for q in length])
ALPHA = .05/len(TESTS)


def groups(x,parts,actors,indices):
    p = indices["historical"]
    active = [actors[i] for i in p]
    # The returned integer indices never leave this process.
    people = sorted(set(active))
    group = np.array([people.index(a) for a in active])
    first = {actors[i] for i in indices["H0"]}
    half = np.array([a in first for a in people])
    check(len(people)==16 and half.sum()==8)
    previous = [u[m==2,:34] for u,t,m in parts[:2]]
    def key(v):
        return v.tobytes()
    strict = np.ones(len(x),bool)
    unique = strict.copy()
    for lo,hi in ((1,17),(17,33),(1,33)):
        other = {key(row[lo:hi]) for z in previous for row in z}
        values = [key(row[lo:hi]) for row in x]
        from collections import Counter
        counts = Counter(values)
        unseen = np.array([q not in other for q in values])
        singleton = np.array([counts[q]==1 for q in values])
        strict &= unseen
        if (lo,hi)==(1,33):
            strict &= singleton
        unique &= unseen&singleton
    return group,half,{"all":np.ones(len(x),bool),"unseen":strict,"singletons":unique}


def correct(pred,target,person,half,masks):
    check(target.shape==person.shape and len(half)==16)
    n = len(person)
    k = person*12+target
    support = {name:np.bincount(k[m],minlength=192) for name,m in masks.items()}
    check(np.all(support["all"]>0))
    meta = {name:dict(rows=int(s.sum()),cells=int((s>0).sum()),missing=int((s==0).sum()))
            for name,s in support.items()}
    def by_cell(vec,source="all"):
        take = masks[source]
        q = np.bincount(k[take],weights=vec[take],minlength=192)
        return q/np.maximum(1,support[source])
    def by_actor(vec):
        return by_cell(vec).reshape(16,12).mean(1)
    def scores(P):
        return (P==target).mean(0)
    def split(v):
        return dict(full=float(v.mean()),H0=float(v[half].mean()),H1=float(v[~half].mean()))
    def lengths(P):
        return np.where(P<0,0,length[P])
    M = {name:np.stack([r[name] for r in pred]) for name in METHODS}
    check(all(P.shape==(3,n) for P in M.values()))
    check(all((P>=0).all() for name,P in M.items() if name!="greedy"))
    # Within each actor and target length, uniformly permute the canonical phrase
    # name assigned to each class. This is the exact conditional null mean.
    within = ((lengths(M["direct"])==length[target])/LENS[target]).mean(0)
    vecs = {name:scores(P) for name,P in M.items()}
    vecs["within_length"] = within
    metrics = {}
    for name,vec in vecs.items():
        acc = split(by_actor(vec))
        acc["filtered"] = {key:float(by_cell(vec,key).sum()/max(1,meta[key]["cells"]))
                           for key in ("unseen","singletons")}
        if name in M:
            P = M[name]
            acc.update(hits=int((P==target).sum()),invalid=int((P<0).sum()),
                       distinct_per_seed=[int(len(set(row.tolist())-{-1})) for row in P])
            if name!="greedy":
                acc["mean_length"] = float(by_actor(lengths(P).mean(0)).mean())
        metrics[name] = acc
    checks = {}
    for name in TESTS:
        v = vecs["direct"]-vecs[name]
        d = by_actor(v)
        positive = int((d>1e-12).sum())
        negative = int((d< -1e-12).sum())
        trials = positive+negative
        p = sum(math.comb(trials,j) for j in range(positive,trials+1))/2**trials
        values = split(d)
        values.update(wins=positive,losses=negative,ties=16-trials,p_sign=p,
                      passes=bool(p<=ALPHA and min(values["H0"],values["H1"])>0))
        for key in ("unseen","singletons"):
            cells = by_cell(v,key)
            missing = meta[key]["missing"]
            values[key] = dict(observed=float(cells.sum()/max(1,meta[key]["cells"])),
                               missing_cell_lower=float((cells.sum()-missing)/192),
                               missing_cell_upper=float((cells.sum()+missing)/192))
        checks[name] = values
    return dict(support=meta,methods=metrics,contrasts=checks,
                target_mean_length=float(length.mean()),seed_rows=n*3)


def models(folder,W):
    raw,payload,spec = base["acquire"](folder)
    files,size = base["checked_tar"](raw,spec)
    summary,actors,indices = meta["group"](base,payload)
    saved = (ROOT/"history_phrase_groups.json").read_bytes()
    check(sha(saved)==GROUP_RESULT and json.loads(saved)==summary)
    parts,_ = base["streams"](payload)
    x,y,task = parts[2]
    prefix = x[task==2,:34].copy()
    check(prefix.shape==(1311,34))
    person,half,masks = groups(prefix,parts,actors,indices)
    del parts,x
    gain = base["boundary_gain"]()
    panel = json.loads(files["panel.json"])
    results = {}
    for arm in base["ARMS"]:
        evidence = []
        pred = []
        for seed in base["SEEDS"]:
            key = "%s-%d"%(arm,seed)
            name = key+"-seal.json"
            check(sha(files[name])==panel[name])
            study = json.loads(files[name])
            check(study["seed"]==seed and study["arm"]==arm)
            best, = [s for s in study["rows"] if s["weights"]==study["best"]]
            model = best["weights"]
            check(sha(files[model])==best["sha256"])
            check(model==key+"-time60.npz")
            w = {k:v.astype(np.float64) for k,v in base["arrays"](files[model]).items()}
            original = W.tobytes()
            pred.append(infer(prefix,w,arm,gain,W))
            check(W.tobytes()==original)
            evidence.append(dict(arm=arm,seed=seed,weights_sha256=best["sha256"]))
            print("complete",arm,seed,flush=True)
        # Only the following evaluation uses known text labels.
        gold = [tuple(t[t>1].tolist()) for t in y[task==2]]
        target = np.array([phrases.index(p) for p in gold])
        results[arm] = correct(pred,target,person,half,masks)
        results[arm]["models"] = evidence
    return dict(commit=base["REF"],archive_sha256=sha(raw),input_sha256=summary["input_sha256"],
                split_sha256=GROUP_RESULT,primary="financial",alpha=ALPHA,results=results,
                roles_per_model=4,clock_prefixes=1,items_per_model=len(prefix),
                candidates_per_model=(4*len(prefix)+1)*12)


def synthetic(W):
    rng = np.random.default_rng(69051)
    prefix = rng.integers(0,90,size=(9,34))
    prefix[:,0] = 4
    prefix[:,33] = 5
    check(np.array_equal(prefix,ablate(ablate(prefix,"reverse"),"reverse")))
    check(np.unique(ablate(prefix,"empty"),axis=0).shape==(1,34))
    gain = base["boundary_gain"]()
    results = []
    for arm in base["ARMS"]:
        def R(*shape):
            return rng.normal(size=shape)*.1
        d = 8
        w = {"embed.weight":R(90,d),"pos.weight":R(50,d),
             "logits.weight":R(90,d),"logits.bias":R(90)}
        for j in range(2):
            p = f"cells.{j}."
            for key,o,i in (("projection",d,d),("qkv",d*3,d),("out",d,d),("ff.1",2*d,d),("ff.3",d,2*d)):
                w[p+key+".weight"] = R(o,i)
                w[p+key+".bias"] = R(o)
            for key in ("norm","ff.0"):
                w[p+key+".weight"] = np.ones(d)
                w[p+key+".bias"] = np.zeros(d)
            w[p+"leak"] = R(d)
            w[p+"table"] = rng.uniform(0,1,size=(2049,3))
        z = score(prefix,w,arm,gain)
        slow = []
        for t in phrases:
            acc = np.zeros(len(prefix))
            state = prefix
            for word in t+(1,):
                logits = base["forward"](state,w,arm,gain)[:,-1]
                acc += logits[:,word]-logsumexp(logits,axis=1)
                state = np.column_stack([state,np.full(len(prefix),word)])
            slow.append(acc)
        error = float(np.abs(z-np.stack(slow,axis=1)).max())
        check(error<1e-10)
        predictions = infer(prefix,w,arm,gain,W)
        check(set(predictions)==set(METHODS))
        results.append(dict(arm=arm,largest_score_error=error))
    # Constant prediction and 12 balanced true classes per actor.
    target = np.tile(np.arange(12),16)
    fixed = np.zeros_like(target)
    controls = {key:fixed for key in METHODS}
    controls["direct"] = target
    group = np.repeat(np.arange(16),12)
    half = np.arange(16)%2==0
    all_rows = np.ones(192,bool)
    masks = dict(all=all_rows,unseen=all_rows,singletons=all_rows)
    trial = correct([controls]*3,target,group,half,masks)
    A = trial["methods"]
    check(A["direct"]["full"]==1 and abs(A["within_length"]["full"]-5/12)<1e-12)
    check(abs(A["clock"]["full"]-1/12)<1e-12)
    check(trial["contrasts"]["clock"]["p_sign"]==1/65536)
    controls["direct"] = fixed
    check(correct([controls]*3,target,group,half,masks)["contrasts"]["joint"]["p_sign"]==1.)
    return dict(seed=69051,synthetic=results,cluster_controls=True,
                oracle_length_null=5/12,constant_null=1/12)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--synthetic",action="store_true")
    p.add_argument("--hia-deps",required=True,type=pathlib.Path)
    p.add_argument("--root",type=pathlib.Path)
    p.add_argument("--output",required=True,type=pathlib.Path)
    p.add_argument("--emit",action="store_true",help="emit new static synthetic head and HIA source")
    args = p.parse_args()
    check(not args.output.exists() and not args.output.is_symlink())
    W,info = compile_readout(args.hia_deps)
    for suffix,b in ((".i16",W.tobytes()),(".hepta",ASM.encode())):
        dest = pathlib.Path(__file__).with_suffix(suffix)
        if args.emit:
            check(args.synthetic)
            with dest.open("xb") as f:
                f.write(b)
        check(dest.read_bytes()==b)
    data = synthetic(W) if args.synthetic else models(args.root,W)
    data.update(script_sha256=sha(pathlib.Path(__file__).read_bytes()),HIA=info,batch=BATCH)
    raw = json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
    with args.output.open("xb") as f:
        f.write(raw)
    print("receipt",len(raw),sha(raw),flush=True)


if __name__=="__main__":
    main()
