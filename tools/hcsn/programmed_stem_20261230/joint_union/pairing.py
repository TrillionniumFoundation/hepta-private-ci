"""Replay the frozen pairing. Only candidate calculator inputs reach the local test devices."""
from pathlib import Path
import sys,hashlib,json,struct
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from organ import source,load,sha,np,check,E,Cell
from contract import tasks
from rhythm import from_wave
FIRST=4200000000000000+int('df6ac8',16)
def encode(v):return (json.dumps(v,sort_keys=True,indent=1)+'\n').encode()
def save(file,b):
    if file.exists():check(b==file.read_bytes(),'repeat')
    else:
        with file.open('xb') as out:out.write(b)
def histories():
    obs=[];truth=[]
    for j,scene in enumerate(tasks.HELDOUT_SCENARIOS):
        x=[];y=[]
        for i in range(40):
            for direction in (1,-1):
                a,b=tasks.episode(scene,FIRST+100000*j+i,direction)
                x.append(a[:,0]);y.append(b[-1])
        obs.append(np.array(x,dtype='i1'))
        truth.extend(y)
    order=np.random.Generator(np.random.PCG64(FIRST+1000000)).permutation(480)
    return obs,np.array(truth,dtype='i1'),order
def requests(cell,raw,obs,order):
    audio=[from_wave(b) for b in raw]
    scores,d,allow=cell.ear.score(audio)
    standalone=np.array([(-1 if v is None else v) for v in (cell.hear(b)['digit'] for b in raw)])
    check(np.array_equal(d,standalone),'single')
    check(sha(d.astype('<i2').tobytes())=='d8f98c72e435f5583e22092ad2a18694ba2f0e280e9c05cf738daab397f140d8','listener')
    direction=np.where(np.concatenate([cell.decide(x)['hcsn'] for x in obs])[order]>0,1,-1)
    prior=np.where(np.concatenate([cell.base.status(x)['hcsn'] for x in obs])[order]>0,1,-1)
    return d.astype('i2'),direction,prior
def compose(solve,i,x,y):
    start=40+(13*i+7)%50
    verb=('增加' if y>0 else '扣除')
    text=str(start)+' | '+verb+' '+str(x)
    v=solve(text)
    check(v==start+x*y)
    return [str(start),'+' if y>0 else '-',str(x),str(v)],text
def issue(work,folder,out):
    raw=[(work/'joint_listen/held'/('u%03d.bin'%i)).read_bytes() for i in range(480)]
    check(sha(''.join(sha(b) for b in raw).encode())=='8b94393d6cd6bc6cfc09ce973dd9ad6715ca140d67e145a6623363fd83e35761','wav manifest')
    cell=load(folder,out)
    obs,truth,order=histories()
    d,s,p=requests(cell,raw,obs,order)
    ids=[];results=[];commands=[];used=set();cases=[];inputs=[]
    with cell.base.run(work) as (_,solve,_,proof):
        for i,digit in enumerate(d):
            if digit<0:continue
            item,line=compose(solve,i,int(digit),int(s[i]))
            ids.append(i);results.append(int(item[-1]));commands.append(line)
            if i//10 not in used and len(used)<16:
                cases.append(item);inputs.append(line);used.add(i//10)
    chosen=[];pool=set()
    for i in ids:
        if i//10 not in pool and len(chosen)<16:chosen.append(i);pool.add(i//10)
    check(len(pool)==len(chosen)==len(cases)==16 and len(ids)==328)
    save(out/'REQUEST.json',encode(dict(chosen=chosen,cases=cases,inputs=inputs,answers=results,indices=ids,proposals=commands)))
    save(out/'inputs.txt',('\n'.join(inputs)+'\n').encode())
    record=dict(positions=chosen,forecast=sha((out/'REQUEST.json').read_bytes()),queries=sha((out/'inputs.txt').read_bytes()),
      order=sha(order.astype('<u4').tobytes()),signs=sha(s.astype('i1').tobytes()),previous=sha(p.astype('i1').tobytes()),
      audio=sha(d.astype('<i2').tobytes()),accepted=len(ids),programs=len(proof))
    save(out/'ISSUED.json',encode(record))
    print(record,flush=True)
    def count(rows,pred):
        strict=correct=hearing=direction=0
        for i in rows:
            sign=int(truth[order[i]])
            num=int(d[i]);guess=int(pred[i])
            ok=num==i%10;right=guess==sign
            hearing+=int(ok)
            direction+=int(right)
            strict+=int(ok and right)
            correct+=int(num*guess==sign*(i%10))
        return dict(n=len(rows),audio=hearing,signal=direction,both=strict,answer=correct)
    verification={}
    for key,q in [('current',s),('pst2',p)]:
        verification[key]=dict(accepted=count(ids,q),fixture=count(chosen,q),
                               all_signs=int((q==truth[order]).sum()))
    save(out/'MEASURED.json',encode(verification))
    print(verification,flush=True)
if __name__=='__main__':issue(*map(Path,sys.argv[1:]))
