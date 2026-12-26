from itertools import combinations
from prefix import root
from ..direct_repeated.study import check
from .sweep import HOUR,MODES


NAMES = ("polls","wire","rounds","late","tail","escapes")


def combine(series,maximum=HOUR):
    # Each input is sorted by the inclusive right edge. First segment includes 0.
    ends = sorted({row[0] for panel in series for row in panel})
    index = [0]*len(series)
    output = []
    for end in ends:
        charges = []
        for i,panel in enumerate(series):
            while panel[index[i]][0]<end:
                index[i] += 1
            charges.append(panel[index[i]][3])
        sums = [tuple(map(sum,zip(*v,strict=True))) for v in zip(*charges,strict=True)]
        output.append((end,sums))
    check(ends[-1]==maximum,"intersection")
    return output


def classify(sequence,maximum=HOUR):
    changes = []
    sign = lambda x: (x>0)-(x<0)
    for end,value in sequence:
        if changes and sign(changes[-1][1])==sign(value):
            changes[-1][0] = end
        else:
            changes.append([end,sign(value)])
    lengths = [0,0,0]
    start = 0
    for end,s in changes:
        lengths[s+1] += end-start
        start = end
    check(sum(lengths)==maximum,"measure")
    values = [v for end,v in sequence]
    return dict(span=changes,width=lengths,least=min(values),greatest=max(values))


def compare(series,maximum=HOUR):
    data = combine(series,maximum)
    out = dict(segments=len(data),ranges={},contrasts={},digest=root(data))
    for i,name in enumerate(MODES):
        out["ranges"][name] = {key:[min(v[i][j] for _,v in data),max(v[i][j] for _,v in data)]
                               for j,key in enumerate(NAMES)}
    for a,b in combinations(range(len(MODES)),2):
        deltas = [(end,tuple(x-y for x,y in zip(v[a],v[b],strict=True))) for end,v in data]
        report = {key:classify([(end,d[j]) for end,d in deltas],maximum)
                  for j,key in enumerate(NAMES)}
        out["contrasts"][MODES[a]+"_minus_"+MODES[b]] = report
    return out
