"""Finite improvement operator, applied to task policies and to its own representation."""
import collections,hashlib,json,os,sys,time
from pathlib import Path

SALT=b'hepta-real-meta-operator-v1'
MASSES=(0,1,4,16)
GRID=((1,1,1),(0,0,0),(3,3,3),(0,3,1),(3,0,1),(1,2,3),(2,1,0))
BOOK=[]
CPU0=time.process_time_ns()
WALL0=time.monotonic_ns()

def canon(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def get(path):return json.loads(path.read_bytes())
def write(fn,x):
    b=canon(x)
    with fn.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    return sha(b)
def scheduled(i):
    block,slot=divmod(i,8)
    return int.from_bytes(hashlib.sha256(SALT+str(block).encode()).digest(),'big')%8==slot

def priors(crates,labels,t,k):
    ps=(sum(row[t] for row in labels[:k])+1)/(k+2)
    c=collections.defaultdict(lambda:[0,0])
    for name,y in zip(crates[:k],labels[:k]):v=c[name];v[0]+=1;v[1]+=y[t]
    return ps,c

def make_windows(data,task,start,count):
    labels=data['labels'];crates=data['crates'];g,counts=priors(crates,labels,task,start)
    observed=collections.defaultdict(lambda:[0,0]);rows=[]
    for i in range(start,start+count):
        name=crates[i];y=labels[i][task];cn,cy=counts[name];n,s=observed[name]
        rows.append((cn,cy,n,s,y))
        if scheduled(i-start):rec=observed[name];rec[0]+=1;rec[1]+=y
    return g,rows

def base(theta,global_p,cn,cy):
    a=(1,4,16,64)[theta[0]];w=(0.,.25,.5,1.)[theta[1]]
    return (1-w)*((cy+a*global_p)/(cn+a))+w*global_p

def score(theta,window,tag):
    start=time.process_time_ns();g,rows=window;m=MASSES[theta[2]];loss=0.
    for cn,cy,n,s,y in rows:
        p=base(theta,g,cn,cy);p=(m*p+s)/(m+n) if m else p
        loss+=(p-y)**2
    value=loss/len(rows)
    BOOK.append(dict(tag=tag,candidate=list(theta),samples=len(rows),brier=value,cpu_ns=time.process_time_ns()-start))
    return value

def search(operator,initial,objective):
    current=tuple(initial);best=objective(current)
    for r in range(2):
        parent=current;chosen=parent
        for j in range(3):
            axis=(operator[0]+r+j)%3;inc=1+(operator[1]+j*operator[2]+r)%3
            child=list(parent);child[axis]=(child[axis]+inc)%4;child=tuple(child);trial=objective(child)
            if trial<best:best=trial;chosen=child
        current=chosen
    return current,best

def choose_grid(window,tag):
    values=[score(t,window,tag) for t in GRID];i=min(range(len(values)),key=values.__getitem__)
    return GRID[i],values[i]

def solve(src,out):
    dev=get(src/'development.json');test=get(src/'transfer.json')
    assert len(test['labels'])==test['train']+test['fit']<test['n'] and len(dev['labels'])==dev['n']
    windows=[(make_windows(dev,t,dev['train'],dev['fit']),make_windows(dev,t,dev['train']+dev['fit'],dev['n']-dev['train']-dev['fit'])) for t in range(4)]
    operators=[(0,0,0)];traces=[]
    for stage,tasks in enumerate(((0,1),(2,3))):
        par=operators[-1];meta_log=[]
        def objective(g):
            terminal=[];chosen=[]
            for t in tasks:
                inner,last=windows[t]
                theta,fit=search(g,(1,1,1),lambda u:score(u,inner,'dev-%d-%d-fit'%(stage,t)))
                chosen.append(theta);terminal.append(score(theta,last,'dev-%d-%d-terminal'%(stage,t)))
            result=sum(terminal)/len(terminal)
            meta_log.append(dict(operator=g,chosen=chosen,terminal=terminal,mean=result))
            return result
        child,quality=search(par,par,objective);assert len(meta_log)==7
        traces.append(dict(parent=par,child=child,quality=quality,queries=meta_log));operators.append(child)
    gen=write(out/'GENERATIONS.json',dict(operators=operators,training_tasks=[[0,1],[2,3]],traces=traces,implementation=sha(Path(__file__).read_bytes())))
    summaries={};seal={}
    for idx,name in enumerate(('G0','G1','G2','ordinary')):
        heads=[]
        for t in range(8):
            fit=make_windows(test,t,test['train'],test['fit']);tag='fit-transfer-%s-%d'%(name,t)
            before=len(BOOK)
            if name=='ordinary':theta,metric=choose_grid(fit,tag)
            else:theta,metric=search(operators[idx],(1,1,1),lambda u:score(u,fit,tag))
            assert len(BOOK)-before==7
            g,cc=priors(test['crates'],test['labels'],t,test['train']+test['fit'])
            heads.append(dict(theta=theta,validation_brier=metric,global_p=g,crate_base={k:base(theta,g,v[0],v[1]) for k,v in cc.items()},m=MASSES[theta[2]]))
        seal[name]=write(out/(name+'.json'),dict(name=name,genetics=gen,heads=heads));summaries[name]=[h['theta'] for h in heads]
    costs=collections.Counter();examples=collections.Counter()
    for row in BOOK:
        phase='transfer_fit' if row['tag'].startswith('fit-transfer') else 'operator_development';costs[phase]+=1;examples[phase]+=row['samples']
    log_sha=write(out/'OBJECTIVE-CALLS.json',BOOK)
    result=dict(seals=seal,generations=operators,genes_by_target=summaries,development_operator_objective_queries=14,scored_windows=dict(costs),scored_row_evaluations=dict(examples),terminal_transfer_labels_seen=0,trace=log_sha,genetics_sha=gen,cpu_ns=time.process_time_ns()-CPU0,wall_ns=time.monotonic_ns()-WALL0)
    write(out/'FROZEN.json',result);print(json.dumps(result,sort_keys=True),flush=True)

if __name__=='__main__':solve(Path('/input'),Path('/output'))
