"""Replay previously seen MASSIVE test only. Other corpora are not accepted."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import gzip
import json
import sys

ROOT = Path(__file__).resolve().parent
if __package__ in (None, ''):
    sys.path.insert(0, str(ROOT.parent))
from bilingual_slots import TASKS, parse
from calendar_eval.score import gold, pack, MARK
from clock_spans import Sensor

PINS = {
    "massive-view.gz": "2ebbcc0af2b044982df80487e07a7f3d2d0ae3b39803d296b4d50a39fc968071",
    "anno.gz": "48b669ca4046dd2d90169c87ab4e26f169d28869527cc32c2c726c80b9903af7",
}
SLOTS = ('date', 'time')
CONTEXT = {
    'en-US': dict(now='2027-01-04T10:00:00-05:00', timezone='America/New_York'),
    'zh-CN': dict(now='2027-01-04T10:00:00+08:00', timezone='Asia/Shanghai'),
}


def require(cond, msg):
    if not cond:
        raise ValueError(msg)


def check_lock():
    lock = json.loads((ROOT/'LOCK.json').read_bytes())
    for name, pin in lock['sources'].items():
        require(sha256((ROOT/name).read_bytes()).hexdigest() == pin, 'drift: ' + name)


def read(folder):
    files = []
    for name, pin in PINS.items():
        raw = gzip.decompress((folder / name).read_bytes())
        require(sha256(raw).hexdigest() == pin, 'expected seen English and Chinese projections')
        files.append(json.loads(raw))
    views, anns = files
    for language in CONTEXT:
        chosen = [(sid, x, task) for sid, x, task in views[language] if task in TASKS]
        labels = dict(anns[language])
        require(len(labels) == len(anns[language]) == len(chosen) == 498, 'bad row count')
        for sid, text, task in chosen:
            ann = labels.pop(sid)
            aligned, truth = gold(text, ann)
            require(aligned, 'inconsistent annotation content')
            yield language, task, text, truth, MARK.sub(r'\2', ann) != text
        require(not labels, 'unused annotations')


def readout(rows, text, legacy=False):
    pred = Counter()
    previous = 0
    for row in rows:
        f, a, b = row['slot'], row['start'], row['end']
        if legacy and f not in SLOTS:
            continue
        require(f in SLOTS and 0 <= a < b <= len(text) and text[a:b] == row['value'],
                'invalid output offsets')
        if not legacy:
            require(previous <= a and set(row) == {'slot','start','end','value','weight'},
                    'overlap or unexpected field')
            previous = b
        pred[(f, len(pack(text[:a])), len(pack(text[:b])))] += 1
    return pred


def overlap(s, y):
    return s[1] < y[2] and y[1] < s[2]


def reason(s, y):
    same = [j for j in y if j[0] == s[0] and overlap(s, j)]
    if any(j[1] <= s[1] and j[2] >= s[2] for j in same):
        return 'candidate_longer'
    if any(j[1] >= s[1] and j[2] <= s[2] for j in same):
        return 'candidate_shorter'
    if same:
        return 'candidate_shifted'
    return 'other_type' if any(overlap(s, j) for j in y) else 'no_overlap'


def counts(g, y):
    return Counter(n=1, tagged=int(bool(g)), labels=g.total(), extracted=y.total(),
                   matched=(g & y).total(), complete=int(g == y),
                   complete_nonempty=int(bool(g) and g == y),
                   false_positive_on_empty=int(not g and bool(y)))


def report(c):
    p, g, m = c['extracted'], c['labels'], c['matched']
    return dict(**c, precision=m/p if p else None, recall=m/g if g else None,
                f1=2*m/(p+g) if p+g else None)


def subset(x, field):
    return Counter({k:v for k,v in x.items() if k[0] == field})


def paired(old, new, g):
    return Counter(changed=int(old != new), gained_exact=int(old != g and new == g),
                   lost_exact=int(old == g and new != g),
                   gained_hits=((new & g)-(old & g)).total(),
                   lost_hits=((old & g)-(new & g)).total())


def run(folder=Path('/tmp')):
    check_lock()
    arms = {a: Sensor(mode=a) for a in ('atoms','composed','greedy','flat','full')}
    names = ('baseline', *arms)
    output = {'scope':'seen test development, actual tasks, no routing', 'pins_uncompressed':PINS,
              'model_lock':sha256((ROOT/'LOCK.json').read_bytes()).hexdigest(), 'languages':{}}
    data = list(read(folder))
    for l, ctx in CONTEXT.items():
        scores = {a: {f:Counter() for f in ('total', *SLOTS)} for a in names}
        missing = {a: {f:Counter() for f in SLOTS} for a in ('baseline','full')}
        bytask = {a: {t:Counter() for t in TASKS} for a in missing}
        differences = {a:Counter() for a in names if a != 'full'}
        need_space_alignment = 0
        for lang, task, text, g, shifted in data:
            if lang != l:
                continue
            need_space_alignment += int(shifted)
            reply = parse(task, text, **ctx)
            require(reply['authority'] == 'DENY_ALL' and not reply['executed']
                    and reply['task'] == task, 'unexpected baseline behavior')
            pred = dict(baseline=readout(reply['spans'], text, legacy=True))
            for a, arm in arms.items():
                pred[a] = readout(arm.extract(task,text), text)
            for a, y in pred.items():
                scores[a]['total'].update(counts(g,y))
                for field in SLOTS:
                    scores[a][field].update(counts(subset(g, field), subset(y, field)))
                if a in missing:
                    bytask[a][task].update(counts(g,y))
                    for s in (g-y).elements():
                        missing[a][s[0]][reason(s,y)] += 1
                if a in differences:
                    differences[a].update(paired(y, pred['full'], g))
        for a in missing:
            for f in SLOTS:
                c = scores[a][f]
                require(missing[a][f].total() == c['labels']-c['matched'], 'miss tally')
        output['languages'][l] = dict(
            aligned=498, whitespace_difference=need_space_alignment,
            scores={a:{f:report(c) for f,c in rows.items()} for a,rows in scores.items()},
            unpaired_gold_causes=missing, change_from_arm_to_full=differences,
            by_task={a:{f:report(c) for f,c in rows.items()} for a,rows in bytask.items()})
    return output


if __name__ == '__main__':
    print(json.dumps(run(*map(Path, sys.argv[1:])),sort_keys=True,indent=1,allow_nan=False))
