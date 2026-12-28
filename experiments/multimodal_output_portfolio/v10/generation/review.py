"""Audio checks following REVIEW.md. Decider and measurement models use distinct weights."""
import json,re
from deliver import cases,ROOT
from listen import edit
from language import parse,WORDS
from asr_build import MODEL
from second_asr import SECOND
from sensors import np


def tokens(s):
    s=re.sub(r"\b[1234]\b",lambda match:WORDS[0][int(match.group())-1],s.lower())
    return re.findall(r"[a-z]+|[0-9]+",s)


def load(name):
    return json.loads((ROOT/(name+".json")).read_text())


def evaluate():
    truth=load("cases")
    checked=load("checked")["checks"]
    files=[[load("asr_"+prefix+v) for v in ("slt","rms")] for prefix in ("","base_")]
    assert all(x["model"]==(SECOND if j else MODEL) and len(x["rows"])==len(truth) and
               x["voice"]==("slt","rms")[i] for j,row in enumerate(files) for i,x in enumerate(row))
    assert MODEL!=SECOND
    stats=[]
    for k,chosen,caption in cases():
        target=truth[k]["requested"]
        assert k==checked[k]["index"]==truth[k]["case"]
        def transcribe(j,i):
            idx,text,digest=files[j][i]["rows"][k]
            assert idx==k and digest==files[1-j][i]["rows"][k][2]
            if not i:
                assert digest==checked[k]["speech_sha"]
            hyp=tokens(text)
            code=parse(" ".join(hyp))
            return [int(code==list(chosen)),int(code==target),edit(tokens(caption),hyp)]
        tiny=[transcribe(0,i) for i in (0,1)]
        retry=1-tiny[0][0]
        switched=retry*tiny[1][0]
        base=[transcribe(1,i) for i in (0,1)]
        stats.append(dict(case=k,extra=retry,switch=switched,words=len(tokens(caption)),tiny=tiny,base=base))
    n=len(stats)
    words=sum(q["words"] for q in stats)
    count=sum(q["extra"] for q in stats)
    s=np.array([q["switch"] for q in stats])
    base=np.array([q["base"] for q in stats])
    a,b=base[:,0],base[:,1]
    gate=base[np.arange(n),s]
    controls={"slt":a,"rms":b,"feedback":gate,"random_extra_expectation":a+(gate-a)*(count/n)}
    def score(sub):
        x,y,z=sub.sum(0)
        return dict(chosen=float(x/n),requested=float(y/n),wer=float(z/words))
    # Paired bootstrap of requests for the two deterministic baselines.
    boot=np.random.default_rng(109).integers(n,size=(9999,n))
    def difference(v):
        errors=(gate-v)[boot].sum(1)
        denom=np.array([q["words"] for q in stats])[boot].sum(1)
        errors=errors.astype(float)/np.stack((np.full(len(boot),n),np.full(len(boot),n),denom),1)
        return np.quantile(errors,[.025,.975],axis=0).T.tolist()
    return dict(n=n,extra=count,switches=int(s.sum()),words=words,
                tiny_stats=[score(np.array([q["tiny"][i] for q in stats])) for i in (0,1)],
                base_stats={k:score(v) for k,v in controls.items()},
                feedback_minus={k:difference(v) for k,v in list(controls.items())[:2]},
                rows=stats)


if __name__=="__main__":
    print(json.dumps(evaluate(),separators=(",",":"),allow_nan=False))
