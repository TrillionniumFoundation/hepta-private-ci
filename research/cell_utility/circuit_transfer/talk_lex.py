"""Rebuild only the first visible utterance. Local hash arrays are sensitive."""
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
import sys
import zlib

import numpy as np
import scipy.sparse as sparse

from talk_data import INFO, blob, encoder, load, need
from talk_design import block, code

WIDTHS = (144,512,1024,2048)


def first(dialog,module):
    turns = dialog["utterances"]
    for i,t in enumerate(turns[:-1]):
        if t["speaker"] == "user" and turns[i+1]["speaker"] == "assistant":
            return module.words(t["text"])
    raise ValueError("no applicable boundary")


def tokenize(repo, script, cache, folder, parts=range(20)):
    module = encoder(script)
    root = Path(folder)
    root.mkdir(mode=0o700,exist_ok=True)
    need(not root.is_symlink() and root.stat().st_mode & 0o077 == 0)
    for i in parts:
        dest = root/f"{i}.npz"
        need(not dest.is_symlink())
        if dest.exists():
            continue
        spec = INFO["files"][i]
        data = load(cache,i)
        raw = subprocess.check_output(["git","--no-lazy-fetch","-C",repo,"cat-file","blob",spec["sha"]])
        need(len(raw)==spec["size"] and blob(raw)==spec["sha"])
        h,start,length = [],[0],[]
        for j,dialog in enumerate(json.loads(raw)):
            tokens = first(dialog,module)
            x = module.encode(tokens,[],0)
            need(np.array_equal(x,data["x"][data["offset"][j]]))
            length.append(min(6,len(tokens)//3))
            for token in [*tokens,*(u+" "+v for u,v in zip(tokens,tokens[1:]))]:
                h.append(zlib.crc32(token.encode()))
            start.append(len(h))
        need(len(length) == len(data["keys"]))
        with dest.open("xb") as f:
            np.savez(f,h=np.asarray(h,dtype=np.uint32),offset=np.array(start),length=np.array(length))
        print(i,len(length),len(h),flush=True)


@dataclass
class Package:
    labels: np.ndarray
    sources: np.ndarray
    lexical: list
    old: np.ndarray
    sizes: np.ndarray


def assemble(cache,folder,development):
    cutoff = 12 if development else 16
    known = set()
    cols,words,labels,sources,lengths = [],[],[],[],[]
    for i in range(cutoff+4):
        data = load(cache,i)
        with np.load(Path(folder)/f"{i}.npz",allow_pickle=False) as pack:
            hashes,offset,length = [pack[k] for k in ("h","offset","length")]
        need(len(offset)==len(data["keys"])+1 and offset[-1]==len(hashes))
        mask = []
        for j,key in enumerate(data["keys"]):
            fresh = i<cutoff or key not in known
            known.add(key)
            mask.append(fresh)
            if fresh:
                words.append(hashes[offset[j]:offset[j+1]].tolist())
                lengths.append(int(length[j]))
        part = block(i,data,np.array(mask),1)
        labels.append(code(part.y))
        sources.append(part.file)
        cols.append(part.z[:,32:176].astype(np.int8))
    return Package(np.concatenate(labels),np.concatenate(sources),words,np.vstack(cols),
                   np.array(lengths)),cutoff


def design(pack,width,unit):
    need(width in WIDTHS and type(unit) is bool)
    offsets,values,cols = [0],[],[]
    for h,length in zip(pack.lexical,pack.sizes,strict=True):
        counts = {}
        for token in h:
            key = token%width
            counts[key] = min(3,max(-3,counts.get(key,0)+(1 if token<2**31 else -1)))
        norm = sum(n*n for n in counts.values())**.5
        factor = 4/norm if unit and norm else 1.
        for key in sorted(counts):
            if counts[key]:
                cols.append(key)
                values.append(factor*counts[key])
        cols.extend((width+int(length),width+7))
        values.extend((1.,1.))
        offsets.append(len(cols))
    x = sparse.csr_matrix((values,cols,offsets),shape=(len(pack.labels),width+8))
    if width == 144 and not unit:
        need(np.array_equal(x[:,:width].toarray(),pack.old))
    return x


if __name__=="__main__":
    tokenize(*sys.argv[1:])
