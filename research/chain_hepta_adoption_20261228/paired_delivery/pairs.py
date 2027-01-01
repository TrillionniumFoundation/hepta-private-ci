"""Rebuild wall/CPU ratios from four ordered pairs, all in native nanoseconds."""
from pathlib import Path
from statistics import median
import hashlib
import json
import sys


def need(ok,key):
    if not ok:
        raise ValueError(key)


def h(data):
    return hashlib.sha256(data).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def compare(timing,base,source):
    config=read(timing/'config.json')
    need(config['threads']==2,'fixed threads')
    need(h((base/'pins.json').read_bytes())==config['catalog'],'catalog')
    for f,g in [('consumer.py','consumer'),('PLAN_ZH.md','plan')]:
        need(source[f]==config[g],f)
    expected=[]
    for state in range(2):
        path=base/f'trial{state}.json'
        need(config['reference'][state]==h(path.read_bytes()),'pinned trial')
        answer=read(path)['result']
        expected.append(h(json.dumps(answer,sort_keys=True,separators=(',',':')).encode()))
    logs=(timing/'timing.log').read_text().splitlines()
    peak=logs.pop().split()
    need(peak[0]=='lifetime_peak_kib' and len(logs)==16,'complete block')
    index=0
    table={}
    for pair in range(4):
        for share in ([0,1] if pair%2==0 else [1,0]):
            for i,state in enumerate(['initial','selected']):
                key=f'{pair}_{share}_{i}'
                x=read(timing/(key+'.json'))
                need(x['state']==state and x['sharing'] is bool(share),'identity')
                need(x['result']==expected[i],'reference match')
                need(x['wall_ns']>0 and x['cpu_ns']>0,'clock')
                need(logs[index].split()==[key,str(x['wall_ns']),str(x['cpu_ns']),expected[i][:14]],'order')
                index+=1
                need(set(x['folds'])=={'dsads','mhealth'},'tasks')
                calls=0
                for name,count,p in [('dsads',4,1751040),('mhealth',5,424704)]:
                    folds=x['folds'][name]
                    count_forward=1 if share and i==0 else 3
                    need(len(folds)==count,'folds')
                    need(max(y['peak_retained_bytes']for y in folds)==(p if count_forward==1 else 0),'bytes')
                    for y in folds:
                        need(y['total']==y['calls']+y['reused']==3 and y['calls']==count_forward,'reuses')
                        calls+=y['calls']
                table[pair,share,i] = (x['wall_ns'],x['cpu_ns'],calls)
    def stage(states):
        rows=[]
        for pair in range(4):
            a,b=[[sum(table[pair,s,i][k] for i in states) for k in range(3)] for s in (0,1)]
            rows.append(dict(pair=pair,base=a,reuse=b,wall=b[0]/a[0],cpu=b[1]/a[1],
                             wall_saved_s=(a[0]-b[0])*1e-9,cpu_saved_s=(a[1]-b[1])*1e-9))
        def agg(data):
            return {k:dict(median=median(x[k] for x in data),lo=min(x[k] for x in data),
                           hi=max(x[k] for x in data)) for k in ('wall','cpu','wall_saved_s','cpu_saved_s')}
        return dict(pairs=rows,all=agg(rows),without_first=agg(rows[1:]))
    return dict(initial=stage([0]),selected=stage([1]),both=stage([0,1]),peak_kib=int(peak[1]),samples=index)


if __name__=='__main__':
    root=Path(__file__).resolve().parent
    peer=root.parent/'recap194'/'paired'
    timing,base,meta=(root/'timing',peer/'original',peer/'reuse'/'source.json') if len(sys.argv)==1 else map(Path,sys.argv[1:])
    print(json.dumps(compare(timing,base,read(meta)),sort_keys=True,indent=1,allow_nan=False))
