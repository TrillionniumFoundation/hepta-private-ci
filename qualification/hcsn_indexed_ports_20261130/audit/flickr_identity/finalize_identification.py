"""Verify the remaining row identities and emit the official five captions for every panel image."""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import re
import zipfile

import numpy as np

from restore_exact_pairs import BOUNDS, PERM, load

TOKENIZERS=(r"[a-z0-9]+",r"[a-z]+|[0-9]+",r"[a-z]+(?:'[a-z]+)?|[0-9]+",
            r"[a-z]+",r"[\w]+",r"[a-z0-9']+",r"\b\w+\b")
EXPECTED_TEXT="4992ddc8110e9aa49da5bf698522b0c8f11c448814a488584ee6bf040e5137e7"
EXPECTED_PANEL="612f98bcaf3a61ade11e2504cd0da1620e254e5ad7006d791cd153c37944a65d"


def residual_score(i,j,names,captions,lengths,codes,table):
    values=np.zeros((5,5));facts={}
    for k,sentence in enumerate(captions[names[i]]):
        for l in range(5):
            options=[]
            for reg in TOKENIZERS:
                words=re.findall(reg,sentence.lower())[:16]
                pairs=[tuple(words[t:t+2]) for t in range(0,len(words),2)]
                equal=unequal=0
                for t,word_pair in enumerate(pairs):
                    if word_pair in table:
                        if table[word_pair]==codes[j,l,t]:equal+=1
                        else:unequal+=1
                length_error=abs(len(pairs)-int(lengths[j,l]))
                options.append((equal-3*unequal-2*length_error,equal,-unequal,-length_error,reg))
            observed=max(options);values[k,l]=observed[0];facts[k,l]=observed
    totals=values[np.arange(5),PERM].sum(1)
    best=PERM[np.nonzero(totals==max(totals))[0]]
    support=[facts[k,int(best[0,k])] for k in range(5)]
    return dict(j=j,name=names[i],score=float(totals.max()),good=sum(k[1] for k in support),
                bad=sum(-k[2] for k in support),permutations=best)


def finalize(root):
    for file,expected in (("Flickr8k_text.zip",EXPECTED_TEXT),("original-panel.npz",EXPECTED_PANEL)):
        assert hashlib.sha256((root/file).read_bytes()).hexdigest()==expected
    area=root/"identifier-restoration";record=json.loads((area/"matched-v1.json").read_text())
    names,captions,ids,lens,raw,codes,book=load(root,"[a-z0-9]+")
    saved=np.load(area/"learned-token-pairs.npz")
    table={tuple([str(left)]+([str(right)] if right else [])):int(c) for left,right,c in zip(saved["left"],saved["right"],saved["code"]) if c>=0}
    with zipfile.ZipFile(root/"Flickr8k_text.zip") as zipfile_:
        splits={name:split for split,s in (("train","train"),("validation","dev"),("test","test"))
                for name in zipfile_.read("Flickr_8k."+s+"Images.txt").decode().split()}
    rows={}
    for row in record["records"]:
        j=row["panel_image_index"];name=row["jpeg"]
        perm=[None if v is None else v["source_caption_number"] for v in row["captions_in_panel_order"]]
        rows[j]=dict(panel_image_index=j,jpeg=name,split=splits[name],captions=captions[name],
                     panel_caption_to_original=perm,method="mutual_unique_five_caption_match")
    matched={v["jpeg"] for v in rows.values()};used=set(rows)
    residual_checks=[]
    for a,b in zip(BOUNDS,BOUNDS[1:]):
        remaining_targets=sorted(set(range(a,b))-used)
        for i in range(a,b):
            if names[i] in matched:continue
            alternatives=sorted((residual_score(i,j,names,captions,raw,codes,table) for j in remaining_targets),
                                key=lambda z:-z["score"])
            top,second=alternatives[:2];j=top["j"];name=names[i]
            assert j not in rows and top["bad"]==0 and top["good"]>=16 and second["score"]<0
            lookup=[]
            for l in range(5):
                opt=np.unique(np.where(top["permutations"]==l)[1])
                lookup.append(int(opt[0]) if len(opt)==1 else None)
            rows[j]=dict(panel_image_index=j,jpeg=name,split=splits[name],captions=captions[name],
                         panel_caption_to_original=lookup,method="split_residual_frame_match",
                         agreed_frame_symbols=top["good"],runner_up_score=second["score"])
            residual_checks.append([top["good"],second["score"]])
    assert sorted(rows)==list(range(8000)) and len({v["jpeg"] for v in rows.values()})==8000
    for j,r in rows.items():
        assert r["split"]==("train" if j<6000 else "validation" if j<7000 else "test")
        assert len(r["captions"])==5 and all(r["captions"])
    output=area/"official-captions-by-panel-image.jsonl"
    body="".join(json.dumps(rows[j],ensure_ascii=False,separators=(",",":"))+"\n" for j in range(8000)).encode()
    if output.exists():assert output.read_bytes()==body
    else:output.write_bytes(body)
    return dict(bytes=len(body),sha256=hashlib.sha256(body).hexdigest(),rows=len(rows),assigned_captions=sum(len(v["captions"]) for v in rows.values()),ordered_captions=sum(k is not None for r in rows.values() for k in r["panel_caption_to_original"]),
                minimum_residual_support=min(a[0] for a in residual_checks),best_competing_score=max(a[1] for a in residual_checks),
                split_counts=dict(collections.Counter(v["split"] for v in rows.values())))


if __name__=="__main__":
    arg=argparse.ArgumentParser();arg.add_argument("root",type=Path)
    print(json.dumps(finalize(arg.parse_args().root),sort_keys=True))
