"""Choose each method using only files through 15."""
import sys

from talk_fit import SEEDS,wire
from talk_lex import WIDTHS,assemble,design
from talk_words import bp_summary,choose,run


def development(cache,words):
    bundle,cut = assemble(cache,words,True)
    known = bundle.sources<cut
    y,truth = bundle.labels[known],bundle.labels[~known]
    direct,bp,records = {},{},{}
    for width in WIDTHS:
        for unit in (False,True):
            all_x = design(bundle,width,unit)
            x,z = all_x[known],all_x[~known]
            key = f"{width}_{int(unit)}_"
            for penalty in (1,8,64):
                direct[key+str(penalty)] = run(x,z,y,truth,"direct",penalty)[0]
            rows = [run(x,z,y,truth,"bp",seed)[0] for seed in SEEDS]
            records[key+"0"] = rows
            bp[key+"0"] = bp_summary(rows)
    return dict(train=len(y),dev=len(truth),direct=direct,bp=bp,starts=records,
                pick=dict(direct=choose(direct),bp=choose(bp)))


if __name__=="__main__":
    print(wire(development(*sys.argv[1:])),end="")
