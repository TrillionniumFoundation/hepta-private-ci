"""Four independent worker shards. Only aggregated diagnostics are published."""
import sys,json,os,signal
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'loop_logic'))
from evaluate import np,checked,load_runner,predict,score,summarize,timeout,TASKS,file_sha
from report import inspect_corpus

def pins():
    p=json.loads((HERE.parent/'loop_logic/results.json').read_text())
    assert all(v==file_sha(HERE.parent/'loop_logic'/f) for f,v in p['pins'].items())
    return dict(previous=file_sha(HERE.parent/'loop_logic/results.json'),
                protocol=file_sha(HERE/'PROTOCOL.md'),worker=file_sha(HERE/'run_full.py'),
                python=sys.version.split()[0],numpy=np.__version__)
def tasks(shard):
    return [(name,i) for i in range(shard,200,4) for name in TASKS[2:]]
def store(folder,shard):
    base=folder/str(shard)
    base.mkdir(mode=0o700,exist_ok=True,parents=True)
    stamp=base/'pins.json'
    if not stamp.exists():
        with stamp.open('x') as f:
            json.dump(pins(),f,sort_keys=True)
    assert json.loads(stamp.read_text())==pins()
    return base
def existing(base,name,i):
    path=base/f'{name}-{i}.json'
    if not path.exists():
        return None
    value=json.loads(path.read_bytes())
    assert value['name']==name and value['row']['i']==i
    return value['row']
def execute(root,inputs,folder,shard):
    assert 0<=shard<4
    base=store(folder,shard)
    data,official=checked(inputs)
    runner=load_runner(root)
    nets={k:runner.load(k) for k in TASKS[2:]}
    signal.signal(signal.SIGPROF,timeout)
    for name,i in tasks(shard):
        if existing(base,name,i) is not None:
            continue
        item=data[name][i]
        row,out=predict(runner,nets[name],name,item['input'],240)
        row['i']=i
        if out is not None:
            row.update(score(name,out,item['target'],official))
        path=base/f'{name}-{i}.json'
        tmp=base/f'.tmp-{os.getpid()}'
        tmp.write_text(json.dumps(dict(name=name,row=row),sort_keys=True,allow_nan=False))
        os.link(tmp,path)
        tmp.unlink()
        assert existing(base,name,i)==row
        print(shard,name,i,row['category'],row['cpu_ms'],flush=True)
def report(root,inputs,folder):
    data,official=checked(inputs)
    runner=load_runner(root)
    former=json.loads((HERE.parent/'loop_logic/results.json').read_text())
    out=dict(pins=pins(),tasks={})
    for name in TASKS[2:]:
        prior=former['tasks'][name]['evaluated']
        rows=[existing(store(folder,i%4),name,i) for i in range(200)]
        assert all(r is not None for r in rows)
        assert prior['rows_sha256']==summarize(rows[:prior['n']])['rows_sha256']
        out['tasks'][name]=inspect_corpus(runner,name,data[name],rows,official,root)
        out['tasks'][name].update(overlap=prior['n'],new=summarize(rows[prior['n']:]))
    print(json.dumps(out,indent=1,allow_nan=False))
if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    rule,rt,dt,fd=sys.argv[1:]
    args=(Path(rt),Path(dt),Path(fd))
    if rule=='report':
        report(*args)
    else:
        execute(*args,int(rule))
