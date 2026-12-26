"""Tighten a fixed cut after fixing the second gate by one-dimensional dual pricing."""
from fractions import Fraction as Q

from . import cuts as c

check=c.check
INDEX=1


def exposed(row):
    points=[]
    for item in sorted(row,key=lambda x:(x.risk,-x.score,x.code)):
        if points and (points[-1].risk==item.risk or points[-1].score>=item.score):
            continue
        while len(points)>=2:
            a,b=points[-2:]
            if (b.score-a.score)*(item.risk-b.risk)>(item.score-b.score)*(b.risk-a.risk):
                break
            points.pop()
        points.append(item)
    return points


def envelope(rows):
    slopes=[]
    for items in rows:
        points=exposed(items)
        check(points[0].risk==0)
        slopes.extend((Q(c.UNIT*(b.score-a.score),b.risk-a.risk),b.risk-a.risk)
                      for a,b in zip(points,points[1:]))
    return sorted(slopes,reverse=True)


def price(slopes,budget):
    check(budget>=0)
    for cost,size in slopes:
        if size>=budget:
            return max(0,round(cost))
        budget-=size
    return 0


def reprice(rows,fee,rate):
    total=c.BUDGET*rate-fee*c.UNIT
    new=[]
    for row in rows:
        terms=[c.UNIT*z.score-rate*z.risk for z in row]
        best=max(terms)
        total+=best
        menu=[c.Option(best-v,z.risk,z.score,z.code) for v,z in zip(terms,row,strict=True)]
        new.append(sorted(menu,key=lambda x:(x.deficit,x.risk,-x.score,x.code)))
    return c.Branch(total,rate,fee,new)


def split(branch,limit):
    saved=branch.table[INDEX]
    rows=[row for j,row in enumerate(branch.table) if j!=INDEX]
    slopes=envelope(rows)
    for entry in saved:
        if entry.deficit>branch.hi-limit*c.UNIT:
            break
        check(entry.risk<=c.BUDGET)
        local=price(slopes,c.BUDGET-entry.risk)
        modified=list(branch.table)
        modified[INDEX]=[entry]
        yield entry.code,reprice(modified,branch.fee,local)
