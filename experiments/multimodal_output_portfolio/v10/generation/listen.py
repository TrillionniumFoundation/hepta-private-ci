"""Unprompted ASR from re-synthesized speech, independent of the controller's posterior."""
from pathlib import Path
import hashlib,json,re,sys,subprocess
from deliver import cases,utterance,wav
from sensors import np
from language import parse
from asr_build import MODEL


def words(t):
    return re.findall("[a-z]+",t.lower())


def edit(x,y):
    v=list(range(len(y)+1))
    for i,word in enumerate(x):
        w=[i+1]
        for j,u in enumerate(y):
            w.append(min(v[j+1]+1,w[j]+1,v[j]+(word!=u)))
        v=w
    return v[-1]


def run(engine,voice="slt",tail="",alternate=None):
    binary=engine/"build/bin/whisper-cli"
    from second_asr import SECOND
    weights=engine/"tiny.en.bin" if alternate is None else alternate/"base.en.bin"
    pin=MODEL if alternate is None else SECOND
    assert hashlib.sha1(weights.read_bytes()).hexdigest()==pin
    expected=list(cases())
    rows=[]
    total=err=hits=0
    folder=Path(voice+"-audio")
    folder.mkdir(exist_ok=False)
    for i,_,caption in expected:
        a=utterance(caption+tail,voice)
        a=np.pad(a,(0,round(np.ceil(len(a)*12/16000)*16000/12)-len(a)))
        wav(folder/f"{i}.wav",a)
    args=[str(binary),"-m",str(weights),"-t","4","-l","en","-nt","-otxt","-np","-nf","-bs","1","-bo","1"]
    with (folder/"asr.log").open("wb") as out:
        subprocess.run(args+[str(folder/f"{k}.wav") for k,_,_ in expected],stdout=out,stderr=subprocess.STDOUT,check=True)
    for k,truth,caption in expected:
        hyp=(folder/f"{k}.wav.txt").read_text().strip()
        code=parse(hyp)
        ref=words(caption+tail)
        total+=len(ref)
        err+=edit(ref,words(hyp))
        hits+=int(code==list(truth))
        rows.append([k,hyp,hashlib.sha256((folder/f"{k}.wav").read_bytes()).hexdigest()])
    return dict(voice=voice,model=pin,word_errors=err,words=total,correct=hits,rows=rows)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]),sys.argv[2],alternate=Path(sys.argv[3]) if len(sys.argv)>3 else None),ensure_ascii=True,separators=(",",":")))
