"""Controlled single-writer publication and old read handles on local Linux."""
import os,sys,json,time,subprocess as sp,tempfile
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cold_handoff'))
from handoff import need,clock,h,materialize,read
def stamp(d):
    fd=os.open(d,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def create(file,body):
    with file.open('xb')as f:
        f.write(body)
        f.flush()
        os.fsync(f.fileno())
def blob(d,sha):
    need(len(sha)==64 and set(sha)<=set('abcdef0123456789'),'model id')
    return d/(sha+'.bin')
def advance(d,seq,which,model):
    start=clock()
    sha=model['expanded']
    need(h(blob(d,sha).read_bytes())==sha,'ready snapshot')
    ptr=dict(seq=seq,version=which,expanded=sha,receipt=model['receipt'])
    data=json.dumps(ptr,sort_keys=True,separators=(',',':')).encode()
    scratch=d/('proposal-'+str(seq))
    create(scratch,data)
    before=clock()
    os.replace(scratch,d/'active')
    renamed=clock()
    stamp(d)
    return dict(seq=seq,version=which,ptr=h(data),start=start,before=before,renamed=renamed,synced=clock())
def consumer(d,reader,signal,mode):
    plan=json.loads((d/'contract.json').read_bytes())
    with (d/'active').open('rb') as f:
        pinned=clock()
        if mode=='pending':
            print(json.dumps(dict(pinned=pinned)),flush=True)
            need(sys.stdin.readline().strip()=='read','barrier')
        t=clock()
        raw=f.read()
        ptr=json.loads(raw)
    ref=plan['versions'][ptr['version']]
    sha=ptr['expanded']
    file=blob(d,sha)
    need(ptr['receipt']==ref['receipt'] and sha==ref['expanded']==h(file.read_bytes()),'link')
    need(h(signal.read_bytes())==ref['raw'] and h(reader.read_bytes())==plan['binary'],'inputs')
    pred,stats=read(reader,file,signal,2280)
    need(stats['norm']==ref['norm'] and stats['pred']==ref['pred'],'decision')
    labels=np.repeat(np.arange(19),120)
    hits=int((pred==labels).sum())
    need(hits==ref['hits'],'reference')
    print(json.dumps(dict(seq=ptr['seq'],version=ptr['version'],ptr=h(raw),sha=sha,mode=mode,
            first=int(pred[0]),hits=hits,pinned=pinned,began=t,stats=stats,end=clock())),flush=True)
def run(planpath,d,root,reader,windows):
    start=clock()
    d.mkdir()
    plan=json.loads(planpath.read_bytes())
    create(d/'contract.json',planpath.read_bytes())
    v=plan['versions']
    arrival={}
    for name in ['old','new']:
        ref=v[name]
        source=root/name/'only2'
        evidence=(source/'receipt.json').read_bytes()
        data,items=materialize(source,dict(members=[None,None,ref]),evidence,ref['receipt'],['2'])
        need(len(items)==1 and items[0][0]==2,'fold')
        arrival[name]=data['stamps'][-1]
        create(blob(d,ref['expanded']),items[0][3])
        stamp(d)
    with np.load(windows,allow_pickle=False)as z:
        signal=z['x'][(z['g']-1)//2==2].astype('<f4')
        target=z['y'][(z['g']-1)//2==2]
    need(np.array_equal(target,np.repeat(np.arange(19),120)),'labels')
    switches=[advance(d,1,'old',v['old'])]
    with tempfile.TemporaryDirectory(dir='/dev/shm')as td:
        path=Path(td)/'input'
        signal.tofile(path)
        cmd=[sys.executable,'-B',str(Path(__file__).resolve()),'consumer',str(d),str(reader),str(path)]
        def fresh():return json.loads(sp.check_output(cmd+['fresh'],timeout=80))
        records=[fresh()]
        for seq,name in [(2,'new'),(3,'old')]:
            with sp.Popen(cmd+['pending'],stdin=sp.PIPE,stdout=sp.PIPE,text=True) as p:
                pin=json.loads(p.stdout.readline())
                switches.append(advance(d,seq,name,v[name]))
                new=fresh()
                p.stdin.write('read\n')
                p.stdin.flush()
                old=json.loads(p.stdout.readline())
                need(p.wait(timeout=90)==0 and old['pinned']==pin['pinned'],'consumer')
            need(new['seq']==seq and old['seq']==seq-1,'snapshot')
            need(old['pinned']<=switches[-1]['start']<=switches[-1]['synced']<=new['pinned']<=new['end']<=old['began'],'timing')
            records.extend([new,old])
        records.append(fresh())
    need([r['seq'] for r in records]==[1,2,1,3,2,3],'observations')
    return dict(arrival=arrival,switches=switches,records=records,start=start,end=clock())
if __name__=='__main__':
    if sys.argv[1]=='consumer':consumer(*map(Path,sys.argv[2:5]),sys.argv[5])
    else:print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
