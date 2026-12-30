"""Re-evaluate only the existing 6.1.1 calibration panel, no extra audio source."""
import hashlib
import json
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import noise_read_eval as ev
import noise_floor as read


def run():
    panel=(HERE/"noise_read_alt.json").read_bytes()
    ev.check(ev.sha(panel)=="73e592383072d337568ef2a01f50c1a4465fa58c43fb3bf68e90137faa9a71a4","wrong panel")
    data=json.loads(panel)
    env,_,_=ev.sources(HERE)
    h=hashlib.sha256()
    for w in read.nr.base.WORDS:
        pcm=read.nr.base._synthesize(w)
        h.update(len(pcm).to_bytes(8,"big")+pcm)
    ev.check(h.hexdigest()==data["template_sha256"],"reference")
    out={k:dict(hits=0,wrong=0,aliases=0,new_aliases=0,lost=0,qualified=0,noise_hits=0,
                other_digits=0,denial=0,unrelated=0,by_group=[]) for k in read.HEADS}
    for iv,v in enumerate(env["VOICES"]):
        raw=[env["speak"](w,v) for w in env["WORDS"]]
        for m in env["MODES"]:
            pcms=[env["transform"](b,m,iv*26+i) for i,b in enumerate(raw)]
            ev.check(ev.sha(b"".join(pcms))==data["inputs"][v][m],"input")
            y=[read.attempts(b) for b in pcms]
            old=data["cells"][v][m]["baseline"]["outputs"]
            ev.check("".join(r["baseline"] for r in y)==old,"old outputs")
            for k,s in out.items():
                txt="".join(r[k] for r in y)
                q=ev.assess(txt,10)
                s["hits"]+=q["hits"]
                s["aliases"]+=q["aliases"]
                s["wrong"]+=q["wrong_targets"]
                s["qualified"]+=int(q["qualified"])
                s["other_digits"]+=q["other_digit_aliases"]
                s["denial"]+=q["denial_aliases"]
                s["unrelated"]+=q["unrelated_aliases"]
                s["new_aliases"]+=sum(i not in (1,4) and old[i]=="?" and z!="?" for i,z in enumerate(txt))
                s["lost"]+=sum(old[i]==str(i) and txt[i]!=old[i] for i in (1,4))
                if "white" in m:
                    s["noise_hits"]+=q["hits"]
                s["by_group"].append([q["hits"],q["aliases"]])
    return dict(targets=36,noisy_targets=12,nontargets=432,development=True,release=False,
                groups=[[v,m] for v in env["VOICES"] for m in env["MODES"]],results=out)

if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
