"""Isolated private trial. No parameter or corpus exports."""
from pathlib import Path
from types import SimpleNamespace
import base64,contextlib,hashlib,io,json,os,runpy,sys,tempfile,time,zlib
HERE=Path(__file__).resolve()
def need(x):
    if not x:raise ValueError()
def sha(b):return hashlib.sha256(b).hexdigest()
def compact(s):return json.dumps(s,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
EXTRA={'PLAN501.md':'fac736d9b8d54b7c457f7056c05e303301ecf5ba60e40c843e320481d94ecd47',
    'vector501.py':'9123c604d60e467360a1e9ac7441fe5360ec9cd149e3122c7a5812e57cb0b82c',
    'run497.py':'76533f33d79ab0e71e8eb2b444ffe75220d4a8f1e32f3ed5bebd67f83a90d0a0'}
def compare(group,a,b,np,v,methods):
    rows=methods['split'](a)
    choices=[methods['c']['variants'](x,y)for x,y in zip(rows,methods['split'](b),strict=True)]
    two=[methods['choose'](choices,k) for k in (3,5)]
    old=methods['restore']
    def call(i):
        return v(np,rows,two[i%2]) if i>=2 else old(rows,two[i%2])
    timings=[[]for _ in range(4)]
    for i in range(4):need(call(i)==b)
    for j in range(12):
        for z in range(4):
            i=(j+z)%4
            t=time.perf_counter_ns()
            got=call(i)
            timings[i].append(time.perf_counter_ns()-t)
            need(got==b)
    return dict(key=group,sizes=[sum(map(len,g)) for g in zip(*choices)],
      modes=[''.join(str(k)for k,x in pairs)for pairs in two],
      length=[[len(x)for k,x in pairs]for pairs in two],timings=timings)
def operate(s,root,tmp,pg11):
    need(all(sha(HERE.with_name(k).read_bytes())==val for k,val in EXTRA.items()))
    methods=runpy.run_path(str(HERE.with_name('run497.py')))
    v=runpy.run_path(str(HERE.with_name('vector501.py')))['vector']
    hot=runpy.run_path(str(methods['base']))
    PINS=hot['PINS']
    deps={n:HERE.with_name(n).read_bytes() for n in PINS}
    need(all(sha(data)==PINS[k] for k,data in deps.items()))
    base=runpy.run_path(str(HERE.with_name('run442.py')))
    fit=runpy.run_path(str(HERE.with_name('same471.py')))
    pre={}
    base['main'](pre,[str(root),str(pg11)],True)
    s['pre']={k:pre[k] for k in ('pins','source_count','book','chapters','numpy','torch','threads','deterministic')}
    need(s['pre']['pins']=='67e787934726adf739c514074730deefaaa73a44ddb5061878f874acce39bcd3')
    import numpy as np,torch
    repo=tmp/'src'
    for name,blob in base['sources'](root).items():
        file=repo/name
        file.parent.mkdir(parents=True,exist_ok=True)
        with file.open('xb') as dst:
            dst.write(blob)
    src=repo/base['NATURAL']
    sys.path.insert(0,str(src))
    import train_text as tt,text_models as tm,memory_profiles as profiles,corpus
    sys.path.pop(0)
    for k in ('corpus','decode','memory_profiles','train_text','text_models'):
        f=Path(sys.modules[k].__file__)
        need(f==src/(k+'.py') and sha(f.read_bytes())==base['PINS'][f.name][1])
    chapters,meta=corpus.load_book(pg11,base['BOOK'])
    need(sha(b''.join(bytes.fromhex(x['sha256']) for x in meta['chapters']))==pre['chapters'])
    for x in chapters.values():
        x.setflags(write=False)
    classes=tm.hcsn_types(repo)

    allb={}
    s.update(seeds=[],cases=[])
    seeds=[2963,2965,2967]
    for seed in seeds:
        s['phase']=str(seed)
        snapshots=[];observed=[]
        def capture(model,d,ids,*args):
            rec=tt.evaluate(model,d,ids,*args)
            if list(ids)==[9,10]:
                _,b=hot['snapshot'](model,torch,fit['identity'])
                snapshots.append(b)
                observed.append(rec['nll_nats_per_byte'])
            return rec
        proxy=SimpleNamespace(evaluate=capture,tensor_batch=tt.tensor_batch,token_losses=tt.token_losses)
        model,row=fit['fit'](base,proxy,tm,profiles,classes,corpus,chapters,torch,np,'default',seed,'C')
        need(len(snapshots)==5 and observed==[a[1] for a in row['validation']])
        need(row['initial']==sha(snapshots[0]) and row['final']==sha(snapshots[-1]) and row['selected']==100)
        wall=row.pop('wall_ns')
        cpu=row.pop('cpu_ns')
        s['seeds'].append(dict(seed=seed,wall=wall,cpu=cpu,states=list(map(sha,snapshots)),row=sha(compact(row)),fields=len(row)))
        allb[seed]=snapshots
        del model
    s['phase']='receivers'
    for i,seed in enumerate(seeds):
        for j in range(5):
            origin=seed if j<4 else seeds[(i+1)%3]
            s['cases'].append(compare([seed,origin,j*100],allb[origin][j],allb[seed][4],np,v,methods))
def main():
    s=dict(schema='P501-v1',program=sha(HERE.read_bytes()),zlib=zlib.ZLIB_RUNTIME_VERSION,phase='source',dependencies=EXTRA)
    try:
        need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv)==4)
        os.umask(0o077)
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            with tempfile.TemporaryDirectory(dir='/tmp',prefix='multi501-') as d:
                root,pg11,_=map(lambda p:Path(p).resolve(),sys.argv[1:])
                tmp=Path(d)
                need((tmp.stat().st_mode&0o777)==0o700 and root not in tmp.parents)
                operate(s,root,tmp,pg11)
            need(not tmp.exists())
        s.update(complete=True,removed=True,phase='complete')
        raw=base64.b64encode(zlib.compress(compact(s),9))
        need(len(raw)<15996)
        print(raw.decode())
        return 0
    except Exception as e:
        x=e.__traceback__;lines=[]
        while x:
            if Path(x.tb_frame.f_code.co_filename)==HERE:lines.append(x.tb_lineno)
            x=x.tb_next
        print(base64.b64encode(zlib.compress(compact(dict(complete=False,phase=s['phase'],kind=type(e).__name__,lines=lines)))).decode())
        return 1
if __name__=='__main__':sys.exit(main())
