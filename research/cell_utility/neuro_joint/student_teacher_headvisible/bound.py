"""Exact action-value envelopes on public projected laws. No fresh panel is consulted."""
from collections import defaultdict
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import sys

from ..student_teacher_jointhead import minimum as m

check=m.check
HERE=Path(__file__).parent
TASKS=("air","line","literal")


def groups(repo):
    env=m.lines.u.environment(repo)
    result=defaultdict(list)
    for literal in (False,True):
        for case in m.examples(env,literal):
            panel=2 if literal else int(case.domain=="line")
            result[case.mode,len(case.state.seen)].append((panel,case))
    check(set(result)=={(mode,n) for mode in m.MODES for n in (1,2,3)})
    return result


def assemble(items,tag=False):
    blocks={}
    for target,c in items:
        x=c.features
        check(1<=len(x)<=7 and all(len(v)==85 and min(v)>=0 and max(v)<=4 for v in x))
        key=int(tag and target==2),x
        scores=blocks.setdefault(key,[[0]*len(x) for _ in TASKS])
        for i,v in enumerate(c.counts):
            scores[target][i]+=v
    return blocks


def greatest(row,ids=None):
    selected=tuple(range(len(row))) if ids is None else tuple(ids)
    best=max(row[j] for j in selected)
    return tuple(j for j in selected if row[j]==best)


def allowed(rows):
    # First hold aviation fixed, then canonical telecom, then maximize the remaining task.
    choices=None
    for row in rows:
        choices=greatest(row,choices)
    return choices


def canonical(key,rows,mode):
    x=key[1]
    j=max(range(len(x)),key=lambda i:m.r.dot(x[i],m.minimal(mode)))
    check(all(rows[t][j]==max(rows[t]) for t in (0,1)))
    return j


def envelope(blocks):
    # All nondominated slopes must meet at one of the within-key rational intersections.
    points={F(0),F(1)}
    lines=[]
    for air,left,right in blocks.values():
        choices=[(left[i],right[i]-left[i]) for i in greatest(air)]
        lines.append(choices)
        for a,b in choices:
            for c,d in choices:
                if b!=d:
                    cut=F(c-a,b-d)
                    if 0<cut<1:
                        points.add(cut)
    points=sorted(points)
    sections=[]
    for lo,hi in zip(points,points[1:]):
        mid=(lo+hi)/2
        chosen=[max(options,key=lambda item:item[0]+mid*item[1]) for options in lines]
        base=sum(pair[0] for pair in chosen)
        slope=sum(pair[1] for pair in chosen)
        if sections and sections[-1][2:]==[base,slope]:
            sections[-1][1]=str(hi)
        else:
            if sections:
                check(sections[-1][2]+lo*sections[-1][3]==base+lo*slope)
            sections.append([str(lo),str(hi),base,slope])
    return sections


def report(items,mode,tag):
    blocks=assemble(items,tag)
    actual=[0]*3
    literal=[0]*3
    control=[0]*3
    bounds=[0]*3
    states=[0]*3
    mass=[0]*3
    contradictions=[]
    witness=[]
    covered=0
    cost=0
    actions=[]
    for t,c in items:
        states[t]+=1
        bounds[t]+=max(c.counts)
        mass[t]+=c.mass
    for j,(key,values) in enumerate(blocks.items()):
        control_id=canonical(key,values,mode)
        ids=allowed(values)
        decision=ids[0]
        cost+=sum(len(row) for row in key[1])+int(tag)
        covered+=int(any(values[0]) or any(values[1]) or any(values[2]))
        actions.append(decision)
        for t in range(3):
            actual[t]+=values[t][decision]
            literal[t]+=max(values[t])
            control[t]+=values[t][control_id]
        if values[2][decision]<max(values[2]):
            contradictions.append([j,max(values[2])-values[2][decision]])
            if len(witness)<2:
                witness.append(dict(index=j,by_task=values,choices=ids,features=key[1]))
    check(control[:2]==actual[:2]==bounds[:2] and control[2]<=actual[2]<=literal[2]<=bounds[2])
    frontier=envelope(blocks)
    check(frontier[0][2]==actual[1] and frontier[0][2]+frontier[0][3]==actual[2])
    return dict(visible=len(blocks),nonempty=covered,states=states,mass=mass,observed=bounds,rule=control,
                per_task_matrix=literal,preserve=actual,conflicts=contradictions,witness=witness,
                envelope=frontier,key_bytes=cost,payload=len(actions),votes=sha256(bytes(actions)).hexdigest())


def run(repo):
    start=m.a.tick()
    all_data=groups(repo)
    summary={}
    for (mode,n),items in sorted(all_data.items()):
        normal=report(items,mode,False)
        tag=report(items,mode,True)
        check(normal["per_task_matrix"]==tag["preserve"])
        check(normal["preserve"][:2]==tag["preserve"][:2])
        summary[mode+"/"+str(n)]=dict(matrix=normal,with_bit=tag,
             bit_gain=tag["preserve"][2]-normal["preserve"][2])
    return dict(tasks=TASKS,sections=("start","end","base","slope"),rows=summary),dict(total=m.a.elapsed(start))


if __name__=="__main__":
    check(len(sys.argv)==3)
    m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
