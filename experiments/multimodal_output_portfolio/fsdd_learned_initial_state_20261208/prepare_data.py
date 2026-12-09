"""Materialize the fixed FSDD Git revision and the specified out-of-sample recordings."""
import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import urllib.request
import wave
import zipfile


COMMIT = "26eb9aaf76e81b692f806f9140c2d2777410d7a1"
TRAIN = ("george", "jackson", "lucas", "nicolas")
EVAL = ("theo", "yweweler")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check(value, note):
    if not value:
        raise ValueError(note)


def fetch(url, maximum):
    req = urllib.request.Request(url,headers={"User-Agent":"hepta-fsdd-immutable-data"})
    with urllib.request.urlopen(req,timeout=60) as response:
        data = response.read(maximum+1)
    check(len(data)<=maximum,"Transport exceeds registered byte bound")
    return data


def main():
    p=argparse.ArgumentParser()
    p.add_argument("old",type=Path)
    p.add_argument("fresh",type=Path)
    args=p.parse_args()
    out=args.fresh;out.mkdir(exist_ok=False)
    oldf=args.old/"DATA.json";old=oldf.read_bytes()
    check(sha(old)=="bb1d44244adc7e8001ef5357630f096d3faa7b84fd4c873ca62f08777d554c73","Original population")
    previous=json.loads(old)["items"]
    already={r["git_blob"] for r in previous}
    trees=fetch("https://api.github.com/repos/Jakobovski/free-spoken-digit-dataset/git/trees/"+COMMIT+"?recursive=1",4*2**20)
    g=json.loads(trees)
    check(g["truncated"] is False and "tree" in g,"Complete original public Git tree")
    files={r["path"]:r for r in g["tree"] if r["type"]=="blob"}
    zipped=fetch("https://codeload.github.com/Jakobovski/free-spoken-digit-dataset/zip/"+COMMIT,32*2**20)
    (out/"PINNED_GIT_TREE.json").write_bytes(trees)
    cases=[]; pcm=set();ziproot="free-spoken-digit-dataset-"+COMMIT+"/"
    with zipfile.ZipFile(io.BytesIO(zipped)) as f:
        check(len(f.namelist())==len(set(f.namelist())),"Repeated ZIP member")
        for split,speakers,reps in (("train",TRAIN,range(5,13)),("evaluation",EVAL,range(20,25))):
            for speaker in speakers:
                for digit in range(10):
                    for number in reps:
                        rel=f"recordings/{digit}_{speaker}_{number}.wav"
                        raw=f.read(ziproot+rel);git=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\x00"+raw).hexdigest()
                        check(files[rel]["sha"]==git and files[rel]["size"]==len(raw),"Exact Git WAV")
                        if split=="train":
                            par=next(r for r in previous if (r["speaker"],r["digit"],r["rep"])==(speaker,digit,number))
                            check(par["git_blob"]==git and par["sha256"]==sha(raw) and raw==(args.old/par["path"]).read_bytes(),"Original training bytes")
                        else:
                            check(git not in already,"Evaluation utterance was previously used")
                        path=out/rel;path.parent.mkdir(exist_ok=True,parents=True);path.write_bytes(raw)
                        with wave.open(io.BytesIO(raw),"rb") as wav:
                            check((wav.getframerate(),wav.getnchannels(),wav.getsampwidth(),wav.getcomptype())==(8000,1,2,"NONE"),"Original WAV format")
                            payload=wav.readframes(wav.getnframes()+1)
                            check(len(payload)==2*wav.getnframes()>0,"Complete audio frames")
                        h=sha(payload);check(h not in pcm,"Cross-case duplicated PCM");pcm.add(h)
                        cases.append({"split":split,"speaker":speaker,"digit":digit,"rep":number,"path":rel,"git_blob":git,
                                      "sha256":sha(raw),"pcm_sha256":h,"bytes":len(raw)})
    check(Counter(x["split"] for x in cases)=={"train":320,"evaluation":100},"Original population")
    record={"commit":COMMIT,"tree_sha256":sha(trees),"zip_sha256":sha(zipped),"zip_bytes":len(zipped),
            "faces_or_transcripts_used":False,"old_data_sha256":sha(old),"new_evaluation_blob_ids_disjoint_from_all_original_420":True,
            "license":"Free Spoken Digit Dataset, Zohar Jackson and contributors, CC BY-SA 4.0 International.",
            "cases":cases}
    (out/"DATA_V2.json").write_text(json.dumps(record,sort_keys=True,indent=2)+"\n")
    print(json.dumps({"cases":len(cases),"original_training_reused":320,"fresh_evaluation":100,"data_sha256":sha((out/"DATA_V2.json").read_bytes()),
                      "complete_pcm_distinct":len(pcm),"new_neural_calls":0,"new_provider_calls":0}))


if __name__=="__main__":
    main()
