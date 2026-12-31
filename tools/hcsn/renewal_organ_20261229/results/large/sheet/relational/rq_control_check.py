"""Synthetic checks only. No private inputs."""
from rq_control import edit,restore,cell
from rq_clock import encode,step,diff,real,p,rows,field,sha
from rq_pulse import impulse,cross
from rq_slots import columns
from rq_main import generate
from rq_sql import plan
from sheet_split import check,write
import numpy as np
from itertools import product
def verify(model,built,out,h):
    count=0
    for i in range(512):
        s,e=divmod(i,16)
        for active in range(2):
            out1=model.emit(s,e,active)
            v=cell(s,e)
            check(out1==(active*(v>>11),(v>>8)&7,(v>>4)&15,(v>>2)&3),'gate')
            count+=1
    for ty,q in [(['real'],[-1,0,[]]),(['real'],[0,7,[]]),(['text'],[0,0,[[0,7,'A']]]),
                 (['real'],[0,0,[[0,0,1],[0,1,2]]]),(['real'],[0,0,[[0,0,'NaN']]])]:
        try:plan(ty,q)
        except ValueError:pass
        else:raise RuntimeError('invalid applied')
    label='v ? % "'
    sel,where,args=plan(['text','text'],[0,0,[[1,0,label]]])
    check(label not in sel+where and args==[label],'literal')
    t=columns(dict(header=['City','Score','Zone'],types=['text','real','text'],
                   rows=[['Elm',7,'East'],['Birch',4,'West'],['Pine',8,'West']]))
    example=[('Which city has score greater than 4?',[0,0,[[1,1,4]]]),
             ('How many cities have score below 8?',[0,3,[[1,2,8]]]),
             ('What is the highest score in zone West?',[1,1,[[2,0,'West']]]),
             ('What is the city where zone is East?',[0,0,[[2,0,'East']]])]
    # Synthetic inflection and explicit grammar.
    sample=[]
    for q,goal in example:
        z=generate(t,q,model)
        sample.append(dict(main=z['clock']==goal,strict=z['strict']==goal,strict_issued=z['strict']is not None))
    check(all(k['main']for k in sample),'syntax')
    check(not any(k['strict_issued']for k in sample[:3])and sample[3]['strict'],'restricted gate')
    # Independent call-through to the public ObservationBank on all signed streams of length 1 to 4.
    cells=p.load_cells();steps=0;directions=0;drift=0.
    lib=model.bank.lib
    for n in range(1,5):
        for t in product((-1,1),repeat=n):
            ref=p.m.ObservationBank(cells)
            for s in t:
                x=np.zeros(32);x[0]=s;ref.observe(x)
            result=ref.terminal();steps+=result['core_calls']
            live=diff(lib,step(lib,model.bank.byword(t),0))
            a=np.array([real(v)for v in live])
            drift=max(drift,float(np.max(np.abs(a-result['hcsn'][:4]))))
            directions+=1
    check(drift<5e-14,'bank')
    detail=dict(probe=h,compiled=built,engine=model.hia.details(),cases=sample,guard_checks=6,
          transitions=count,original_observer=dict(words=directions,calls=steps,drift=drift),
          isolated=impulse(lib),multi=cross(lib))
    print(write(out/'rq_probe.json',detail))
