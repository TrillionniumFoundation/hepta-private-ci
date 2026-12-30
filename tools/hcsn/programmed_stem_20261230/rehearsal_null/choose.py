"""Three selection rules. Inputs are only the frozen synthetic templates and edit lists."""
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
PINS = {
    "knowledge_distill/compress.py": "84391dc1c2e2d1d297c65b44ddb8d696b36ab8dedf179ddf6cba1737c41f0fbf",
    "knowledge_distill/LOCK.json": "17a93ec55ffdb3a55d7091f4dd1e7c0c9ada1a9e6434a5eeebd896cef47ee133",
    "knowledge_distill/readout.py": "6adde61b06d7826ab0e3dee686808d4e9ac282684c4050261d31d996ec6ba6e8",
    "knowledge_stem/WEIGHTS.json": "224b575342696dc9e5855e40869e12f908c2dfe243d56da19df83d94385ef5fb",
    "knowledge_stem/direct.py": "c97494319f6197538c55c6b77d989a81e19f427b5fb58a19688ced9712562718",
    "rehearsal/edit.py": "64bd8f59ef8c6014922457034b932cb588924b146b7561f6739a7e7d2cd37401",
    "rehearsal/CHILDREN.json": "6342f2b256ce07870586958876143717d9cbbff8015f42aa1a100dc6817165f1"
}
for name,pin in PINS.items():
    if sha256((HERE.parent/name).read_bytes()).hexdigest()!=pin:
        raise ValueError('fixed revision '+name)
sys.path.insert(0,str(HERE.parent))
from knowledge_distill.compress import compress,MODES
from rehearsal import edit as E


def check(ok,label):
    if not ok:
        raise ValueError(label)


def options():
    obj = json.loads((HERE.parent/'rehearsal/CHILDREN.json').read_bytes())['result']['guarded']
    check(tuple(MODES)==('pen','optical','voice'),'modes')
    out = {m:[None]+obj[m]['add'] for m in MODES}
    check([len(v) for v in out.values()]==[19,12,1],'widths')
    return out


def boxes():
    pen = [(i,0) for i in range(1,19)]
    optical = [(0,i) for i in range(1,12)]
    return dict(pen=pen,optical=optical,single=pen+optical,
                pair=list(product(range(1,19),range(1,12))))


def key(pair):
    return '%02d-%02d'%tuple(pair)


def pack(x):
    return json.dumps(x,sort_keys=True,separators=(',',':')).encode()+b'\n'


def self_score(full,ids,mode,choices):
    x,y = full
    check(np.array_equal(E.leaders(E.scores(x,x,y)),y),'template labels')
    current = E.leaders(E.scores(x,*E.table(full,ids,[])))
    correct = current==y
    sizes = np.bincount(y)
    out = []
    for j in choices:
        pred = E.leaders(E.scores(x,*E.table(full,ids,[] if j is None else [j])))
        now = pred==y
        gains = int(np.sum(now&~correct))
        losses = int(np.sum(~now&correct))
        count = np.bincount(y[now],minlength=10)
        by_label = tuple(Fraction(int(a),int(b)) for a,b in zip(count,sizes,strict=True))
        out.append(dict(gain=gains,loss=losses,counts=count.tolist(),rates=by_label,
                  valid=bool(j is None or (not correct[j] and gains>0 and not losses))))
    return sizes.tolist(),out


def freeze(root):
    full,ids,_,_ = compress(root)
    picks = options()
    groups = boxes()
    sizes,stats = {},{}
    for m in MODES:
        sizes[m],stats[m] = self_score(full[m],ids[m],m,picks[m])
    def get(pair):
        rows = [stats[m][k] for m,k in zip(MODES,(*pair,0),strict=True)]
        rates = [r for row in rows for r in row['rates']]
        return dict(net=sum(u['gain']-u['loss'] for u in rows),
                    macro=sum(rates,Fraction())/30,worst=min(rates),
                    valid=all(u['valid'] for u in rows))
    profiles = {pair:get(pair) for pool in groups.values() for pair in pool}
    selected = {}
    for name,pool in groups.items():
        # Original published list order throughout. No tie can consult the panels.
        chosen = {}
        for criterion in ('net','macro','worst'):
            best = max(profiles[p][criterion] for p in pool)
            ties = [key(p) for p in pool if profiles[p][criterion]==best]
            chosen[criterion] = dict(value=str(best),first=ties[0],ties=ties)
        selected[name] = chosen
    table = {m:[{k:v for k,v in z.items() if k!='rates'} for z in stats[m]] for m in MODES}
    return dict(schema='hepta.rehearsal-null.selection.v1',pins=PINS,
                selector=sha256(Path(__file__).read_bytes()).hexdigest(),
                order='published index, pen first, then optical. pairs pen major',
                selection=selected,rows=picks,counts=sizes,profiles=table,
                observations_loaded=0,external_actions=0,authority='DENY_ALL')


if __name__=='__main__':
    sys.stdout.buffer.write(pack(freeze(Path(sys.argv[1]))))
