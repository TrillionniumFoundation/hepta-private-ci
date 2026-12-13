"""Join input identities, words, every decoded frame, audio track checks and unprompted speech."""
from replay import rows,selected,ROOT,json
from review import tokens,edit,load
from language import parse
from deliver import cases
from second_asr import SECOND
from math import comb


def score(records,sentences,check,asr):
    assert asr["model"]==SECOND and asr["voice"]=="slt"
    packet=[]
    words=errors=0
    for r,(k,code,text),video,(j,hyp,sha) in zip(records,sentences,check["checks"],asr["rows"],strict=True):
        assert k==j==r["case"]==video["index"] and list(code)==r["inferred"]
        assert video["speech_sha"]==sha
        visuals=video["valid"] and video["decoded"]==parse(text)==list(code)
        speech=parse(" ".join(tokens(hyp)))==list(code)
        grounded=r["inferred"]==r["requested"]
        packet.append([int(visuals),int(speech),int(grounded),int(visuals and speech and grounded)])
        errors+=edit(tokens(text),tokens(hyp))
        words+=len(tokens(text))
    return dict(n=len(packet),totals=[sum(v) for v in zip(*packet)],errors=errors,words=words,rows=packet)


def compare():
    a,b=load("cases"),rows()
    assert all(r["input_sha_chain"]==s["input_sha_chain"] and r["requested"]==s["requested"]
               for r,s in zip(a,b,strict=True))
    x=score(a,cases(),load("checked"),load("asr_base_slt"))
    y=score(b,selected(),load("revised_checks"),load("revised_asr"))
    gain=sum(row[-1]<col[-1] for row,col in zip(x["rows"],y["rows"]))
    harm=sum(row[-1]>col[-1] for row,col in zip(x["rows"],y["rows"]))
    n=gain+harm
    p=min(1.,2*sum(comb(n,k) for k in range(min(gain,harm)+1))/2**n)
    return dict(initial=x,revised=y,improved=gain,regressed=harm,discordant_sign_check=p)


if __name__=="__main__":
    print(json.dumps(compare(),separators=(",",":"),allow_nan=False))
