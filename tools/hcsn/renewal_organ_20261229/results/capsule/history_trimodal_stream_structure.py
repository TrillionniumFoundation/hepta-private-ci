"""Post-lock structural audit. No historical data read or model selection."""
import argparse, hashlib, json, os, pathlib, runpy
os.environ.update(OPENBLAS_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="")
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent


def check(x):
    if not x:
        raise ValueError("grammar audit")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def lib():
    p = ROOT/"history_trimodal_stream.py"
    check(sha(p.read_bytes())=="3ed86187a73bde47d8e82403c7c889ed8e9e2d51b195723ed9329243a791969c")
    return runpy.run_path(str(p))


def pack(T):
    # 97 state-to-menu IDs, 47 menu offsets, 87 token IDs, 74 text successors.
    ids,menus,off,flat,next_text = [],[],[0],[],[]
    for s,row in enumerate(T):
        tokens = np.flatnonzero(row!=-2).tolist()
        if tokens not in menus:
            menus.append(tokens)
            flat += tokens
            off.append(len(flat))
        ids.append(menus.index(tokens))
        if s>=34:
            next_text += [int(row[i])+1 for i in tokens]
    check(list(map(len,(ids,off,flat,next_text)))==[97,47,87,74])
    return bytes(ids+off+flat+next_text)


def decode(data):
    check(len(data)==305)
    ids,off,flat,dst = data[:97],data[97:144],data[144:231],data[231:]
    check(off[0]==0 and off[-1]==87 and set(ids)==set(range(46)))
    check(all(x<y for x,y in zip(off,off[1:])))
    result = np.full((97,90),-2,dtype=int)
    n = 0
    for s,k in enumerate(ids):
        tokens = list(flat[off[k]:off[k+1]])
        check(tokens==sorted(set(tokens)) and 0<=tokens[0]<=tokens[-1]<90)
        if s<34:
            result[s,tokens] = -1 if s%17==16 else s+1
        else:
            check(n+len(tokens)<=74)
            nxt = [v-1 for v in dst[n:n+len(tokens)]]
            check(all(i==-1 or s<i<97 for i in nxt))
            result[s,tokens] = nxt
            n += len(tokens)
    check(n==74)
    return result


def rank_mod_two(M):
    # A full-rank minor modulo 2 certifies full rank over the reals.
    a = M.astype(np.uint8)%2
    pivot = 0
    for col in range(a.shape[1]):
        found = np.flatnonzero(a[pivot:,col])
        if not len(found):
            continue
        i = pivot+int(found[0])
        a[[pivot,i]] = a[[i,pivot]]
        for i in range(pivot+1,len(a)):
            if a[i,col]:
                a[i] ^= a[pivot]
        pivot += 1
    return pivot


def symbolic(T):
    M = np.unique(T!=-2,axis=0).astype(int)
    check(M.shape==(46,90))
    ranks = list(map(rank_mod_two,(M,1-M,M[1:]-M[0])))
    check(ranks==[46,46,45])
    degree = (T!=-2).sum(axis=1)
    graph = {}
    for s in reversed(range(len(T))):
        children = T[s,T[s]!=-2].tolist()
        paths = [(1,0,0,0) if q==-1 else graph[q] for q in children]
        graph[s] = (sum(p[0] for p in paths),
                    int(len(children)>1)+max(p[1] for p in paths),
                    len(children)*(len(children)>1)+min(p[2] for p in paths),
                    len(children)*(len(children)>1)+max(p[3] for p in paths))
    roots = [graph[i] for i in (0,17,34)]
    check(roots==[(2**64,16,256,256),(2**64,16,256,256),(12,3,8,13)])
    return dict(states=len(T),heads=len(M),forced_states=int((degree==1).sum()),
                distinct_singletons=int((M.sum(1)==1).sum()),allowed_edges=int((T!=-2).sum()),
                support_rank=ranks[0],complement_rank=ranks[1],difference_rank=ranks[2],
                path_count_max_branches_min_dots_max_dots=roots)


def numeric(T,z):
    # Exact dyadic controls avoid changing tie order via BLAS accumulation.
    rng = np.random.default_rng(381711)
    rows = []
    allowed = T!=-2
    for d in (18,32):
        W = rng.integers(-32,33,size=(90,d)).astype(float)
        b = rng.integers(-32,33,size=90).astype(float)
        x = rng.integers(-32,33,size=(63,d)).astype(float)
        x = np.vstack([x,np.zeros((1,d))])
        b[:] = 0.
        bank,info = z["bank"]({"logits.weight":W,"logits.bias":b},allowed)
        checks = ties = 0
        for ok in allowed:
            A,c = bank[ok.tobytes()]
            full = x@A.T+c
            tokens = np.flatnonzero(ok)
            legal = x@W[tokens].T+b[tokens]
            sparse = tokens[legal.argmax(1)]
            check(legal.min()>z["FLOOR"] and np.array_equal(legal,full[:,tokens]))
            check(np.array_equal(sparse,full.argmax(1)))
            checks += len(x)
            ties += int(((legal==legal.max(1,keepdims=True)).sum(1)>1).sum())
        rows.append(dict(width=d,heads=info["distinct_heads"],dense_bytes=info["storage_f64_bytes"],
                         compared=checks,ties=ties,errors=0))
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    args = p.parse_args()
    z = lib()
    T = z["grammar"]()
    data = pack(T)
    decoded = decode(data)
    check(np.array_equal(decoded,T))
    check((ROOT/"history_trimodal_stream.hepta").read_text()==z["source_hia"](decoded))
    proof = symbolic(decoded)
    proof.update(table_bytes=len(data),table_sha256=sha(data),cells_equal=int(T.size),
                 numerical=numeric(decoded,z))
    raw = json.dumps(proof,sort_keys=True,separators=(",",":")).encode()+b"\n"
    for suffix,b in ((".u8",data),(".json",raw)):
        path = pathlib.Path(__file__).with_suffix(suffix)
        if args.check:
            check(path.read_bytes()==b)
        else:
            with path.open("xb") as f:
                f.write(b)
    print(raw.decode())


if __name__=="__main__":
    main()
