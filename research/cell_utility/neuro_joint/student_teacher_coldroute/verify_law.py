"""Independent check using inclusion-exclusion and pivotal-set counts under the short sum cap."""
from fractions import Fraction
from itertools import combinations
from math import comb
from time import process_time_ns,perf_counter_ns
from pathlib import Path
import json
import resource
import sys
from .judge import restore
from .routes import OLD, HERE, CASES, encode, valid


def crossing(data):
    n=len(data)
    # A surviving prefix is in the union of three events, one for each deficient lane.
    missed=[0]*(n+1)
    for size in (1,2,3):
        for lanes in combinations(range(3),size):
            poly={(0,(0,)*size):1}
            for triple in data:
                newer=poly.copy()
                for (k,marginals),weight in poly.items():
                    z=tuple(a+triple[t] for a,t in zip(marginals,lanes))
                    if max(z)<24:
                        key=(k+1,z)
                        newer[key]=newer.get(key,0)+weight
                poly=newer
            for (k,_),weight in poly.items():
                missed[k]+=(-1 if size==2 else 1)*weight
    valid(missed[0]==1 and missed[-1]==0)
    s=[Fraction(value,comb(n,j)) for j,value in enumerate(missed)]
    totals=sorted(map(sum,data))
    out={}
    for k in range(1,n+1):
        mass=s[k-1]-s[k]
        if mass==0:
            continue
        valid(mass>0)
        # A qualifying k-set is a short stop iff its total is at most 117
        # and the last member is pivotal to eligibility.
        short=0
        if sum(totals[:k])<=117:
            for subset in combinations(data,k):
                v=tuple(map(sum,zip(*subset)))
                if sum(v)<=117 and min(v)>=24:
                    short+=sum(any(a<b+24 for a,b in zip(v,last)) for last in subset)
        low=Fraction(short,k*comb(n,k))
        valid(0<=low<=mass)
        if low:
            out[k,False]=low
        if low<mass:
            out[k,True]=mass-low
    # Any k-member subset must include k entries in every lane. One deficient
    # lane chosen first in ascending order attains the extreme waiting bound.
    cap=1+max(k for i in range(3) for k in range(n)
              if sum(sorted(r[i] for r in data)[:k])<24)
    valid(cap==max(k for k,_ in out))
    return out


def verify(repo):
    values=json.loads((HERE/"cold_law.json").read_bytes())["laws"]
    archive=json.loads((OLD/"actions.json").read_bytes())["conditions"]
    rows=restore(repo)
    valid(set(rows)==set(values))
    results={}
    for topic,groups in rows.items():
        counts=[tuple(sum(t==i for _,t,_,_ in group) for i in range(3)) for group in groups]
        valid(list(map(sum,counts))==archive[topic+"/forward"]["families"])
        valid(list(map(sum,reversed(counts)))==archive[topic+"/reverse"]["families"])
        recorded=values[topic]
        law=crossing(counts)
        valid(sum(law.values())==1 and max(k for k,_ in law)<len(groups))
        valid(recorded["distribution"]==[[k,h,str(v)] for (k,h),v in sorted(law.items())])
        first=sum(v for (k,h),v in law.items() if k==1)
        mean=sum(k*v for (k,h),v in law.items())
        for meta in CASES.values():
            if meta[0]!=topic:
                continue
            chosen=sum(v for (k,h),v in law.items() if
                       {"short":k==1,"long":k>1,"count":h}[meta[5]])
            valid(Fraction(recorded["left"])==chosen)
        valid(int(recorded["families"])==len(groups))
        valid(Fraction(recorded["expected_cold"])==mean and Fraction(recorded["first"])==first)
        results[topic]=dict(min_prefix=min(k for k,_ in law),max_prefix=max(k for k,_ in law),
                            states=len(law),expected_ready_bytes=str(mean+1),
                            expected_activations=str(len(groups)-mean))
    return results


if __name__=="__main__":
    start,cpu=perf_counter_ns(),process_time_ns()
    check=verify(Path(sys.argv[1]))
    sys.stdout.buffer.write(encode(dict(check=check,wall_ns=perf_counter_ns()-start,
                                       cpu_ns=process_time_ns()-cpu,
                                       peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)))
