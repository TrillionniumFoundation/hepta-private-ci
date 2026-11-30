"""Check every image assignment using token-pair codes learned on other photograph folds."""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import re

import numpy as np

from restore_exact_pairs import load

TOKENIZERS=(r"[a-z0-9]+",r"[a-z]+|[0-9]+",r"[a-z]+(?:'[a-z]+)?|[0-9]+",r"[a-z]+")
FOLDS=5


def words(s,rx):
    tokens=re.findall(rx,s.lower())[:16]
    return [tuple(tokens[i:i+2]) for i in range(0,len(tokens),2)]


def verify(root):
    area=root/"identifier-restoration";raw_source=(area/"official-captions-by-panel-image.jsonl").read_bytes()
    rec=[json.loads(l) for l in raw_source.splitlines()]
    _,_,_,_,lengths,codes,_=load(root,"[a-z0-9]+")
    n=len(rec)
    groups=np.array([int(hashlib.sha256(row["jpeg"].encode()).hexdigest()[:8],16)%FOLDS for row in rec])
    maps=[collections.defaultdict(lambda:collections.Counter()) for t in range(FOLDS)]
    # Each photograph contributes at most one supporting vote per (token pair, seven-channel code).
    for j,row in enumerate(rec):
        unique=set()
        for l,k in enumerate(row["panel_caption_to_original"]):
            if k is None:continue
            for t,word_pair in enumerate(words(row["captions"][k],TOKENIZERS[0])):
                unique.add((word_pair,int(codes[j,l,t])))
        for pair,code in unique:maps[groups[j]][pair][code]+=1
    posts=collections.defaultdict(set)
    for j in range(n):
        for l in range(5):
            for t in range(int(lengths[j,l])):
                posts[(t,int(codes[j,l,t]))].add(5*j+l)
    stats=[]
    for fold in range(FOLDS):
        votes=collections.defaultdict(collections.Counter)
        for i in range(FOLDS):
            if i==fold:continue
            for p,v in maps[i].items():votes[p].update(v)
        dictionary={p:next(iter(v)) for p,v in votes.items() if len(v)==1 and sum(v.values())>=2}
        counts=[];wrong=0
        for j in np.nonzero(groups==fold)[0]:
            photo=rec[j];unique_source_caption_count=0;accurate=0;poor=0
            for s in photo["captions"]:
                candidates=set()
                for rx in TOKENIZERS:
                    ctx=words(s,rx);known=[posts[(t,dictionary[x])] for t,x in enumerate(ctx) if x in dictionary]
                    if len(known)<2:continue
                    surviving=set.intersection(*sorted(known,key=len))
                    candidates.update(v//5 for v in surviving if int(lengths[v//5,v%5])==max(1,len(ctx)))
                if len(candidates)==1:
                    unique_source_caption_count+=1
                    if int(j) in candidates:accurate+=1
                    else:poor+=1
            counts.append([int(j),unique_source_caption_count,accurate,poor])
            wrong+=poor
        a=np.array(counts);stats.extend(counts)
        print('fold',fold,len(a),'uniquely supported',int(sum(a[:,2]>0)),'ambiguous/contrary captions',wrong,flush=True)
    t=np.asarray(stats);t=t[np.argsort(t[:,0])]
    assert len(t)==8000
    folds=[]
    for ind in range(2):
        path=root/("independent-seed-"+str(ind))/"identifier-restoration/matched-v1.json"
        if path.exists():
            x=json.loads(path.read_text())
            failures=[r["panel_image_index"] for r in x["records"] if rec[r["panel_image_index"]]["jpeg"]!=r["jpeg"]]
            folds.append(dict(seed_partition=ind,seed_dictionary_size=x["initial_dictionary"],rows=len(x["records"]),disagreements_with_complete_map=failures))
    return dict(manifest_sha256=hashlib.sha256(raw_source).hexdigest(),disjoint_seed_repeats=folds,held_photograph_folds=FOLDS,
                required_dictionary_support="at least two different non-held photographs and identical observed code",
                lookup_universe="all 40,000 panel captions; check required two observed frame positions",
                certified_by_individual_official_caption=int(sum(t[:,2]>0)),
                certified_by_at_least_two_individual_official_captions=int(sum(t[:,2]>=2)),
                certified_by_at_least_three_individual_official_captions=int(sum(t[:,2]>=3)),
                uniquely_supported_official_captions=int(t[:,2].sum()),contrary_unique_captions=int(t[:,3].sum()),
                per_split_unique_photo_witnesses=[int(sum(t[a:b,2]>0)) for a,b in ((0,6000),(6000,7000),(7000,8000))],
                photos_without_individual_witness=int(sum(t[:,2]==0)),observations=[int(x) for x in np.bincount(t[:,2],minlength=6)])


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("result",type=Path);o=p.parse_args()
    result=verify(o.root)
    with o.result.open("x") as stream:json.dump(result,stream,indent=2,sort_keys=True);stream.write("\n")
    print(json.dumps(result),flush=True)
