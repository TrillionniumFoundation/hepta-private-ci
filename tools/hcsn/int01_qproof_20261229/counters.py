"""Require satisfiable, concrete counterexamples for eight in-memory arithmetic changes."""
import argparse
import json
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from lift import B,Q,D,S,need,sha,parse,sources
from proof import setup,accumulation,rounding,writer
from solver import Z3


def buckets(w,h):
    g=[0]*4
    for x,v in zip(w,h,strict=True):
        biased=v+S
        for i,a in enumerate([x%B,x//B]):
            for j,b in enumerate([biased%B,(biased//B)%B,biased//Q]):
                g[i+j]+=a*b
    return {f'g{i}':v for i,v in enumerate(g)}


class Witnesses:
    def __init__(self,output):
        self.engine=Z3()
        self.records={}
        self.output=output
        if output:
            output.mkdir(parents=True,exist_ok=True)

    def check(self,name,logic,declarations,guards,claims,**kwargs):
        if name!=self.target:
            return
        assignments=[f'(assert (= {k} {v}))' for k,v in self.bindings.items()]
        declared={s.split()[1] for s in declarations if s.startswith('(declare-const ')}
        need(declared==set(self.bindings),'fully bound local variables')
        lines=['(set-option :timeout 5000)',f'(set-logic {logic})',*declarations,*assignments,
               *[f'(assert {v})' for v in guards],'(check-sat)','(assert (not (and',*claims,')))','(check-sat)']
        text='\n'.join(lines)+'\n'
        answer=self.engine.solve(text)
        need(answer==['sat','sat'],(name,answer))
        if self.output:
            (self.output/(self.key+'.smt2')).write_text(text)
        self.records[self.key]=dict(group=name,bindings=self.bindings,premise=answer[0],change_detected=answer[1],
                                    script=sha(text.encode()))


def run(repo,output=None):
    old,readers=sources(repo)
    original=readers[12]
    engine=Witnesses(output)
    tie=[Q//2,Q//2-10]+[1]*10
    probes=[
        ('write','write','4398046511104','4398046511105',dict(old=Q//2,biased_delta=D-1)),
        ('output_length','length12','"value":48}\n  lw','"value":40}\n  lw',dict(len_w=96,len_h=192,len_dst=48)),
        ('upper','row12','compare.le(a,unit)','compare.lt(a,unit)',dict(k=0,iz=0,jz=0,word_a=Q,word_b=0,word_c=1)),
        ('decode','split12','"value":16}\n  mask','"value":15}\n  mask',dict(x=Q-11,y=0,z=1)),
        ('product','products12','(v3,a12)','(v3,a11)',dict(x0=B-11,x1=B-1,y0=0,y1=0,y2=65536,
            v0=0,v1=0,v2=0,v3=0,n=0,x=Q-11,ii=8,k=0)),
        ('total','mass12','want:u64 = const() {"value":281474976710656}',
         'want:u64 = const() {"value":281474976710655}',dict(sm=Q)),
        ('carry','round12','(g2,carry1)','(g2,carry0)',buckets(tie,[S-1]*12)),
        ('half','round12','bool.and(tie,odd)','bool.or(tie,odd)',buckets(tie,[1]+[0]*11)),
    ]
    for key,target,before,after,values in probes:
        engine.key=key
        engine.target=target
        engine.bindings=values
        text=old if target=='write' else original
        need(text.count(before)==1,key)
        changed=text.replace(before,after)
        if target=='write':
            writer(engine,changed)
        else:
            code=parse(changed)
            setup(engine,code,12)
            caps=accumulation(engine,code,12)
            rounding(engine,code,12,caps)
        need(key in engine.records,key)
    return engine.records


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('repo',type=Path)
    cli.add_argument('--export',type=Path)
    a=cli.parse_args()
    print(json.dumps(run(a.repo,a.export),indent=2,sort_keys=True))
