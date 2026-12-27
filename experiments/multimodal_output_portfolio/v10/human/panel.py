"""Read pinned CREMA-D ratings locally. Do not export participant or per-record data."""
from pathlib import Path
import csv,hashlib,sys,os,time
from urllib.request import urlopen
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"v9"))
import media as m

REV="1658cd342dff90010aa843eaeebd53610a08b1dc"
PINS={
"processedResults/tabulatedVotes.csv":"774d9d759cb5caf2542758a39eca8c0f1d2777f9987ff5d5adf8066d192f377b",
"SentenceFilenames.csv":"d88cb50e84bbc30b2e159cdfc25e1cf87777ad97c7c41d6ab8f75d3383b8f740",
"finishedEmoResponses.csv":"e6d44cbbf1dca05746c789f87ecdbf975e01cb142bba88266f23189a47bb4667",
"finishedResponses.csv":"5eab9668f6adc2666b0179ae80553a50a5172dbc9812e582cd0ffa7bc0dd237e"}
KEYS="ADFHNS"
def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def files(root,fetch=False):
    if fetch:
        root.mkdir(exist_ok=True,parents=True,mode=0o700)
    for name,expected in PINS.items():
        dest=root/Path(name).name
        if not dest.exists() and fetch:
            url="https://raw.githubusercontent.com/CheyneyComputerScience/CREMA-D/"+REV+"/"+name
            for k in range(4):
                try:
                    with urlopen(url,timeout=40) as response:
                        raw=response.read()
                    if sha(raw)!=expected:
                        raise ValueError("rating source mismatch")
                    with dest.open("xb") as handle:
                        handle.write(raw)
                    break
                except OSError:
                    if k==3:
                        raise
                    time.sleep(k+1)
        if sha(dest.read_bytes())!=expected:
            raise ValueError("rating source mismatch")


def responses(root,dedup=False,local_ledger=None):
    files(root)
    def read(name):
        with (root/name).open("r",encoding="utf8",newline="") as stream:
            yield from csv.DictReader(stream)
    def timed_id(row):
        # Same arithmetic key as upstream processFinishedResponses.R.
        return 1000*int(row["sessionNums"])+100*int(row["queryType"])+int(row["questNum"])
    names=[r["Filename"] for r in read("SentenceFilenames.csv")]
    assert len(set(names))==7442
    matrix=np.zeros((len(names),3,6),dtype=np.int32)
    for r in read("tabulatedVotes.csv"):
        channel,index=divmod(int(r[""]),100000)
        assert names[index-1]==r["fileName"] and 1<=channel<=3
        freq=np.asarray([int(r[k]) for k in KEYS])
        assert freq.sum()==int(r["numResponses"]) and freq.min()>=0
        assert matrix[index-1,channel-1].sum()==0
        matrix[index-1,channel-1]=freq
    assert matrix.sum(2).min()>0
    slow=set()
    for r in read("finishedEmoResponses.csv"):
        try:
            t=float(r["ttr"])
        except ValueError:
            continue
        if t>10000:
            slow.add(timed_id(r))
    by_half=np.zeros((2,*matrix.shape),dtype=np.int32)
    group={}
    total=0
    dropped=0
    repeats=0
    seen={}
    deleted=[]
    for r in read("finishedResponses.csv"):
        total+=1
        if timed_id(r) in slow:
            dropped+=1
            continue
        reviewer=r["localid"]
        if reviewer not in group:
            group[reviewer]=hashlib.sha256(b"hepta-v10-panel-v1:"+reviewer.encode("utf8")).digest()[0]&1
        i=int(r["clipNum"])-1
        j=int(r["queryType"])-1
        assert names[i]==r["clipName"] and r["subType"]=="4"
        by_half[group[reviewer],i,j,KEYS.index(r["respEmo"])]+=1
        pair=(reviewer,i)
        rank=(int(r["sessionNums"]),int(r["pos"]),total)
        record=(rank,group[reviewer],i,j,KEYS.index(r["respEmo"]))
        if pair in seen:
            repeats+=1
            deleted.append(max(seen[pair],record))
            record=min(seen[pair],record)
        seen[pair]=record
    assert np.array_equal(matrix,by_half.sum(0)),int(abs(matrix-by_half.sum(0)).sum())
    audit=dict(total=total,dropped=dropped,kept=int(matrix.sum()),replicate_cells=int(matrix.size),
               presentations=len(names)*3,reviewers=len(group),
               halves=np.bincount(list(group.values()),minlength=2).tolist(),repeat_clip_reviewers=repeats,
               min_votes=int(matrix.sum(-1).min()),max_votes=int(matrix.sum(-1).max()))
    if dedup:
        for _,partition,i,j,k in deleted:
            by_half[partition,i,j,k]-=1
        assert by_half.min()>=0 and by_half.sum()==matrix.sum()-repeats
        matrix=by_half.sum(0)
        audit["removed_repeat"]=repeats
        if local_ledger is not None:
            assert len(local_ledger)==0
            for (reviewer,_),(_,_,i,j,k) in seen.items():
                local_ledger.append((reviewer,i,j,k))
    return {name:i for i,name in enumerate(names)},matrix,by_half,audit


def read_sets(cache,extra,root):
    data,_=m.load_cache(cache)
    other,_=m.load_cache(cache,extra)
    names,full,halves,audit=responses(root)
    samples=[]
    for a,words,label,audio,video in data+[other[2]]:
        idx=[names[f"{u+1001}_{w}_{m.LABELS[c]}_XX"] for u,w,c in zip(a,words,label,strict=True)]
        assert len(np.unique(idx))==len(idx)
        samples.append((a,words,label,audio[:,:20],video[:,:5],idx))
    flat=np.concatenate([d[5] for d in samples])
    assert len(np.unique(flat))==len(flat)
    def condition(disjoint):
        out=[]
        for k,(a,words,label,sp,v,idx) in enumerate(samples):
            counts=(halves[int(k>=2)] if disjoint else full)[idx]
            valid=counts.sum(-1).min(-1)>0
            p=counts[valid]/counts[valid].sum(-1,keepdims=True)
            y=np.array([KEYS.index(m.LABELS[t][0]) for t in label[valid]])
            out.append(dict(a=a[valid],words=np.array(words)[valid].tolist(),y=y,sp=sp[valid],v=v[valid],
                      p=p,coverage=dict(total=len(idx),kept=int(valid.sum()),actors=int(len(np.unique(a[valid]))),
                      votes=counts[valid].sum((0,2)).tolist())))
        return out
    return audit,condition(False),condition(True)


if __name__=="__main__":
    import json
    os.umask(0o077)
    root=Path(sys.argv[1])
    files(root,"--fetch" in sys.argv)
    print(json.dumps(responses(root)[-1]))
