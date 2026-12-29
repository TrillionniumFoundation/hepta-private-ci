"""Verify substage names, order, clock containment and conservation independently."""
from collections import Counter
from itertools import pairwise

BEFORE={
    'fixture':'fleet copy registry actor_db trust ingress',
    'attached':'preflight runner',
    'decision':'verify_record requested selected signed admitted',
    'dispatched':'witness',
    'memory':'install sensor_db source remember',
    'observed':'spawned bound auth_pair bad_sig_checked append',
}

def timeline(stages):
    names=[]
    for k in stages:
        for label in BEFORE.get(k,'').split():
            names.append(('SUBPOINT',label))
        names.append(('CPUPOINT',k))
    if len(stages)!=39 or len(names)!=131:
        raise ValueError('unexpected timeline')
    return names

def decompose(logs,stages,segments):
    times=timeline(stages)
    accum=[0]*len(times)
    for record in logs:
        marks=[line.split() for line in record.decode().splitlines() if line.startswith(('SUBPOINT ','CPUPOINT '))]
        if len(marks)!=len(times):raise ValueError('missing marks')
        last=0
        for j,((tag,label),row) in enumerate(zip(times,marks,strict=True)):
            if len(row)!=3 or row[:2]!=[tag,label] or not row[2].isascii() or not row[2].isdigit():
                raise ValueError('wrong mark')
            v=int(row[2])
            if not 0<last<=v<1<<63 and not (j==0 and 0<v<1<<63):raise ValueError('clock order')
            accum[j]+=v-last
            last=v
    rec=[]
    group=Counter()
    subtotal=0
    for (tag,label),n in zip(times,accum,strict=True):
        subtotal+=n
        group[label]+=n
        if tag=='CPUPOINT':
            rec.append(subtotal)
            subtotal=0
    if rec!=segments or subtotal or sum(group.values())!=sum(segments):
        raise ValueError('CPU conservation')
    return dict(extra_marks=92*len(logs),exclusive_parent_cpu_ns=dict(group),segments_ns=accum)
