"""Post hoc strong baselines, scored separately from the registered arms."""
from collections import Counter,defaultdict
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import pizza_autohuman as hum
import pizza_autolex as a
import pizza_machine as m
import pizza_scope as s
from pizza_autorun import sha,pack,read,write,verify
POST='fcec04cb04279ab67c2892543dd7b9a0c574bb1c8543c8cd8f6244617223bbc5'
SEAL='cac7180c0c7208e47cb4b1455b3bd9a9d7ea323e1cb0e4be83dcad0f1acd2dc5'
def human(old):
    lex=s.lexicon();W=s.weights();records=defaultdict(Counter)
    source=[m.lex(t,lex)for t in old]
    for fold in range(5):
        for block in range(5):
            test=[];aliases=[];refs=[];data=[];protected=[]
            for t,row in zip(old,source):
                h=hum.unit(t,'sentence')
                x,original,delta=hum.masked(row,block)
                if h==fold:test.append(x);refs.append(original);aliases.append(delta)
                elif h==(fold+1)%5:protected.append(t)
                else:data.append(x)
            model=a.fit(data,protected)
            banned={a.candidate(tok,lex)for t in protected for tok in m.lex(t,lex)}
            wanted=s.streams(refs,lambda z:W[z])
            original_rows=[m.lex(t,lex)for t in test]
            for k in ('majority','lexvote'):
                op=a.Patch(lex,model[k].anchors,{w:i for w,i in model[k].edits.items()if w not in banned},{})
                for local in (False,True):
                    arm=k+('_guard'if local else '_protected')
                    c=records[arm]
                    pred=op.rows(test,local)
                    y=s.streams(pred,lambda z:W[z])
                    for v,goal,new,oldrow,delta in zip(y,wanted,pred,original_rows,aliases):
                        section='touched'if delta else 'untouched'
                        c[section+'_n']+=1;c[section+'_same_parent']+=int(v==goal)
                        for j,((z,p),(z0,p0))in enumerate(zip(new,oldrow)):
                            if z==z0:continue
                            if p0!=p:raise ValueError('copy changed')
                            start=sum(len(words)for _,words in oldrow[:j])
                            if start in delta:c['correct'if z==delta[start][1]else'wrong_activation']+=1
                            else:c['other_activation']+=1
    return dict(records)
def additional(d):
    pins=verify(d)
    old=read(d/'blind/protected.json',pins['protected'])
    direct=human(old)
    post=read(d/'pizza_autopost.json',POST)
    seal=read(d/'pizza_autoseal.json',SEAL)
    base=read(d/'blindresult/base.json',seal['outputs']['base'])[1]
    arms={k:read(d/'blindresult'/(k+'.json'),h)[1]for k,h in post['outputs'].items()}
    tasks,forms,_=read(d/'private/scoring.json',pins['answer'])
    data={}
    for k,ys in arms.items():
        groups=defaultdict(Counter)
        for i,(g,t,target,occ,z)in enumerate(tasks):
            for label in ['all',g]+(['generalization']if g in ('invented','natural','multi','compound')else []):
                h=ys[i]==target
                b=base[i]==target
                groups[label].update(n=1,exact=int(h),gain=int(h and not b),loss=int(not h and b))
        data[k]=dict(groups=dict(groups),old_changed=sum(v!=u for v,u in zip(ys[len(tasks):],base[len(tasks):])))
    return dict(program=sha(Path(__file__).read_bytes()),mode='post hoc only',synthetic=data,dev_behavior=direct,post=POST)
if __name__=='__main__':
    d=Path(sys.argv[1]);obj=additional(d);f=d/'pizza_autoplus.json'
    if '--check'in sys.argv:
        if f.read_bytes()!=pack(obj):raise ValueError('changed')
    else:print(write(f,obj))
