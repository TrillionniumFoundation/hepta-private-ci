"""Count cold-prefix stopping probabilities without any new samples."""
from collections import Counter
from fractions import Fraction as F
from math import comb
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import json
import resource
import sys

from .native import inventory
from .routes import CASES,valid,encode


def advance(row,b):
    return (min(24,row[0]+b[0]),min(24,row[1]+b[1]),
            min(24,row[2]+b[2]),min(118,row[3]+sum(b)))


def stopped(lengths):
    n=len(lengths)
    counts=Counter()
    for j,last in enumerate(lengths):
        choices=[Counter({(0,0,0,0):1})]
        for i,block in enumerate(lengths):
            if i==j:
                continue
            choices.append(Counter())
            for k in range(len(choices)-2,-1,-1):
                for row,size in choices[k].items():
                    z=advance(row,block)
                    if min(z[:3])<24:
                        choices[k+1][z]+=size
            while not choices[-1]:
                choices.pop()
        for k,group in enumerate(choices):
            for row,size in group.items():
                z=advance(row,last)
                if min(z[:3])==24:
                    counts[k+1,z[-1]==118]+=size
    return {r:F(m,n*comb(n-1,r[0]-1)) for r,m in counts.items()}


def survive(lengths):
    # Drop every subset upon eligibility. Carry exact, unsaturated lane sizes.
    n=len(lengths)
    table={(0,0,0,0):1}
    for a,b,c in lengths:
        additions=Counter()
        for (k,x,y,z),weight in table.items():
            if x+a<24 or y+b<24 or z+c<24:
                additions[k+1,x+a,y+b,z+c]+=weight
        for key,weight in additions.items():
            table[key]=table.get(key,0)+weight
    sizes=Counter()
    for (k,*_),mass in table.items():
        sizes[k]+=mass
    return [F(sizes[i],comb(n,i)) for i in range(n+1)]


def analyze(values,mode,threshold):
    valid(threshold==117 if mode=="count" else threshold==1)
    table=stopped(values)
    survival=survive(values)
    valid(survival[0]==1 and survival[-1]==0 and sum(table.values())==1)
    for i in range(1,len(values)+1):
        valid(survival[i-1]-survival[i]==sum(v for (k,_),v in table.items() if k==i))
    first=F(sum(min(row)>=24 for row in values),len(values))
    valid(first==1-survival[1])
    chose=F(0)
    for (k,over),amount in table.items():
        if (over if mode=="count" else k==1 if mode=="short" else k>1):
            chose+=amount
    return dict(families=len(values),first=str(first),left=str(chose),expected_cold=str(sum(survival)),
                distribution=[[k,high,str(v)] for (k,high),v in sorted(table.items())])


def run(repo):
    cpu,wall=process_time_ns(),perf_counter_ns()
    results={}
    for topic,groups in inventory(repo).items():
        lengths=[]
        for rows in groups:
            count=Counter(t for _,t,_,_ in rows)
            lengths.append(tuple(count[j] for j in range(3)))
        # The trigger must occur with at least one future family still present.
        # This is equivalent to eligibility after deleting any one complete family.
        for j in range(len(lengths)):
            valid(min(sum(v[t] for i,v in enumerate(lengths) if i!=j)
                      for t in range(3))>=24)
        branches={(meta[5],meta[6]) for meta in CASES.values() if meta[0]==topic}
        valid(len(branches)==1)
        results[topic]=analyze(lengths,*next(iter(branches)))
    return dict(laws=results,wall_ns=perf_counter_ns()-wall,cpu_ns=process_time_ns()-cpu,
                peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(run(Path(sys.argv[1]))))
