"""Four comparisons fixed before replay, separately for each intent and teacher."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import actions as a
from ..student_teacher_crosstelecom.score import column,FIELDS,simplified

HERE,h,check = a.HERE,a.h,a.check
PRIMARY = "ART/three/pure"
BASE = "AAR/three/pure"
ISOLATED = "T/three/pure"
TEACHERS = ("gpt","claude","o4")


def fold(samples,groups):
    data = {}
    memo = {}
    for key,rows in samples.items():
        n = len(rows)
        actual = Counter(y for masks,y in rows)
        detail = Counter(y for masks,y in rows if masks[-1])
        alerts = {
            "always":tuple(F(actual[y]) for y in range(4)),
            "detail":tuple(F(detail[y]) for y in range(4)),
            "never":(F(0),)*4,
        }
        for group,mask in groups.items():
            denom = mask.bit_count()
            records = [[0]*4 for tag in a.RULES]
            for bits,y in rows:
                for j,vector in enumerate(records):
                    item = (mask,bits[j])
                    if item not in memo:
                        memo[item] = (mask&bits[j]).bit_count()
                    vector[y] += memo[item]
            for j,tag in enumerate(a.RULES):
                alerts[group+"/"+tag] = tuple(F(v,denom) for v in records[j])
        data[key] = (n,actual,alerts,None)
    return data


def evaluate(tasks):
    all_rows = list(tasks.values())
    target = sum((row[1] for row in all_rows),Counter())
    n = target.total()
    baseline = sum(F(4*(cnt[2]+cnt[3]),size) for size,cnt,_,_ in all_rows)/len(all_rows)
    score = {k:column(all_rows,k,target,n,baseline) for k in all_rows[0][2]}
    positions = score[PRIMARY]
    def test(k):
        return positions[0]-score[k][0]
    worst = min((test(k),k) for k in score
                if k!=PRIMARY and "/" in k and len(k.split("/")[0])==3)
    total = min((test(k),k) for k in score if k!=PRIMARY)
    decision = dict(source=test(BASE)>0,silent=test("never")>0,target=test(ISOLATED)>0,
                    strong=worst[0]>0,all_controls=total[0]>0,per_task=positions[13]>=0)
    return dict(tasks=len(tasks),steps=n,labels=[target[i] for i in range(4)],metrics=score,
                decision=decision,worst_budget=worst,worst_all=total)


def judge(samples,groups):
    controls = json.loads((a.train.task.HERE/"results.json").read_bytes())["studies"]
    result = {}
    for mode in a.train.MODES:
        study = {}
        for teacher in TEACHERS:
            data = {k:fold(w,groups) for k,w in samples[teacher][mode].items()}
            merged = {key:task for table in data.values() for key,task in table.items()}
            check(len(merged)==114)
            study[teacher] = {**{k:evaluate(rows) for k,rows in data.items()},"all":evaluate(merged)}
            anchor = controls[mode]["full"][teacher]
            all_tasks = study[teacher]["all"]
            check(all_tasks["labels"]==anchor["labels"])
            for k,v in all_tasks["metrics"].items():
                parts = k.split("/")
                if len(parts)==1:
                    old = k
                elif len(parts[0])==3 and "T" not in parts[0] and parts[2]!="rate":
                    old = "/".join((str(parts[0].count("R")),*parts[1:]))
                else:
                    continue
                check(simplified(v)==anchor["metrics"][old])
        cells = [study[t][d]["decision"] for t in TEACHERS for d in a.train.split.INTENTS]
        check(len(cells)==9)
        result[mode] = dict(studies=study,passed={tag:sum(row[tag] for row in cells)
                                               for tag in cells[0]})
    return result


def run(repo):
    raw = (HERE/"actions.json").read_bytes()
    recorded,clock,samples,groups = a.run(repo)
    check(json.loads(raw)==recorded)
    tick = h.now()
    result = judge(samples,groups)
    proof = sha256(json.dumps(result,default=str,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return dict(fields=FIELDS,actions=sha256(raw).hexdigest(),exact=proof,
                results=simplified(result)),dict(actions=clock,score=h.elapsed(tick))


if __name__=="__main__":
    check(len(sys.argv)==3)
    result,time = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(time,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
