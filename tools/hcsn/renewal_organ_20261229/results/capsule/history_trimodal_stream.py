"""CPU closed-loop historical replay and reversible constrained heads.
No training, archive code, pickle, or transfer of per-example results.
"""
import argparse, hashlib, json, math, os, pathlib, runpy

os.umask(0o077)
os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                  CUDA_VISIBLE_DEVICES="", GIT_TERMINAL_PROMPT="0")
import numpy as np
from scipy.special import expit, ndtr

ROOT = pathlib.Path(__file__).resolve().parent
BASE = "cdd965b1a482b96799c326f210523121ce910acb3d8e8b9488bca1fb30b9cc56"
HIA_DEPS = "778814c3a50fce59f624359788429553a2c3a61235b6c6a3cae66172c4a34f26"
FLOOR = -65536.
BATCH = 128


def check(value,msg="validation"):
    if not value:
        raise ValueError(msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def load(name,seal):
    p = ROOT/name
    check(not p.is_symlink() and sha(p.read_bytes())==seal,"dependency")
    return runpy.run_path(str(p))


base = load("history_trimodal.py",BASE)
phrases = {tuple(t) for t in base["PHRASES"].values()}
check(len(phrases)==12 and max(map(len,phrases))==7)
apply = base["apply"]
normalized = base["normalized"]


def grammar():
    # -1 means successful termination, -2 means invalid transition.
    prefixes = sorted({p[:j] for p in phrases for j in range(len(p)+1)})
    ids = {p:34+i for i,p in enumerate(prefixes)}
    table = np.full((34+len(ids),90),-2,np.int64)
    for m in range(2):
        for i in range(16):
            table[17*m+i,6+16*m:22+16*m] = 17*m+i+1
        table[17*m+16,1] = -1
    for p,i in ids.items():
        if p in phrases:
            table[i,1] = -1
        for t in range(38,90):
            if p+(t,) in ids:
                table[i,t] = ids[p+(t,)]
    check(ids[()]==34 and np.all((table!=-2).any(1)))
    return table


def source_hia(table):
    # Two 45-bit words per state. Invalid states yield two zero words.
    lines = ["hia-asm.v1 hepta.hia.program.v9 hcsn_legal_heads"]
    for word,fn in enumerate(("low","high")):
        last = 0
        lines += [f"fn {fn}(s:i64) -> (i64) effects(trap) entry(start)",
                  "block start(s:i64)",'  a0:i64 = const() {"value":0}']
        for i,row in enumerate(table):
            mask = sum(1<<t for t in range(45) if row[t+45*word]!=-2)
            if mask:
                lines += ['  i%d:i64 = const() {"value":%d}'%(i,i),
                          '  w%d:i64 = const() {"value":%d}'%(i,mask),
                          f"  b{i}:bool = compare.eq(s,i{i})",
                          f"  a{i+1}:i64 = select(b{i},w{i},a{last})"]
                last = i+1
        lines += [f"  ret(a{last})","end"]
    return "\n".join(lines)+"\n"


def hia_masks(table,path):
    commit = load("history_rls_q23_hia.py",HIA_DEPS)["deps"](path)
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_runtime import _Machine, execute_program
    text = source_hia(table)
    program = assemble_program(text)
    machine = _Machine(program,1_000_000,4096,None,256)
    allowed = np.zeros(table.shape,bool)
    checks = 0
    for s in range(-1,len(table)+1):
        for k,fn in enumerate(("low","high")):
            word = machine.invoke(machine.functions[fn],(s,))[0]
            check(0<=word<1<<45)
            if s<0 or s>=len(table):
                check(word==0)
            else:
                for t in range(45):
                    allowed[s,45*k+t] = bool((word>>t)&1)
            if s in (-1,0,16,17,33,34,len(table)-1,len(table)):
                check(execute_program(program,fn,[s])["result"]==word)
                checks += 1
    check(np.array_equal(allowed,table!=-2),"HIA support")
    return allowed,dict(compiler=commit,source_sha256=sha(text.encode()),steps=machine.steps,
                        calls=(2+len(table))*2,public_controls=checks,edges=int(allowed.sum()),
                        cells=int(allowed.size),states=len(table))


def tick(tok,t,w,kind,gain,caches):
    x = w["embed.weight"][tok]+w["pos.weight"][t]
    b,d = x.shape
    for layer in range(2):
        tag = "cells.%d."%layer
        a = normalized(x,w,tag+"norm")
        if kind.startswith("sdpa"):
            h = d//2
            if t==0:
                caches.append((np.empty((b,2,50,h)),np.empty((b,2,50,h))))
            K,V = caches[layer]
            z = apply(a,w,tag+"qkv").reshape(b,3,2,h)
            K[:,:,t] = z[:,1]
            V[:,:,t] = z[:,2]
            scores = (z[:,0,:,None,:]@K[:,:,:t+1].swapaxes(2,3))/math.sqrt(h)
            p = np.exp(scores-scores.max(-1,keepdims=True))
            p /= p.sum(-1,keepdims=True)
            y = x+apply((p@V[:,:,:t+1]).reshape(b,d),w,tag+"out")
            hid = apply(normalized(y,w,tag+"ff.0"),w,tag+"ff.1")
            x = y+apply(hid*ndtr(hid),w,tag+"ff.3")
        else:
            z = apply(a,w,tag+"projection")
            if t==0:
                caches.append(np.zeros_like(z))
            state = caches[layer]
            if kind=="lif":
                state[:] = state*expit(w[tag+"leak"])+z
                spike = state>.6
                state[spike] = 0.
                x = spike.astype(float)
            else:
                grid = w[tag+"table"]
                v = np.tanh(z)
                pos = (1+v)*1024
                left = np.clip(np.floor(pos).astype(np.intp),0,2047)
                q = grid[left]*(left+1-pos)[...,None]+grid[left+1]*(pos-left)[...,None]
                margin = math.log(1.12)-np.log1p(gain*v)
                drift = .90*np.tanh(q[...,1])-.85*np.tanh(q[...,0])*(.15-margin)
                decay = .89+.105*(1-q[...,2])
                x = np.log1p(gain*np.tanh(z+3*state))/gain
                state += (1-decay)*(drift-state)
    return x


def head_bytes(W,b):
    return W.astype("<f8",copy=False).tobytes()+b.astype("<f8",copy=False).tobytes()


def bank(w,allowed):
    W,b = w["logits.weight"],w["logits.bias"]
    check(W.shape[0]==90 and b.shape==(90,))
    base_hash = sha(head_bytes(W,b))
    heads = {}
    digest = hashlib.sha256()
    digest.update(bytes.fromhex(base_hash))
    changed = 0
    for ok in allowed:
        key = ok.tobytes()
        if key in heads:
            continue
        A,c = W.copy(),b.copy()
        A[~ok] = 0.
        c[~ok] = FLOOR
        check(np.array_equal(A[ok],W[ok]) and np.array_equal(c[ok],b[ok]))
        changed += int((A!=W).sum()+(c!=b).sum())
        digest.update(key)
        digest.update(head_bytes(A,c))
        A.flags.writeable = c.flags.writeable = False
        heads[key] = (A,c)
    info = dict(origin_sha256=base_hash,bank_sha256=digest.hexdigest(),distinct_heads=len(heads),
                new_scalars=(W.size+b.size)*len(heads),changed_scalars=changed,
                mask_new_scalars=0,storage_f64_bytes=(W.nbytes+b.nbytes)*len(heads))
    return heads,info


def generate(prefix,w,kind,gain,table,allowed,policy,heads=None):
    # Only the visible two modalities and task marker enter this function.
    check(prefix.shape[1]==34 and np.all(prefix[:,33]==5))
    mode = prefix[:,0]-2
    check(np.all((mode>=0)&(mode<3)))
    check(policy in ("base","mask","edit"))
    check((heads is None)==(policy!="edit"))
    W,b = w["logits.weight"],w["logits.bias"]
    minimum = math.inf
    decisions = 0
    output = np.zeros((len(prefix),17),np.int64)
    for left in range(0,len(prefix),BATCH):
        src = prefix[left:left+BATCH]
        pred = output[left:left+BATCH]
        m = mode[left:left+BATCH]
        route = m*17
        live = np.ones(len(m),bool)
        cache = []
        for t in range(34):
            state = tick(src[:,t],t,w,kind,gain,cache)
        for j in range(17):
            live &= (m!=2)|(j<9)
            if not live.any():
                break
            if j:
                state = tick(pred[:,j-1],33+j,w,kind,gain,cache)
            decisions += int(live.sum())
            if policy=="base":
                logits = state[live]@W.T+b
                check(np.isfinite(logits).all())
                pred[live,j] = logits.argmax(1)
            else:
                for s in np.unique(route[live]):
                    pick = live & (route==s)
                    ok = allowed[s]
                    A,c = heads[ok.tobytes()] if policy=="edit" else (W,b)
                    logits = state[pick]@A.T+c
                    check(np.isfinite(logits).all())
                    minimum = min(minimum,float(logits[:,ok].min()))
                    if policy=="mask":
                        logits[:,~ok] = -np.inf
                    else:
                        check(np.all(logits[:,~ok]==FLOOR),"unwritten row")
                        check(minimum>FLOOR,"sentinel too large")
                    pred[pick,j] = logits.argmax(1)
                current = table[route[live],pred[live,j]]
                check(np.all(current!=-2) and np.array_equal(current==-1,pred[live,j]==1))
                route[live] = current
            live &= pred[:,j]!=1
        if policy!="base":
            check(np.all(route==-1))
    info = dict(decisions=decisions,output_dot_products=90*decisions,
                min_legal=None if policy=="base" else minimum)
    return output,info


def metrics(pred,y,mode,original=None):
    rows = []
    legal_text = {p+(1,)+(0,)*(16-len(p)) for p in phrases}
    for m in range(3):
        use = mode==m
        out = pred[use]
        gold = y[use]
        score = gold>=0
        if m<2:
            score &= gold!=1
            v = out[:,:16]-6-16*m
            valid = ((v>=0)&(v<16)).all(1)&(out[:,16]==1)
        else:
            valid = np.array([tuple(x) in legal_text for x in out])
        right = out==gold
        exact = (right|~score).all(1)
        row = dict(tokens=int(score.sum()),hits=int((score&right).sum()),
                   examples=len(out),exact=int(exact.sum()),legal=int(valid.sum()))
        if original is not None:
            before = original[use]==gold
            matched = (before|~score).all(1)
            row.update(token_wins=int((score&right&~before).sum()),
                       token_losses=int((score&~right&before).sum()),
                       sequence_wins=int((exact&~matched).sum()),
                       sequence_losses=int((~exact&matched).sum()),
                       changed_sequences=int((out!=original[use]).any(1).sum()))
        rows.append(row)
    return rows


def compare(prefix,w,kind,gain,table,allowed,pred):
    heads,info = bank(w,allowed)
    masked,mask_cost = generate(prefix,w,kind,gain,table,allowed,"mask")
    edited,edit_cost = generate(prefix,w,kind,gain,table,allowed,"edit",heads)
    check(mask_cost==edit_cost,"budget or legal scores")
    check(np.array_equal(edited,masked),"mask and edit diverge")
    heads.clear()
    check(sha(head_bytes(w["logits.weight"],w["logits.bias"]))==info["origin_sha256"])
    info.update(cost_per_arm=edit_cost,mask_edit_disagreements=int((edited!=masked).sum()),
                origin_unchanged=True,rows=len(pred))
    return edited,info


def controls(table,allowed,gain):
    rng = np.random.default_rng(873904)
    results = []
    mode = np.repeat(np.arange(3),12)
    prefix = rng.integers(0,90,size=(36,34))
    prefix[:,0] = mode+2
    prefix[:,33] = 5
    suffix = rng.integers(0,90,size=(36,16))
    tokens = np.hstack([prefix,suffix])
    def W(*d):
        return rng.normal(size=d)*.1
    for kind in base["ARMS"]:
        d = 8
        w = {"embed.weight":W(90,d),"pos.weight":W(50,d),
             "logits.weight":W(90,d),"logits.bias":W(90)}
        for j in range(2):
            p = f"cells.{j}."
            for name,o,i in (("projection",d,d),("qkv",d*3,d),("out",d,d),
                             ("ff.1",2*d,d),("ff.3",d,2*d)):
                w[p+name+".weight"] = W(o,i)
                w[p+name+".bias"] = W(o)
            for name in ("norm","ff.0"):
                w[p+name+".weight"] = np.ones(d)
                w[p+name+".bias"] = np.zeros(d)
            w[p+"leak"] = W(d)
            w[p+"table"] = rng.uniform(0,1,size=(2049,3))
        cache = []
        stack = []
        for t in range(50):
            state = tick(tokens[:,t],t,w,kind,gain,cache)
            if t>=33:
                stack.append(apply(state,w,"logits"))
        reference = base["forward"](tokens,w,kind,gain)
        err = float(np.abs(np.stack(stack,axis=1)-reference).max())
        check(err<1e-10,"streaming state")
        initial,cost = generate(prefix,w,kind,gain,table,allowed,"base")
        inputs = np.hstack([prefix,initial[:,:16]])
        check(base["greedy_audit"](inputs,mode,w,kind,gain,initial)["greedy_top1_differences"]==0)
        edited,info = compare(prefix,w,kind,gain,table,allowed,initial)
        check(all(q["legal"]==q["examples"] for q in metrics(edited,edited,mode)))
        restored,new_cost = generate(prefix,w,kind,gain,table,allowed,"base")
        check(np.array_equal(initial,restored) and new_cost==cost)
        w["logits.weight"][:] = 0.
        w["logits.bias"][:] = FLOOR
        heads,_ = bank(w,allowed)
        try:
            generate(prefix[:3],w,kind,gain,table,allowed,"edit",heads)
        except ValueError as e:
            check(str(e)=="sentinel too large")
        else:
            raise ValueError("floor failure not rejected")
        results.append(dict(arm=kind,stream_max_abs=err,rollback=True,rows=len(mode),
                            floor_counterexample_rejected=True,trial=info))
    return dict(seed=873904,rows=results)


def replay(folder,table,allowed,gain):
    raw,payload,spec = base["acquire"](folder)
    records,size = base["checked_tar"](raw,spec)
    parts,meta = base["streams"](payload)
    x,y,modes = parts[2]
    prefix = x[:,:34].copy()
    del x,parts,payload
    check(prefix.shape==(3933,34) and np.array_equal(prefix[:,0]-2,modes))
    terminal = json.loads(records["terminal.json"])
    panel = json.loads(records["panel.json"])
    check(terminal["seal"]==sha(records["panel.json"]))
    baseline,edited = [],[]
    for arm in base["ARMS"]:
        for seed in base["SEEDS"]:
            key = "%s-%d"%(arm,seed)
            seal = key+"-seal.json"
            check(sha(records[seal])==panel[seal])
            study = json.loads(records[seal])
            check(study["seed"]==seed and study["arm"]==arm and len(study["rows"])==2)
            for stage in study["rows"]:
                name = stage["weights"]
                check(name.endswith(".npz") and name.startswith(key+"-"))
                check(sha(records[name])==stage["sha256"])
                check(sha(records[stage["dev_file"]])==stage["dev_sha"])
                tag = name[:-4]
                selected = name==study["best"]
                weights = {k:v.astype(np.float64) for k,v in base["arrays"](records[name]).items()}
                initial,cost = generate(prefix,weights,arm,gain,table,allowed,"base")
                if selected:
                    new,info = compare(prefix,weights,arm,gain,table,allowed,initial)
                    edited.append(dict(model=tag,weights_sha256=stage["sha256"],edit=info,
                                       metrics=metrics(new,y,modes,initial)))
                # Decoding is complete before loading any archived generated output.
                held = tag+"-original-test.npz"
                check(sha(records[held])==terminal["rows"][tag]["scores"])
                ref = base["arrays"](records[held])["generated"]
                check(ref.shape==initial.shape==y.shape)
                stats = dict(model=tag,weights_sha256=stage["sha256"],selected=selected,
                             width=weights["embed.weight"].shape[1],rows=len(prefix),base_cost=cost,
                             metrics=metrics(initial,y,modes),archive_token_changes=int((initial!=ref).sum()),
                             archive_sequence_changes=int((initial!=ref).any(1).sum()))
                baseline.append(stats)
        print("complete",arm,len(baseline),len(edited),flush=True)
    check(len(baseline)==30 and len(edited)==15)
    return dict(commit=base["REF"],archive_sha256=sha(raw),expanded_bytes=size,inputs=meta,
                autonomous=baseline,constrained=edited)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--hia-deps",type=pathlib.Path,required=True)
    p.add_argument("--synthetic",action="store_true")
    p.add_argument("--root",type=pathlib.Path,help="optional pinned data checkout")
    p.add_argument("--output",type=pathlib.Path,required=True)
    args = p.parse_args()
    check(not args.output.exists() and not args.output.is_symlink(),"new output only")
    table = grammar()
    allowed,hia = hia_masks(table,args.hia_deps)
    gain = base["boundary_gain"]()
    report = (controls(table,allowed,gain) if args.synthetic else replay(args.root,table,allowed,gain))
    report.update(script_sha256=sha(pathlib.Path(__file__).read_bytes()),base_sha256=BASE,
                  hia=hia,batch=BATCH,floor=FLOOR,synthetic=args.synthetic,gain=gain)
    text = json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
    with args.output.open("xb") as f:
        f.write(text)
    print("receipt",len(text),sha(text),flush=True)


if __name__=="__main__":
    main()
