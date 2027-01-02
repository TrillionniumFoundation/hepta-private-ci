"""Join aligned frozen predictions to compact signal scores. Export only joint counts."""
import hashlib
import itertools
import json
from pathlib import Path
import sys
import numpy as np

root=Path(sys.argv[1])
sys.path.insert(0,str(root/'signal197'))
from least import descriptors
sys.path.insert(0,str(root/'pack228'))
import members


def need(ok,key):
    if not ok:raise ValueError(key)


def j(p):return json.loads(p.read_bytes())
def h(b):return hashlib.sha256(b).hexdigest()


def inspect(stem,path,masks):
    service=root/'signal197'
    fixed=j(service/(stem+'_least.json'))
    with np.load(root/path/'windows.npz',allow_pickle=False)as a:
        x,y,g=[a[k]for k in ('x','y','g')]
        need(all(h(a[k].tobytes())==fixed[k]for k in ('x','y','g','k')),'ordered source')
    dest=root/path/'study'
    heads=j(dest/'frozen.json')
    labels=j(dest/'evaluation.json')
    tests=[]
    modeldir=root/'pack228'/stem
    signalpin={'sports':'54eab866d257e4938227fb97384d35bd9e966f1d314e990bf58265c949c1f5ce',
               'motion':'b768c292be21b4611d6f7f485056aefd5cab741a5092c1b2393f806cec289e88'}
    compact=members.load(modeldir,signalpin[stem])
    answers=j(root/'signal222'/(stem+'.json'))['records']
    c=int(y.max())+1
    states=list(itertools.product(['hcsn_full','gru','transformer','lif'],['initial','selected']))
    for i,mask in enumerate(masks):
        test=(g-1)//2==i
        a=y[test]
        b=g[test]
        old={}
        pins={}
        for pos,(family,state)in enumerate(states):
            if not (pos==2 or mask&(1<<pos)):continue
            outputs=[]
            for seed in range(3):
                key=f'{i}_{family}_seed{seed}_{state}'
                p=dest/'test'/(key+'.npz')
                pins[key]=h(p.read_bytes())
                meta=labels['rows'][key]['result']
                if 'archive'in meta:
                    need(pins[key]==meta['archive'],'score file')
                with np.load(p,allow_pickle=False)as ar:
                    v=ar['logits']
                temp=[0.05,0.1,0.25,0.5,1.,2.,4.][heads['rows'][key]['result']['temperature_index']]
                v=v/temp
                q=np.exp(v-v.max(1,keepdims=True))
                outputs.append(q/q.sum(1,keepdims=True))
            old[pos]=np.mean(outputs,0)
        mean=np.mean([value for pos,value in old.items()if mask&(1<<pos)],0).argmax(1)
        baseline=old[2].argmax(1)
        bundle=(root/'release203/v2.bin').read_bytes()
        plan=j(root/'release203/v2.bin.json')
        need(h(bundle)==plan['sha256'],'body')
        selected=plan['frames'][i+(4 if c==12 else 0)]
        index=selected['offset']
        blob=bundle[index:index+selected['bytes']]
        need(h(blob)==selected['sha256'],'head')
        d=144
        mu,sd,m,s,w,r=np.split(np.frombuffer(blob,dtype='<f8',offset=16),np.cumsum([9,9,d,d,d*c]))
        z=(np.clip((x[test]-mu)/sd,-5,5)/5).astype('<f4')
        ref=fixed['measurements'][i]
        need(h(z.tobytes())==ref['input'],'input')
        spectrum=(((descriptors(z)-m)/s)@w.reshape(d,c)+r).argmax(1)
        need(h(spectrum.astype('<i8').tobytes())==ref['spectrum']['out'],'winner sequence')
        vu,vs,model=compact[i]
        need(np.array_equal(mu,vu)and np.array_equal(sd,vs),'alignment')
        winner=members.signal.scores(members.signal.descriptors(z),model).argmax(1)
        need(h(winner.astype('<i8').tobytes())==answers[i]['output'],'new outputs')
        local=np.arange(len(a))%4
        # Project only sufficient counts. No prediction rows are retained.
        segments=[]
        for person in sorted(set(b)):
            for act in range(c):
                for k in range(4):
                    u=(a==act)&(b==person)&(local==k)
                    if not u.any():continue
                    status=(baseline[u]==act).astype(int)*4+(mean[u]==act).astype(int)*2+(spectrum[u]==act).astype(int)
                    status+=(winner[u]==act).astype(int)*8
                    segments.append([int(person),act+1,k,*np.bincount(status,minlength=16).tolist()])
        tests.append(dict(fold=i,mask=mask,counts=segments,pins=pins,frame_sha=selected['sha256'],
            base=h(baseline.astype('<i8').tobytes()),candidate=answers[i]['output'],input=ref['input']))
    return tests


if __name__=='__main__':
    for a,b,m in [('sports','sports159',[140,94,12,14]),('motion','motion175',[70,14,137,70,175])]:
        rows=inspect(a,b,m)
        with open(a+'_joint.json','x')as stream:json.dump(rows,stream,separators=(',',':'),sort_keys=True)
        print(a,len(rows),sum(len(r['counts'])for r in rows),flush=True)
