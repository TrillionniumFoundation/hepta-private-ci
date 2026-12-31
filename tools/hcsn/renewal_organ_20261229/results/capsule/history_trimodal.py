"""Pinned 47-part CPU replay. Read known Git blobs, never run historical code.
No archive extraction, pickle, network writes or raw per-example output.
"""
import argparse, hashlib, io, json, lzma, math, os, pathlib, subprocess, sys, tarfile, tempfile, zipfile, zlib

os.umask(0o077)
os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                  CUDA_VISIBLE_DEVICES="", GIT_TERMINAL_PROMPT="0")
import numpy as np
from scipy.special import expit, ndtr, logsumexp

ROOT = pathlib.Path(__file__).resolve().parent
REF = "aa537cf857af196bf71187ba2fe1c858153294e4"
PROJECT = "TrillionniumFoundation/hepta-private-ci"
INPUT = "qualification/hcsn_recurrent_boundary_20261128/returning_encoder/evidence/all.xz"
INPUT_OID = "b68ef43ce88cd957e5e0f622dcf6bfd98b52c06c"
INPUT_SHA = "c74ae69666a2bf58a8147071dd9aa9fd67e00397966640d937634b0f05a16fd2"
PHRASES = {"IEO":[63,51,71],"TIE":[78,61,52,86,55],"IOM":[58,73,69,84,82,79,67],"IWW":[57,88,86,81,61,39],"TAI":[79,40,61,42,54],"MTI":[66,83,62,87,44,47],"IWL":[57,89,65,38,70,41,46],"ITH":[57,80,57,56,38,49,43],"DFA":[50,53,38,64],"ITS":[57,80,59,74,81,45],"TSI":[79,77,61,75],"WSI":[85,76,60,38,48,72,68]}
ARMS = ("financial", "smooth", "lif", "sdpa_matched", "sdpa_width")
SEEDS = (137, 311, 557)


def check(ok, msg="verification"):
    if not ok:
        raise ValueError(msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def identify(data, oid, n, seal):
    check(len(data) == n and sha(data) == seal, "length or SHA-256")
    check(hashlib.sha1(("blob %d\0" % n).encode() + data).hexdigest() == oid, "Git identity")


def catalog():
    meta = (ROOT / "history_53_source_volumes.json").read_bytes()
    manifest = (ROOT / "history_53_source_manifest.json").read_bytes()
    check(sha(meta) == "3e9392f95887bc620890d8114842b341ad95d54ced3564570a59031fa9d61a05")
    source = json.loads(meta)
    check(source["project"] == PROJECT and source["ref"] == REF)
    identify(manifest, source["manifest_oid"], 18936, source["manifest_sha256"])
    spec = json.loads(manifest)
    check(len(spec["parts"]) == len(source["volumes"]) == 47)
    rows = []
    for i,(item,part) in enumerate(zip(source["volumes"], spec["parts"])):
        check(i == item["j"] and part["name"] == "results.tar.gz.part%03d" % i)
        rows.append((source["prefix"]+part["name"], item["oid"], part["size"], part["sha256"]))
    rows.append((INPUT, INPUT_OID, 72604, INPUT_SHA))
    return rows, spec


def git_blobs(rows):
    with tempfile.TemporaryDirectory(dir=ROOT, prefix="archive_git_") as bare:
        def git(*args, data=None):
            if args[0] in ("fetch", "rev-parse", "cat-file"):
                print("Git stage",args[0],len(args),flush=True)
            job = subprocess.run(["git", *args], input=data, cwd=bare, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, timeout=600, check=False)
            if job.returncode:
                # Output public categories only. Transport diagnostics may contain local paths.
                labels = ("quota", "no space", "early eof", "packfile", "curl", "rpc failed",
                          "connection", "error", "invalid index", "not our ref", "couldn't find",
                          "authentication", "access denied", "shallow", "promisor", "timeout",
                          "remote end", "forbidden", "not permitted", "permission", "corrupt",
                          "https", "tls", "unavailable", "too many", "rate limit", "unadvertised")
                found = [x for x in labels if x.encode() in job.stderr.lower()]
                raise RuntimeError("Git "+args[0]+" "+",".join(found))
            return job.stdout
        git("init", "--bare", "-q")
        git("remote", "add", "origin", "https://github.com/" + PROJECT + ".git")
        git("config", "remote.origin.promisor", "true")
        git("config", "remote.origin.partialclonefilter", "blob:none")
        options = ("--filter=blob:none", "--no-tags", "--no-auto-gc", "--depth=1", "origin")
        git("fetch", *options, REF)
        ids = git("rev-parse", *(REF+":"+r[0] for r in rows)).decode("ascii").splitlines()
        check(ids == [r[1] for r in rows], "tree mapping")
        # Keep each temporary pack small. No local checkout and no persistent clone.
        origin = PROJECT
        for i in range(0,len(ids),6):
            group = ids[i:i+6]
            with tempfile.TemporaryDirectory(dir=ROOT,prefix="archive_git_") as bare:
                git("init","--bare","-q")
                git("remote","add","origin","https://github.com/" + origin + ".git")
                git("config","remote.origin.promisor","true")
                git("config","remote.origin.partialclonefilter","blob:none")
                try:
                    git("fetch", "--filter=blob:none", "--no-tags", "--no-auto-gc",
                        "--no-write-fetch-head", "origin", *group)
                except RuntimeError as error:
                    label = str(error)
                    if any(k in label for k in ("authentication","access denied","permission",
                                                "not permitted","forbidden","rate limit","quota","no space")):
                        raise
                    print(label, "single-object read",flush=True)
                raw = io.BytesIO(git("cat-file", "--batch", data=("\n".join(group)+"\n").encode()))
                for _,oid,n,seal in rows[i:i+6]:
                    check(raw.readline() == (oid + " blob %d\n" % n).encode(), "batch header")
                    data = raw.read(n)
                    check(raw.read(1) == b"\n")
                    identify(data,oid,n,seal)
                    yield data
                check(not raw.read(1))
                print("Checked",i+len(group),"blobs",flush=True)


def acquire(folder):
    rows,spec = catalog()
    if folder is None:
        blobs = list(git_blobs(rows))
    else:
        blobs = []
        for p,oid,n,seal in rows:
            path = folder/p
            check(path.is_file() and not path.is_symlink() and path.stat().st_size == n)
            data = path.read_bytes()
            identify(data,oid,n,seal)
            blobs.append(data)
    xz = blobs.pop()
    raw = b"".join(blobs)
    check(len(raw) == spec["bytes"] and sha(raw) == spec["sha256"], "complete gzip")
    return raw,xz,spec


def checked_tar(raw, spec):
    decoder = zlib.decompressobj(31)
    buf = decoder.decompress(raw, 64*1024*1024 + 1)
    check(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail, "gzip length or CRC")
    data = {}
    with tarfile.open(fileobj=io.BytesIO(buf), mode="r:") as archive:
        for item in archive:
            p = pathlib.PurePosixPath(item.name)
            check(not p.is_absolute() and ".." not in p.parts)
            if item.isdir():
                continue
            check(item.isfile() and not item.sparse and 0 < item.size <= 4*1024*1024)
            name = p.name
            check(name in spec["files"] and name not in data)
            val = archive.extractfile(item).read(item.size+1)
            check(len(val)==item.size and sha(val)==spec["files"][name], "member")
            data[name] = val
    check(set(data)==set(spec["files"]) and len(data)==110, "member set")
    return data,len(buf)


def arrays(payload, input_data=False):
    values = {}
    with zipfile.ZipFile(io.BytesIO(payload)) as f:
        entries = f.infolist()
        check(0 < len(entries) <= 128 and sum(x.file_size for x in entries) <= 24*1024*1024)
        for item in entries:
            name = item.filename
            check("/" not in name and "\\" not in name and name.endswith(".npy"))
            check(0 < item.file_size <= 8*1024*1024 and item.compress_type in (0,8) and not (item.flag_bits & 1))
            key = name[:-4]
            check(key not in values)
            b = f.read(item)
            check(len(b)==item.file_size and zlib.crc32(b)==item.CRC, "numpy member")
            if input_data and key not in ("nibbles", "ids", "split"):
                continue
            source = io.BytesIO(b)
            x = np.lib.format.read_array(source, allow_pickle=False, max_header_size=4096)
            check(source.read(1)==b"" and not x.dtype.hasobject and x.ndim<=5 and x.nbytes<=8*1024*1024)
            if input_data and key == "ids":
                check(x.dtype.kind in "SU")
            else:
                check(x.dtype.kind in "fiu" and np.isfinite(x).all(), "finite arrays")
            values[key] = x
    return values


def streams(payload):
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=128*1024*1024)
    plain = decoder.decompress(payload,max_length=24*1024*1024)
    check(decoder.eof and not decoder.unused_data)
    data = arrays(plain,True)
    ids = data["ids"].tolist()
    s = data["split"].astype(int)
    n = len(ids)
    media = data["nibbles"].reshape(n,4,4)
    codes = np.stack([media>>4,media&15],axis=3).reshape(n,4,8).astype(np.int64)
    check(set(s)=={0,1,2} and len(s)==n)
    actors = [set() for j in range(3)]
    x = np.zeros((3,n,50),np.int64)
    y = np.full((3,n,17),-100,np.int64)
    tokens = set()
    for i,name in enumerate(ids):
        who,key = name.split("_")[:2]
        actors[s[i]].add(who)
        text = PHRASES[key]
        if s[i]==0:
            tokens.update(text)
        seq = [codes[i,:,:4].ravel()+6,codes[i,:,4:].ravel()+22,np.array(text)]
        for target in range(3):
            x[target,i,0] = 2+target
            x[target,i,33] = 5
            for j,u in enumerate([u for k,u in enumerate(seq) if k!=target]):
                x[target,i,1+16*j:1+16*j+len(u)] = u
            t = seq[target]
            x[target,i,34:34+len(t)] = t
            y[target,i,:len(t)] = t
            y[target,i,len(t)] = 1
    check(sum(map(len,actors)) == len(set.union(*actors)), "split leakage")
    check(tokens == set(range(38,90)), "vocabulary")
    parts = []
    for j in range(3):
        mask = s==j
        parts.append((x[:,mask].reshape(-1,50),y[:,mask].reshape(-1,17),
                      np.repeat(np.arange(3),int(mask.sum()))))
    return parts, dict(splits=[len(q[0])//3 for q in parts], actor_disjoint=True,
                       modes=3, vocabulary=90, input_sha256=INPUT_SHA)

def boundary_gain():
    # All non-principal terms in the boundary denominator cancel in this ratio.
    rate, sigma, premium = .08, .23, .01
    mu = rate-.02-sigma*sigma/2
    eta = 2*rate/(math.hypot(mu,sigma*math.sqrt(2*rate))+mu)
    def moment(q):
        lam = math.hypot(mu,sigma*math.sqrt(2*q))
        value = 0.
        for a in (lam,-lam):
            k = eta+(mu+a)/(sigma*sigma)
            norm = a/sigma
            first = ndtr(norm)
            second = math.exp(-k*a+.5*(k*sigma)**2)*ndtr(norm-k*sigma)
            value += (first-second)/k
        return float(value)
    f,g = moment(0.),moment(rate+premium)
    def boundary_numerator(principal):
        c = 6.39/(rate+premium)
        a = math.exp(-rate-premium)*(principal-c)
        return (.73*6.39 + principal - c)/eta - a*(1/eta-f) + c*g
    return boundary_numerator(61.68*1.65)/boundary_numerator(61.68)-1


def apply(x, w, tag):
    return x @ w[tag+".weight"].T + w[tag+".bias"]


def normalized(x,w,tag):
    centered = x - x.mean(-1,keepdims=True)
    inv = 1/np.sqrt((centered*centered).mean(-1,keepdims=True)+1e-5)
    return centered*inv*w[tag+".weight"]+w[tag+".bias"]


def attention(x,w,prefix):
    b,t,width = x.shape
    h = width//2
    a = normalized(x,w,prefix+"norm")
    projected = apply(a,w,prefix+"qkv").reshape(b,t,3,2,h)
    q,k,v = [projected[:,:,i].swapaxes(1,2) for i in range(3)]
    scores = (q@k.swapaxes(2,3))/math.sqrt(h)
    upper = np.triu_indices(t,1)
    scores[:,:,upper[0],upper[1]] = -np.inf
    weights = np.exp(scores-scores.max(-1,keepdims=True))
    weights /= weights.sum(-1,keepdims=True)
    values = (weights@v).swapaxes(1,2).reshape(b,t,width)
    y = x + apply(values,w,prefix+"out")
    hid = apply(normalized(y,w,prefix+"ff.0"),w,prefix+"ff.1")
    return y + apply(hid*ndtr(hid),w,prefix+"ff.3")


def recurrent(x,w,prefix,kind,gain):
    z = apply(normalized(x,w,prefix+"norm"),w,prefix+"projection")
    state = np.zeros_like(z[:,0])
    outputs = np.empty_like(z)
    if kind == "lif":
        decay = expit(w[prefix+"leak"])
        for j in range(z.shape[1]):
            state = state*decay + z[:,j]
            spike = state>.6
            outputs[:,j] = spike
            state[spike] = 0.
        return outputs
    grid = w[prefix+"table"]
    check(grid.shape == (2049,3))
    response = np.tanh(z)
    pos = (1+response)*(len(grid)-1)*.5
    left = np.clip(np.floor(pos).astype(np.intp),0,len(grid)-2)
    quotes = grid[left]*(left+1-pos)[...,None]+grid[left+1]*(pos-left)[...,None]
    margin = math.log(1.12)-np.log1p(gain*response)
    drift = .90*np.tanh(quotes[...,1]) - .85*np.tanh(quotes[...,0])*(.15-margin)
    decay = .89+.105*(1-quotes[...,2])
    for j in range(z.shape[1]):
        outputs[:,j] = np.log1p(gain*np.tanh(z[:,j]+3*state))/gain
        state += (1-decay[:,j])*(drift[:,j]-state)
    return outputs


def forward(tokens,w,kind,gain):
    x = w["embed.weight"][tokens] + w["pos.weight"][:tokens.shape[1]]
    for layer in range(2):
        prefix = "cells.%d." % layer
        if kind.startswith("sdpa"):
            x = attention(x,w,prefix)
        else:
            x = recurrent(x,w,prefix,kind,gain)
    return apply(x[:,33:],w,"logits")


def teacher(x,y,w,kind,gain,base):
    # Absolute and signed errors are both needed for threshold models.
    largest = signed = 0.
    valid_count = affected = disagree = total_top = 0
    for i in range(0,len(x),64):
        sl = slice(i,i+64)
        logits = forward(x[sl],w,kind,gain)
        check(np.isfinite(logits).all())
        valid = y[sl] >= 0
        chosen = np.take_along_axis(logits,np.maximum(0,y[sl])[...,None],axis=2)[...,0]
        value = chosen - logsumexp(logits,axis=2)
        delta = (value - base["logp"][sl])*valid
        valid_count += int(valid.sum())
        affected += int((np.abs(delta).max(axis=1)>.001).sum())
        largest = max(largest,float(np.abs(delta).max()))
        signed += float(delta.sum())
        key = "teacher_choice" if "teacher_choice" in base else "pred"
        disagree += int(((logits.argmax(2)!=base[key][sl])&valid).sum())
        total_top += int(valid.sum())
    check(total_top == valid_count)
    return dict(token_count=valid_count,max_logp_error=largest,
                mean_shift=signed/valid_count,teacher_top1_differences=disagree,affected_sequences=affected)


def greedy_audit(x,modes,w,kind,gain,pred):
    # A causal full pass over archived prefixes validates each next-symbol choice.
    # This is distinct from feeding our own prediction back after a mismatch.
    check(pred.min()>=0 and pred.max()<90)
    tokens = x.copy()
    tokens[:,34:] = pred[:,:-1]
    stop = np.where((pred==1).any(1),(pred==1).argmax(1)+1,17)
    cap = np.where(modes==2,max(map(len,PHRASES.values()))+2,17)
    active = np.arange(17)[None,:] < np.minimum(stop,cap)[:,None]
    diffs = 0
    gap = 0.
    discrepant = []
    for i in range(0,len(tokens),64):
        sl = slice(i,i+64)
        logits = forward(tokens[sl],w,kind,gain)
        chosen = np.take_along_axis(logits,pred[sl][...,None],2)[...,0]
        mismatch = (logits.argmax(2)!=pred[sl]) & active[sl]
        diffs += int(mismatch.sum())
        discrepant.extend((np.flatnonzero(mismatch.any(1))+i).tolist())
        gap = max(gap,float(((logits.max(2)-chosen)*active[sl]).max()))
    # Generate without archived tokens for discrepant rows and a fixed sample
    # from each mode as a separate check of the causal teacher-prefix pass.
    controls = sorted(set(discrepant + [int(np.flatnonzero(modes==m)[j]) for m in range(3) for j in range(3)]))
    indexes = np.array(controls)
    inp = x[indexes].copy()
    inp[:,34:] = 0
    generated = np.zeros((len(inp),17), dtype=int)
    done = np.zeros(len(inp), dtype=bool)
    for j in range(17):
        new = forward(inp[:,:34+j],w,kind,gain)[:,-1].argmax(1)
        live = (~done) & (j<cap[indexes])
        generated[live,j] = new[live]
        done |= generated[:,j]==1
        if j<16:
            inp[:,34+j] = generated[:,j]
    difference = (generated!=pred[indexes]).any(1)
    return dict(decisions=int(active.sum()),greedy_top1_differences=diffs,max_nonoptimal_gap=gap,
                independent_generation_rows=len(indexes),
                independent_sequence_differences=int(difference.sum()))


def exact_metrics(y,modes,scores,row):
    result = []
    for m in range(3):
        pick = modes==m
        true = y[pick]
        old = row["modalities"][m]
        valid = true>=0
        nll = -scores["logp"][pick].sum(dtype=np.float64)/int(valid.sum())
        check(abs(nll-row["nll"][m])<1e-12,"stored NLL")
        if m<2:
            valid &= (true!=1)
        pred = scores["generated"][pick]
        correct = pred==true
        n = int(valid.sum())
        hit = int((correct&valid).sum())
        exact = int((correct|~valid).all(1).sum())
        check(n == old["measure_tokens"] and abs(hit/n-old["greedy_token_acc"])<1e-12)
        check(abs(exact/len(true)-old["greedy_exact"])<1e-12)
        result.append(dict(nll=float(nll),tokens=n,correct=hit,exact=exact,examples=len(true)))
    return result

def replay(folder=None):
    raw,payload,spec = acquire(folder)
    records,size = checked_tar(raw,spec)
    print("archive",len(records),size,flush=True)
    parts, info = streams(payload)
    x,y,modes = parts[2]
    print("input split counts",info["splits"],flush=True)
    terminal = json.loads(records["terminal.json"])
    panel = json.loads(records["panel.json"])
    check(terminal["seal"] == sha(records["panel.json"]))
    check(len(terminal["rows"])==30 and len(panel)==15)
    gain = boundary_gain()
    check(0 < gain < 1)
    counts = dict(json=0,npz=0,arrays=0)
    for key,data in records.items():
        if key.endswith(".json"):
            check(isinstance(json.loads(data),(list,dict)))
            counts["json"] += 1
        else:
            check(key.endswith(".npz"))
            result = arrays(data)
            counts["npz"] += 1
            counts["arrays"] += len(result)
    check(counts["npz"]==90 and counts["json"]==20)
    print("members",counts,flush=True)
    reports = []
    for arm in ARMS:
        for seed in SEEDS:
            key = "%s-%d" % (arm,seed)
            name = key+"-seal.json"
            check(sha(records[name])==panel[name])
            study = json.loads(records[name])
            check(study["seed"]==seed and study["arm"]==arm)
            check(len(study["rows"])==2)
            for stage in study["rows"]:
                best = stage["weights"]==study["best"]
                model_name = stage["weights"]
                check(model_name.endswith(".npz") and model_name.startswith(key+"-"))
                tag = model_name[:-4]
                check(sha(records[model_name])==stage["sha256"])
                check(sha(records[stage["dev_file"]])==stage["dev_sha"])
                weights = {k:v.astype(np.float64) for k,v in arrays(records[model_name]).items()}
                held = tag+"-original-test.npz"
                row = terminal["rows"][tag]
                check(sha(records[held])==row["scores"])
                ref = arrays(records[held])
                check(ref["logp"].shape == ref["teacher_choice"].shape == ref["generated"].shape == y.shape)
                measured = exact_metrics(y,modes,ref,row)
                result = dict(model=tag,selected=best,metrics=measured,
                              width=weights["embed.weight"].shape[1],
                              parameters=row["params"])
                result.update(teacher(x,y,weights,arm,gain,ref))
                result.update(greedy_audit(x,modes,weights,arm,gain,ref["generated"]))
                reports.append(result)
        print("completed",arm,len(reports),flush=True)
    check(len(reports)==30 and sum(r["selected"] for r in reports)==15)
    totals = {k:sum(r[k] for r in reports)
              for k in ("token_count","teacher_top1_differences","affected_sequences",
                        "decisions","greedy_top1_differences","independent_generation_rows","independent_sequence_differences")}
    totals.update({k:max(abs(r[k]) for r in reports) for k in
                   ("mean_shift","max_logp_error","max_nonoptimal_gap")})
    return dict(commit=REF,parts=47,archive_sha256=sha(raw),archive_bytes=len(raw),
                expanded_bytes=size,counts=counts,inputs=info,gain=gain,totals=totals,rows=reports)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=pathlib.Path,
                        help="existing checkout containing the 47 pinned parts and the pinned input")
    parser.add_argument("--output", type=pathlib.Path,
                        help="optional new aggregate-only JSON receipt")
    options = parser.parse_args()
    report = replay(options.root)
    body = json.dumps(report,sort_keys=True,separators=(",", ":"),allow_nan=False).encode()+b"\n"
    if options.output:
        with options.output.open("xb") as f:
            f.write(body)
    print(json.dumps({k:v for k,v in report.items() if k!="rows"},sort_keys=True))
