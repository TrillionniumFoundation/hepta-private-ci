"""After freezing prediction digests, independently verify exact outputs against source actions."""
import json
import numpy as np
from clock_draw import sha,save
from large_episodes import sm,ROOTS,events,check,encode_output
from scan_hia import Engine
import scan_port
RAW='d824c7d9e9149ba497e25f701981dac79954e04bf670d22e5c209f076ac6c89f'
PILOT={"1":"f13140e2e0e4b5fe99dd46f45dcad33a33606a166606ce63a0d3fa3844680977","01":"c49d9f15e41a54e120d9547be09125d39fd9a797dc420e5816c5709ce0d74d13","05":"cf4239250c20e9cd9ec04438a528f3a2d94ea1c9f4372ffc345005f54e5bb3a3"}
RESET={"1":"30f99d5a7d0a107808da822e3ce04486393b1a6faf4d975b0becf9b262323128","01":"f36c2f8f76c2dee7018cb3c569823f1dce12ffdec8e2ef9de8f4a1850f95aee9","05":"bdf839e9049082191f8a74d528f9f0e8d40c7dd4cb865a34bba27212959404a0"}
SIZES={'01':'0.1B','05':'0.5B','1':'1B'}
def read(file,h):
    b=file.read_bytes()
    check(sha(b)==h,'identity '+file.name)
    return b
def refs(corpus,xs):
    a=read(corpus,RAW).splitlines()
    ids={k:i for i,k in enumerate(sm.ACTIONS)if i}
    ans=[]
    for x,b in zip(xs,a,strict=True):
        left,sep,right=b.decode('ascii').partition(' OUT: ')
        check(sep and left.startswith('IN: ')and sm.encode(left[4:])==x,'input differs')
        y=[ids[token]for token in right.split()]
        check(1<=len(y)<=48,'actions')
        ans.append(y)
    return ans
def table(pred,truth):
    n=bad=total=right=length=0;seg={}
    for y,t in zip(pred,truth,strict=True):
        n+=1;bad+=int(y!=t)
        total+=len(t);length+=int(y is not None and len(y)==len(t))
        if y is not None:right+=sum(int(u==v)for u,v in zip(y,t))
        key='long'if len(t)>24 else 'short'
        v=seg.setdefault(key,[0,0]);v[0]+=int(y==t);v[1]+=1
    return dict(n=n,exact=n-bad,ref_actions=total,same_length=length,matching_positions=right,
                exact_by_length=seg)
def grade(d,root,corpus,eventpath,deps):
    xs=events(eventpath)
    jobs=[]
    for tag,size in SIZES.items():
        e=Engine(deps)
        rdir=root/('large34reset'+tag);pdir=root/('large34pilot'+tag)
        r=json.loads(read(rdir/'reset.json',RESET[tag]))
        p=json.loads(read(pdir/'pilot.json',PILOT[tag]))
        check(r['size']==size==p['size']and ROOTS[size][2]==r['numeric'],'reader')
        reset=json.loads(read(rdir/'reset_predictions.json',r['decisions']))
        trial=json.loads(read(pdir/'pilot_predictions.json',p['predictions']))
        path=root/('large34lane'+tag)/'signals.npy'
        read(path,r['numeric'])
        f=np.load(path,allow_pickle=False)
        calls=scan_port.batch(e,xs,f)
        check(sha(encode_output(calls))==r['decisions'],'HIA not equal')
        jobs.append((size,e.details(),reset,trial))
    y=refs(corpus,xs)
    order=np.random.Generator(np.random.PCG64(347519072893)).choice(len(xs),size=128,replace=False)
    save(d,'grades.json',{size:dict(hia=stats,reset=table(reset,y),
          continuous=table(trial,[y[i]for i in order]),disagree=sum(trial[j]!=reset[i]for j,i in enumerate(order)))
          for size,stats,reset,trial in jobs})
def confirm(d,root,corpus,eventpath,deps,receipt,pin):
    q=json.loads(read(receipt,pin))
    decisions=json.loads(read(root/'full_predictions.json',q['decisions']))
    packets=json.loads(read(root/'full_packets.json',q['packets']))
    xs=events(eventpath)
    for seq,x in zip(packets,xs,strict=True):
        check(len(x)==len(seq)and all(type(i)is int and 0<i<65536 for i in seq),'packets')
    e=Engine(deps)
    hard=[e.run(p)for p in packets]
    check(sha(encode_output(hard))==q['decisions'],'HIA replay')
    y=refs(corpus,xs)
    save(d,'full_grade.json',dict(size=q['size'],receipt=pin,hia=e.details(),all=table(decisions,y)))
