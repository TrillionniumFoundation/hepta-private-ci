"""Numerical-side diagnostic. No owner, journals, model promotion or external access."""
from hashlib import sha256
from pathlib import Path
import base64
import copy
import json
import lzma
import os
import sys
import time


def validate(ok,label):
    if not ok:
        raise ValueError(label)


def precision(worker,plan):
    for k in ['OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS']:
        os.environ[k]='1'
    p=json.loads(plan)
    validate(sha256(worker).hexdigest()==p['worker'],'peer identity')
    required={'0.1B':3,'0.5B':6,'1B':10}[p['size']]<<30
    available=next(int(row.split()[1])*1024 for row in Path('/proc/meminfo').read_text().splitlines()
                   if row.startswith('MemAvailable:'))
    limit=Path('/sys/fs/cgroup/memory.max')
    if limit.is_file() and limit.read_text().strip()!='max':
        available=min(available,int(limit.read_text())-int(limit.with_name('memory.current').read_text()))
    validate(available>=required,'memory guard')
    scope={'__name__':'numerical_probe'}
    exec(compile(worker,'numerical-worker','exec'),scope)
    np=scope['np']
    Stream=scope['Stream']
    Engine=scope['Engine']

    class WideAccumulator(Engine):
        def affine(self,x,name):
            w=self.tensor(name+'.weight')
            b=self.tensor(name+'.bias')
            # One sequence and one time point. Use explicit binary64 products
            # and reductions along the contiguous width, with F32 weights.
            validate(x.shape[:2]==(1,1),'single vector')
            y=(w*x.reshape(-1).astype('<f8')).sum(axis=1,dtype='<f8')+b
            return y.reshape(1,1,-1)
        def forward(self,*args,**kwargs):
            h,heads,state=super().forward(*args,**kwargs)
            return h.astype('<f4'),heads,state

    result={'version':list(sys.version_info[:3]),'numpy':np.__version__,
            'size':p['size'],'worker':p['worker'],'owner':False,
            'plan':sha256(plan).hexdigest(),'fixture':True}
    for profile in ['original','wide']:
        s=Stream()
        if profile=='wide':
            s.model=wide
        rows=[]
        for i,values in enumerate(p['inputs']):
            w,heads=p['ids'][i//2]
            q=dict(op='prepare',generation=i//2+1,index=i%2+1,input_q24=values,
                   prior=s.anchor,weights=w,heads=heads)
            rec=s.reply(q)
            validate(rec['ok'],'forward')
            if i==0 and profile=='original':
                # Share sealed immutable F32 matrices only. The switch replaces
                # two PRED arrays on the respective copy, with independent seals.
                wide=WideAccumulator.__new__(WideAccumulator)
                wide.__dict__={k:copy.copy(v) for k,v in vars(s.model).items()}
                validate(not any(t.flags.writeable for t in wide.tensors.values()),'sealed parent')
            ack=dict(op='ack',seal=rec['seal'],partitions=7,anchor=sha256(b'fixture-only/'+bytes([i])).hexdigest())
            validate(s.reply(ack)['state']==rec['after'],'fixture')
            rows.append({k:rec[k] for k in ['generation','index','weights','heads','scores_q24','prediction_q24',
                                           'hidden','state','before','after','forward_micros']})
        validate(s.reply({'op':'finish'})['ok'],'end')
        result[profile]=rows
    return result
