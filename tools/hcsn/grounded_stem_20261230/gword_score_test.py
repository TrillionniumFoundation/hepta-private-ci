"""Generated non-audio records test scoring, order invariance and duplicate rejection."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import gword_score as g


def check():
    people = [f"{i:08x}" for i in range(100) if g.origin(f"{i:08x}")=="train"][:50]
    records,proposals = [],[]
    for i in range(1755):
        l,j = divmod(i,50)
        sid = people[j] if l<35 else ""
        name = f"{g.WORDS[l]}/{sid}_nohash_0.wav"
        r = dict(label=l,file=name,speaker_id=sid,utterance_id=0)
        y = i.to_bytes(4,"little") if l<35 else bytes(128000)+i.to_bytes(4,"little")
        x = y+y
        p = l-10 if 10<=l<20 else 0 if l<35 else -1
        d = j>=25 if 10<=l<20 else j>=5
        q = [v+int(d) for v in g.CUT] if l<35 else [g.BAD]*4
        flags = [v<=t for v,t in zip(q,g.CUT,strict=True)]
        records.append((x,y,r))
        proposals.append([*g.key(x,y),p,q,flags])
    def run(data,old=None):
        def corpus(_,meta):
            g.need(meta,"missing metadata")
            yield from data
        rows = sorted(proposals,key=lambda z:z[:2])
        return g.report(*g.audit(corpus,None,*g.verify_rows(rows),old or {},set()))
    reference = run(records)
    g.need(reference == run(records[::-1]),"row order")
    g.need(reference["primary"] and reference["clean_words"]==1750,"coverage")
    g.need(reference["clean"]["main"]["digits"]==[250,0,250],"boundary")
    removed = run(records,dict(test=(set(),set(),set(),{people[0]})))
    g.need(removed["clean_words"]==1715 and removed["issues"]["test_speaker"]==35,"old group")
    records[0][2]["file"] = records[0][2]["file"].replace("yes/","no/")
    g.need(run(records)["clean_words"]==1715,"mismatched directory")
    a,b,p,q,k = proposals[0]
    first = [[a,b,p,q,k]]
    for other in ([a,b,True,q,k],[a,b,p,q,[False]*4],[a,b,2,q,k],[a,b,p,[True]*4,k]):
        try:
            g.verify_rows(first+[other])
        except ValueError:
            continue
        raise AssertionError("bad row accepted")
    print("gword controls passed")


if __name__ == "__main__":
    check()
