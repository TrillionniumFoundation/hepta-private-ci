"""Sealed private predictions first. Label access requires a separate judge invocation."""
from pathlib import Path
import argparse,collections,hashlib,os,sys,time,json
HERE=Path(__file__).resolve().parent
NAMES=["rq_get.py","rq_overlap.py","rq_data.py","rq_frame.py","rq_control.py","rq_control.hepta","rq_slots.py","rq_dev.py","rq_sql.py","rq_clock.py","rq_policy.py","rq_preview.py","rq_pulse.py","rq_main.py","rq_judge.py","rq_control_check.py","rq_alt.py"]
AUX=['rq_child.json','rq_terminal.hepta']
ARMS=['clock','coupled','reset','back','erase','ewma','bag','mute','expiry','flat','strict','text','named']
def paths(parser):
    for key in ('sheet','clock','tools','direct','deps'):
        parser.add_argument('--'+key,type=Path,required=True)
    parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--split',choices=('dev','test'),default='dev')
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--pin',default=None)
    return parser
def imports(a):
    sys.path[:0]=[str(p.resolve())for p in (HERE,a.sheet,a.direct,a.clock,a.tools)]
    os.umask(0o077)
def lock(a):
    from sheet_split import sha
    def inspect(folder,names):
        return {q:sha((folder/q).read_bytes())for q in names}
    return dict(rq=inspect(HERE,NAMES+AUX),sheet=inspect(a.sheet,['sheet_control.py','sheet_control.hepta',
             'compiler.json','sheet_split.py']),clock=inspect(a.clock,['clock_draw.py','clock_fast.py']),
        direct=inspect(a.direct,['r2_model.py','r2_tasks.py','r2_assign.py','r2_vec.py','r2_hia.py','r2_cubic.py',
            'terminal24.hepta']),upstream=inspect(a.tools/'hcsn',['clock_organ_20261230/model.py',
            'leased_stem_20261230/hia_kernel.py','leased_stem_20261230/model.py',
            'evidence_cell_20261230/results/evidence_fast.npz','evidence_cell_20261230/results/evidence_slow.npz',
            'direct_stem_20261227/upstream/model.py']),arms=ARMS)
def initialize(a):
    from rq_control import edit
    from rq_clock import field,code,reopen
    from sheet_split import write
    rec=dict(clock=field(),packets=edit())
    txt=code(a.direct/'terminal24.hepta',reopen(rec['clock'])['hcsn'])
    with (HERE/'rq_terminal.hepta').open('x')as f:f.write(txt)
    write(HERE/'rq_child.json',rec)
    print(write(HERE/'rq_lock.json',lock(a)))
def bind(a):
    from sheet_split import sha,check
    q=(HERE/'rq_lock.json').read_bytes()
    check(json.loads(q)==lock(a),'source')
    return sha(q)
def load(a):
    from rq_control import Engine,restore
    from rq_clock import ClockHead,code,native,reopen,Bank
    from sheet_split import check
    rec=json.loads((HERE/'rq_child.json').read_bytes())
    fields=reopen(rec['clock'])
    s=code(a.direct/'terminal24.hepta',fields['hcsn'])
    check(s==(HERE/'rq_terminal.hepta').read_text(),'compiled constants')
    vm=Engine(a.deps)
    lib,abi=native(a.deps,a.out,s)
    ctrl=ClockHead(restore(rec['packets']),Bank(fields,lib),vm)
    return ctrl,abi
def generate(table,text,model):
    from rq_slots import prepared,compile_query
    from rq_policy import guards
    data=prepared(table,text)
    q,reasons=compile_query(data,'main','clock',model)
    gates=guards(data,q,reasons,table[0])
    out={'clock':q}
    for mode in ARMS[1:9]:
        out[mode]=compile_query(data,'main',mode,model)[0]
    out['flat']=compile_query(data,'flat','clock',model)[0]
    for key,t in (('strict','text_tight'),('text','text'),('named','text_named')):
        out[key]=q if gates.get(t)else None
    return out
def predict(a):
    from sheet_split import write,check,sha
    from rq_slots import columns
    from rq_frame import frame
    auth=bind(a)
    a.out.mkdir(mode=0o700)
    start=time.process_time()
    ctrl,compiled=load(a)
    tables,qs,fr,record=frame(a.data,a.split)
    stats=collections.Counter();changed=collections.Counter();recs=[]
    cache={}
    for k,text in qs:
        if k not in cache:cache[k]=columns(tables[k])
        try:ans=generate(cache[k],text,ctrl)
        except (ValueError,OverflowError)as e:
            if str(e)not in ('text','schema','data'):raise
            ans=dict.fromkeys(ARMS)
            stats['failure']+=1
        check(tuple(ans)==tuple(ARMS),'arms')
        stats.update(k for k,q in ans.items()if q is not None)
        changed.update(k for k,q in ans.items()if q!=ans['clock'])
        recs.append(ans)
    h=write(a.out/'private_predictions.json',recs)
    seal=dict(protocol=auth,partition=a.split,data=record,engine=ctrl.hia.details(),bank=ctrl.bank.details(),
              compiled=compiled,predictions=h,attempts=stats,changed=changed)
    print('seal',write(a.out/'rq_seal.json',seal))
    print('cpu',round(time.process_time()-start,4))
    print(json.dumps(seal))
def main():
    p=paths(argparse.ArgumentParser())
    p.add_argument('method',choices=('init','probe','predict','judge','alt'))
    a=p.parse_args();imports(a)
    if a.method=='init':initialize(a);return
    h=bind(a)
    if a.method=='probe':
        from rq_control_check import verify
        a.out.mkdir(mode=0o700)
        model,built=load(a)
        verify(model,built,a.out,h)
    elif a.method=='predict':predict(a)
    elif a.method=='judge':
        from rq_judge import score
        score(a,h)
    else:
        from rq_alt import independent
        independent(a,h)
if __name__=='__main__':main()
