"""Complete the synthetic cold replay with invented final answers for formula verification only."""
from pathlib import Path
import random,sys
from lineage_source import check,wire,digest
from reg124_freeze import rows,ids,GEN,data,PANEL
from reg124_score import evaluate as transfer
from reg125_cold import consume
from reg125_score import evaluate


def test():
    check(data("reg124_frozen")["simulated"] is True)
    rng=random.Random(129)
    v=rows()
    s=data("reg125_selection")
    cold=consume(None,v)
    check(digest(cold)==data("verified")["cold"])
    def bits(n):
        return "".join(str(rng.randrange(2)) for _ in range(n))
    t=dict(input=digest(v),frozen=digest([data("reg124_rules"),data("reg124_stats")]),labels=bits(PANEL))
    c=dict(input=digest(v),frozen=digest([s["training"],s,cold]),positions=digest([ids(g,"c") for g in GEN]),
           labels=[bits(520) for g in GEN])
    for key,body in (("reg125_cold",cold),("reg125_c",c),("reg124_t",t)):
        with Path(key+".json").open("xb") as out:
            out.write(wire(body))
    a=transfer()
    b=evaluate()
    check(len(a["results"])==12 and len(b["scores"])==23)
    return dict(synthetic=True,transfer=digest(a),final=digest(b),methods=len(b["scores"]))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(test()))
