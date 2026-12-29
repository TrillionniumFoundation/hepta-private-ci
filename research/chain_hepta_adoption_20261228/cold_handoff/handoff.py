"""Feed only reopened member bytes and unlabelled windows to an isolated F reader."""
from pathlib import Path
import time,os,tempfile,json,hashlib,struct,subprocess,sys
import numpy as np
clock=time.monotonic_ns
def need(ok,what):
    if not ok: raise ValueError(what)
def h(b):return hashlib.sha256(b).hexdigest()
def materialize(root,plan,evidence,receipt,groups):
    need(h(evidence)==receipt,'transport receipt')
    ref=json.loads(evidence)
    need(ref['codes']==groups and ref['clock']=='monotonic_ns','groups')
    records=[]
    for j,group in enumerate(groups,1):
        data=(root/'reopen'/('v%d.bin'%j)).read_bytes()
        need([group,len(data),h(data)]==ref['exports'][j-1],'object')
        offset=0
        for member in group:
            i=int(member)
            r=plan['members'][i]
            need(r['fold']==i,'index')
            raw=data[offset:offset+r['length']]
            need(h(raw)==r['sha256'],'member')
            if r['stored_scalars']=='18f64+2755f32':
                dense=raw[:144]+struct.pack('<2755d',*struct.unpack('<2755f',raw[144:]))
            else:
                need(r['stored_scalars']=='18f64+2755f64','codec')
                dense=raw
            need(len(dense)==22184 and h(dense)==r['expanded'],'expand')
            offset+=len(raw)
            records.append((i,group,h(raw),dense))
        need(offset==len(data),'member lengths')
    need(len(set(i for i,*_ in records))==len(records),'unique')
    return ref,sorted(records)
def read(reader,model,signal,count):
    start=clock()
    record=subprocess.run(['bwrap','--unshare-all','--die-with-parent','--new-session','--clearenv',
        '--setenv','PATH','/usr/bin','--setenv','HOME','/tmp','--ro-bind','/usr','/usr',
        '--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64','--symlink','usr/bin','/bin',
        '--proc','/proc','--dev','/dev','--tmpfs','/tmp','--ro-bind',str(reader),'/reader',
        '--ro-bind',str(model),'/model','--ro-bind',str(signal),'/windows','/reader','radix',
        '/model','/windows'],capture_output=True,timeout=60,check=True)
    need(len(record.stdout)==4652*count,'size')
    scores=record.stdout[:152*count]
    norm=record.stdout[152*count:]
    values=np.frombuffer(scores,'<f8').reshape(count,19)
    need(np.isfinite(values).all(),'scores')
    pred=values.argmax(axis=1).astype('<i8')
    stop=clock()
    return pred,dict(start=start,stop=stop,kernel=int(record.stderr),n=count,
                   norm=h(norm),pred=h(pred.tobytes()),scores=h(scores),first_score=h(scores[:152]))
def run(plan,root,groups,receipt,reader,windows):
    need(h(reader.read_bytes())==plan['binary'],'reader')
    start=clock()
    evidence=(root/'receipt.json').read_bytes()
    ref,items=materialize(root,plan,evidence,receipt,groups)
    ready=clock()
    with np.load(windows,allow_pickle=False) as data:
        x=data['x']; g=data['g']; y=data['y']
    loaded=clock()
    outputs=[]
    for i,group,raw,dense in items:
        t=clock()
        expected=plan['members'][i]
        mask=(g-1)//2==i
        part=np.ascontiguousarray(x[mask],dtype='<f4')
        need(len(part)==2280 and h(part.tobytes())==expected['raw'],'subject order')
        with tempfile.TemporaryDirectory(dir='/dev/shm') as temp:
            d=Path(temp); model=d/'model'
            model.write_bytes(dense)
            part[:1].tofile(d/'one')
            p,one=read(reader,model,d/'one',1)
            part.tofile(d/'fold')
            pred,all_rows=read(reader,model,d/'fold',len(part))
            need(all_rows['first_score']==one['scores'] and pred[0]==p[0],'prefix')
            need(all(all_rows[k]==expected[k] for k in ['norm','pred','scores']),'readout')
            target=y[mask].astype('<i8')
            need(np.array_equal(target,np.repeat(np.arange(19),120)),'labels')
            ok=pred==target
            need(ok.sum()==expected['hits'] and np.flatnonzero(ok)[0]==expected['first_correct'],'hits')
            outputs.append(dict(i=i,group=group,start=t,packed=raw,expanded=h(dense),
                first=one,full=all_rows,hits=int(ok.sum()),first_hit=int(np.flatnonzero(ok)[0])))
    return dict(receipt=receipt,binary=plan['binary'],start=start,ready=ready,loaded=loaded,
                end=clock(),checked_at=ref['stamps'][-1],outputs=outputs,layout=ref['layout'])
if __name__=='__main__':
    folder,groups,receipt,binary,windows=sys.argv[1:]
    data=run(json.loads(Path('plan.json').read_bytes()),Path(folder),groups.split(','),receipt,Path(binary),Path(windows))
    print(json.dumps(data,sort_keys=True,separators=(',',':')))
