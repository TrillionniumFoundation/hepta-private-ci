"""Aggregate split and exact-code collision audit. No archived model or score access."""
import argparse, collections, hashlib, json, lzma, os, pathlib, runpy
os.environ.update(OPENBLAS_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="")
ROOT = pathlib.Path(__file__).resolve().parent
BASE = "cdd965b1a482b96799c326f210523121ce910acb3d8e8b9488bca1fb30b9cc56"


def check(ok):
    if not ok:
        raise ValueError("group audit")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def source():
    p = ROOT/"history_trimodal.py"
    check(sha(p.read_bytes())==BASE)
    return runpy.run_path(str(p))


def group(lib,payload):
    check(sha(payload)==lib["INPUT_SHA"] and len(payload)==72604)
    unpacker = lzma.LZMADecompressor(format=lzma.FORMAT_XZ,memlimit=128*1024*1024)
    raw = unpacker.decompress(payload,max_length=24*1024*1024)
    check(unpacker.eof and not unpacker.unused_data)
    data = lib["arrays"](raw,True)
    ids = data["ids"].tolist()
    split = data["split"].astype(int).tolist()
    values = data["nibbles"].reshape(len(ids),4,4)
    check(set(split)=={0,1,2} and len(ids)==len(split))
    actors = [s.split("_")[0] for s in ids]
    phrase = [s.split("_")[1] for s in ids]
    check(set(phrase)==set(lib["PHRASES"]))
    sets = [{actors[i] for i,v in enumerate(split) if v==k} for k in range(3)]
    check(len(set.union(*sets))==sum(map(len,sets)))
    # H0/H1 depend on the held speaker only, never the label, score or media.
    ordered = sorted(sets[2],key=lambda who:sha(b"phrase-replication-01\0"+who.encode()))
    half = [set(ordered[::2]),set(ordered[1::2])]
    indices = {k:[i for i,s in enumerate(split) if s==n]
               for n,k in enumerate(("train","development","historical"))}
    for j in range(2):
        indices["H%d"%j] = [i for i in indices["historical"] if actors[i] in half[j]]
    report = {}
    for name,idx in indices.items():
        people = collections.Counter(actors[i] for i in idx)
        pair = collections.Counter((actors[i],phrase[i]) for i in idx)
        report[name] = dict(rows=len(idx),actors=len(people),actor_phrase_cells=len(pair),
                            min_actor_rows=min(people.values()),max_actor_rows=max(people.values()),
                            min_cell=min(pair.values()),max_cell=max(pair.values()),
                            complete_actors=sum(sum((k,s) in pair for s in lib["PHRASES"])==12
                                                for k in people))
    collisions = {}
    for name,x in [("visual",values[:,:,:2]),("audio",values[:,:,2:]),("joint",values)]:
        keys = [row.tobytes() for row in x]
        counts = collections.Counter(keys)
        seen = {keys[i] for i,v in enumerate(split) if v!=2}
        between = {keys[i] for i in indices["H0"]}&{keys[i] for i in indices["H1"]}
        h = collections.Counter(keys[i] for i in indices["historical"])
        collisions[name] = dict(unique=len(counts),largest_group=max(counts.values()),
                    held_unique=len(h),held_duplicate_rows=sum(v for v in h.values() if v>1),
                    held_seen_elsewhere=sum(keys[i] in seen for i in indices["historical"]),
                    between_half_codes=len(between))
    stats = dict(input_sha256=sha(payload),total=len(ids),unique_ids=len(set(ids)),
                 split_actor_disjoint=True,groups=report,collisions=collisions)
    return stats,actors,indices


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=pathlib.Path)
    parser.add_argument("--check",action="store_true")
    options = parser.parse_args()
    lib = source()
    rows,_ = lib["catalog"]()
    path,oid,n,digest = rows[-1]
    if options.root:
        data = (options.root/path).read_bytes()
    else:
        data, = list(lib["git_blobs"](rows[-1:]))
    lib["identify"](data,oid,n,digest)
    stats,_,_ = group(lib,data)
    b = json.dumps(stats,sort_keys=True,separators=(",",":")).encode()+b"\n"
    out = pathlib.Path(__file__).with_suffix(".json")
    if options.check:
        check(out.read_bytes()==b)
    else:
        with out.open("xb") as f:
            f.write(b)
    print("grouping",sha(b),b.decode())


if __name__=="__main__":
    main()
