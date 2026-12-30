"""Recover fixed 2x2 decisions using the known label-assisted three-way panel."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
os.environ["TMPDIR"]=tempfile.tempdir=str(HERE)
sys.path.insert(0,str(HERE.parent))
import numpy as np
from run_stem import Offline, p
from digit_pipeline.panel import panel, placement

PINS={
    "standalone/RESULTS.json":"42eb118a2be776a4bff3e47bbc3a4b533a1ae1c3b87b952c2e09f257112ab01c",
    "run_stem.py":"6ad4049a18a395644388ec165923013a9bc0ddd89ee2a072f5672e68a697bc3a",
    "audio_weights.json":"e1f166207acf5fbe44a047f0bada30e8a35b2bc25dff188b2c6d14bdbe7c4150",
    "digit_pipeline/panel.py":"b60718eb797c425d510459f54ec5baa6aa962d48b1065a3042da5edb039335cf",
    "digit_pipeline/pipeline.py":"5574996a1072d0eaffa319cd23612820a1421bfbcb83c8d03ec5455aa12b9f4d",
}
PROTOCOL="81637f93f50699f93f0fd2be598030a20ed4bf0165127cc5b53f7bcdbecaf8e2"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inputs(data):
    for name,key in PINS.items():
        assert sha((HERE.parent/name).read_bytes())==key, name
    assert sha((HERE/"PROTOCOL_ZH.md").read_bytes())==PROTOCOL
    rows,metadata=panel(data)
    original=Offline("inherited")
    changed=Offline("balanced")
    base=original.observe(rows)
    images=changed.scores([r.optical for r in rows])
    pcm=np.zeros((len(rows),4096),np.float32)
    lengths=np.empty(len(rows),np.int32)
    for i,r in enumerate(rows):
        n=len(r.voice)
        pcm[i,:n]=r.voice.astype(np.float32)/32768
        lengths[i]=n
    first=p.sound.v1.logits(pcm,lengths)
    leaders=[]
    for i,d in enumerate(base):
        leader=lambda values:p.unique(p.ranked(values))
        leads=(d["pen"]["leader"],d["optical"]["leader"],leader(images[i]),leader(first[i]),d["voice"]["leader"])
        assert all(type(a)==int and 0<=a<=9 for a in leads)
        leaders.append(leads)
    return metadata,leaders


def mixed(meta):
    # All labels and pairing are confined to this offline generator.
    groups={}
    for i,(d,s,_,_) in enumerate(meta):
        groups.setdefault((s,d),[]).append(i)
    for x in groups.values():
        x.sort(key=lambda i:sha(f"credit-mix-v1/{i}".encode()))
        assert len(x)==25
    perm=list(range(len(meta)))
    for (s,d),ids in groups.items():
        for i,j in zip(ids[:12],groups[s,(d+1)%10][:12],strict=True):
            perm[i]=j
    assert sorted(perm)==list(range(500))
    return perm


def encode(meta,leaders,indices):
    speakers={}
    for i,j in enumerate(indices):
        d,s,_,_=meta[i]
        digit,person,_,_=meta[j]
        assert person==s and digit in (d,(d+1)%10)
        h,_,_,v1,v2=leaders[i]
        _,o0,o1,_,_=leaders[j]
        bits=[int(h==opt==voice) for voice in (v1,v2) for opt in (o0,o1)]
        code=sum(k<<bit for bit,k in enumerate(bits))
        record=speakers.setdefault(s,dict(votes="",reward="",aligned=0,order=[]))
        record["votes"]+=format(code,"x")
        record["reward"]+=str(int(h==d==digit))
        record["aligned"]+=int(d==digit)
        record["order"].append([i,j])
    for row in speakers.values():
        row["assignment_sha256"]=sha(p.encode(row.pop("order")))
        assert len(row["votes"])==len(row["reward"])==250
    return speakers


def run(data):
    meta,leaders=inputs(data)
    reference=json.loads((HERE.parent/"standalone/RESULTS.json").read_bytes())["by_version"]
    scenarios={}
    for name in ("mixed","aligned","shift_optical"):
        indices=mixed(meta) if name=="mixed" else placement(meta,name)["optical"]
        groups=encode(meta,leaders,indices)
        assert set(groups)=={"theo","yweweler"}
        if name=="mixed":
            assert all(d["aligned"]==130 for d in groups.values())
        else:
            for j,arm in [(2,"inherited"),(3,"balanced")]:
                actual=[(int(a,16)>>j&1,int(b)) for row in groups.values()
                        for a,b in zip(row["votes"],row["reward"],strict=True)]
                expected=reference[arm][name]
                assert sum(a for a,_ in actual)==expected["proposals_if_selected"]
                assert sum(a*b for a,b in actual)==expected["accepted_correct"]
        scenarios[name]=groups
    return dict(known_replay=True, authority="DENY_ALL", executed=False, protocol=PROTOCOL,
                pins=PINS,source=sha(Path(__file__).read_bytes()),
                sensor_leaders_sha256=sha(p.encode(leaders)), scenarios=scenarios)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
