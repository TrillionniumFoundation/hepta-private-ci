"""Reconstruct all pinned Git trees from the compressed inventory and verify the root."""
from collections import Counter, defaultdict
import gzip
import hashlib
import json
from pathlib import Path
from audit_tree import PIN, ROOT


def verify(text):
    children = defaultdict(list)
    hashes = {"": ROOT}
    unique = set()
    by_root = Counter()
    nbytes = 0
    blobs = []
    for line in text.splitlines():
        path, mode, obj, sha, size = line.split("\t")
        parent, _, name = path.rpartition("/")
        if path in unique:
            raise ValueError(f"duplicate path {path}")
        unique.add(path)
        if obj == "tree":
            hashes[path] = sha
        else:
            assert obj == "blob"
            by_root[path.split("/", 1)[0]] += 1
            nbytes += int(size)
            blobs.append((path, sha))
        key = name.encode()+ (b"/" if obj=="tree" else b"")
        entry = (mode.lstrip("0")+" "+name).encode()+b"\0"+bytes.fromhex(sha)
        children[parent].append((key,entry))
    assert set(hashes)==set(children)
    for name, items in children.items():
        content = b"".join(entry for _,entry in sorted(items))
        sha = hashlib.sha1(f"tree {len(content)}\0".encode()+content).hexdigest()
        if sha != hashes[name]:
            raise ValueError((name,sha,hashes[name]))
    digest = hashlib.sha256()
    for path, sha in sorted(blobs):
        digest.update(path.encode()+b"\0"+sha.encode()+b"\n")
    return {"ref":PIN, "tree":ROOT, "files":len(blobs), "directories_excluding_root":len(hashes)-1,
            "sum_blob_sizes":nbytes, "files_by_root":by_root,"path_hash":digest.hexdigest(),
            "hcsn_named_files":sum("hcsn" in p.lower() for p,_ in blobs),
            "hepta_neuron_files":sum(p.startswith("codex-rs/hepta-neuron/") for p,_ in blobs),
            "rust_files":sum(p.endswith(".rs") for p,_ in blobs)}


if __name__ == "__main__":
    data = verify(gzip.decompress(Path("inventory.tsv.gz").read_bytes()).decode())
    print(json.dumps(data,indent=2,sort_keys=True))
