"""Separate TRAIN-only verifier. No data from this process is sent to the actor."""
from pathlib import Path
import json,sys
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from pair_launch import actor,need,read,sha,PINS,OBSERVE,G6,INPUT
TRAIN='ff4c5d32025e337c4d5e4b34b4594082a73eed8a7038f807a8c14acdd0844c28'
LOCK={
 'pair_1.json':'2ec7a3761e8c6d1c6d3258a81628b4684dda12e3437b68b0114d5d2a4ddf6395',
 'pair_receipt.json':'2972621b63fe1a53542299cee3a70bb89df1b2530236e983ff8c63b6d3c7424d',
 'cross1.json':'4091e004a0994fd193f54ad33d6dc2b9ec61b713f72a999eb026be6749f30238',
 'cross2.json':'640c6ae47ccc67f8c6026295766d65f080b43a1573235c0867a6f7871434f6a2',
 'single1.json':'d9aebc849f567622f54fdc4bfb326211d3295fdcfcb3d61c92e0826c08681ce7',
 'single2.json':'9266513fe163f8cb6d3a6b10efb573a263803796800405017ddb5a4980cfb45e',
 'receipt.json':'7c92489bfb5c1ac9a9f71e0b8720c9f5cd2cb86e9271da8ff8f30098713f019f'}
def decode(x):
    r,c=divmod(x,1024)
    return [[i,j]for i in range(r.bit_length())if r>>i&1 for j in range(c.bit_length())if c>>j&1]
def ref(y):
    # Non-rectangular, unsorted, or duplicate references can never match this model.
    r=c=0
    for i,j in y:
        if not(0<=i<30 and 0<=j<10):return -1
        r|=1<<i;c|=1<<j
    z=r*1024+c
    return z if decode(z)==y else -1
def delta(v,groups):
    return dict(turn_gain=v[0],turn_loss=v[1],all_gain=v[2],all_loss=v[3],late_gain=v[4],late_loss=v[5],
                positive=sum(x>0 for x in groups.values()),negative=sum(x<0 for x in groups.values()))
def ok(d):return not d['turn_loss']and d['all_gain']>0 and d['turn_gain']>0 and d['positive']>0
def brief(z):return [z['turn_gain'],z['all_gain'],z['late_gain'],z['positive']]
def examine(src,guards,inp,g6,key,joint,cross,gen):
    groups=[set(),set()]
    refs=[[ref(y)for y in map(list,json.loads(s))]for s in read(key,TRAIN).splitlines()]
    stream=actor(src,guards,inp,g6,gen)
    name,idx,ops,links,start=next(stream);need(name=='plan' and gen==idx,'generation')
    L=len(links);S=len(ops)
    state=[[[0]*6,[0]*6]for _ in range(L)]
    tables=[[{},{}]for _ in range(L)]
    fail=[0]*L;first=[0]*L;witness=[-1]*L;changes=[0]*L
    total=0;hit=[Counter(),Counter()];one=Counter();two=Counter();both=Counter()
    winner=links.index([41,106])if gen==1 else -1
    syn=[dict(turns=0,dialogs=0)for _ in range(2)]
    for case,ob in enumerate(stream):
        if ob[0]=='done':
            _,log,hashes=ob;break
        _,label,g,base,updates=ob
        groups[g].add(label);n=len(base);allmask=(1<<n)-1;gold=refs[case]
        need(n==len(gold)==len(updates),'shape')
        old=sum(1<<t for t in range(n)if base[t]==gold[t])
        hit[g].update(dialogs=int(old==allmask),turns=old.bit_count(),first=old&1,later=(old>>1).bit_count())
        edited={}
        for t,u in enumerate(updates):
            for j in range(0,len(u),2):
                o,v=u[j],u[j+1];changes[o]+=1
                if v==gold[t] or (old>>t)&1:edited[o]=edited.get(o,old)^(1<<t)
        for i,v in edited.items():
            if i<S and witness[i]<0 and old&~v:witness[i]=case
        for i,v in edited.items():
            gain=v&~old;loss=old&~v
            row=state[i][g];row[0]+=gain.bit_count();row[1]+=loss.bit_count()
            row[2]+=v==allmask;row[3]+=old==allmask
            row[4]+=(gain>>1).bit_count();row[5]+=(loss>>1).bit_count()
            if v==allmask or old==allmask:
                z=tables[i][g];z[label]=z.get(label,0)+int(v==allmask)-int(old==allmask)
            if loss:
                if not first[i]:first[i]=total+(loss&-loss).bit_length()
                a,b=links[i]
                if i>=start and case in (witness[a],witness[b]):fail[i]=1
                elif not fail[i]:fail[i]=2
        if winner>=0:
            a,b=links[winner];v=edited.get(winner,old)
            x=edited.get(a,old);y=edited.get(b,old)
            syn[g]['turns']+=(v&~(old|x|y)).bit_count()
            syn[g]['dialogs']+=v==allmask and all(z!=allmask for z in (x,y,old))
        total+=n
    need(list(stream)==[]and total==12276 and case==4257,'all sessions')
    def fetch(k):return json.loads(read((joint if k.startswith('pair')else cross)/k,LOCK[k]))
    pairReport=fetch('pair_receipt.json')
    history=fetch('receipt.json')['hist'];current=history[gen-1]
    original=pairReport['generations'][0]
    need(log['base']==(original['predictions']if gen==1 else history[0]['output']),'parent digest')
    need(hit==(original['score']if gen==1 else history[0]['scores']),'prior grade')
    need([len(v)for v in groups]==[333,359],'split')
    if gen==1:
        need(log['winner']==current['output'] and syn==current['synergy'],'accepted branch')
    singles=fetch(f'single{gen}.json');pairs=fetch(f'cross{gen}.json')
    same=fetch('pair_1.json')if gen==1 else[]
    need(len(singles)==len(hashes)==S and len(pairs)==L-start,'counts')
    if gen==1:need(len(same)==start,'same')
    short=[];winners=[];stale=Counter();samePass=Counter();means=Counter();singleStop=Counter()
    for i in range(L):
        d=[delta(a,b)for a,b in zip(state[i],tables[i],strict=True)]
        a,b=links[i]
        if i<S:
            item=singles[i]
            need([item['k'],item['i'],item['d']]==ops[i]and item['delta']==d and item['sha256']==hashes[i],'single')
            singleStop['loss']+=int(bool(fail[i]))
        if gen==1 and i<start:
            k,idx,step=ops[a];steps=[[idx,step]]
            if b>=0:
                x,u,t=ops[b];need(x==k,'arm');steps.append([u,t])
            v=same[i]
            need(v[:2]==[k,steps] and (len(v)==5)==bool(fail[i]),'same head loss')
            need(v[2]+v[3]==(first[i]or total),'same head stop position')
            samePass['op_count']+=1;samePass['loss']+=int(bool(fail[i]))
            if fail[i]:
                samePass['lost_turns']+=sum(t['turn_loss']for t in d)
                continue
            flags=list(map(ok,d));need(v[5:]==[changes[i],list(map(brief,d)),flags],'same head survivors')
            samePass['eligible']+=flags[0];samePass['both']+=all(flags)
        if i<start:continue
        q=pairs[i-start]
        need(q[:3]==[a,b,fail[i]],'failure witness')
        means[['survivors','priority_failure','other_failure'][fail[i]]]+=1
        means['turn_losses']+=sum(z['turn_loss']for z in d)
        means['turn_gains']+=sum(z['turn_gain']for z in d)
        if witness[a]>=0 or witness[b]>=0:
            stale['single_loss']+=1
            if fail[i]!=1:stale['first_loss_repaired']+=1
            if fail[i]==0:stale['all_losses_avoided']+=1
        else:
            if fail[i]:stale['combined_loss_only']+=1
        if fail[i]:continue
        flags=list(map(ok,d))
        need(q[3:]==[list(map(brief,d)),list(map(int,flags))],'survivors')
        if flags[0]:
            short.append(i)
            if flags[1]:
                u=d[0];rank=(-u['all_gain'],-u['turn_gain'],-u['positive'],i-start)
                winners.append((rank,i,d))
    need((means['priority_failure'],means['other_failure'],means['survivors'])==
         tuple(current['summary'][k]for k in ('witness','late','full')),'all cases')
    need(len(short)==current['eligible']and len(winners)==current['pass'],'qualification')
    if winners:
        winners.sort()
        _,i,d=winners[0];a,b=links[i]
        need(current['pick']==dict(a=a,b=b,order=i-start,delta=d,accept=True),'order')
    else:need(current['pick']is None,'no further candidate')
    if gen==1:
        old=pairReport['tally'][0]
        need((samePass['loss'],samePass['eligible'],samePass['both'])==(old['lossStop'],old['eligible'],old['both']),'joint')
    return dict(generation=gen,single_count=S,solo=singleStop,same=samePass,cross_count=L-start,cross=means,
                interaction=stale,eligible=len(short),pass_count=len(winners),current_hit=hit,author=log,
                selected=current['pick'],synergy=syn if winners else None,passed=[dict(order=i-start,steps=[ops[a]for a in links[i]],delta=d)for _,i,d in winners])
if __name__=='__main__':
    need(len(sys.argv)==9,'SRC GUARD INPUT G6 TRAIN_KEY JOINT CROSS GEN')
    args=[Path(s).resolve()for s in sys.argv[1:-1]]
    a=examine(*args,int(sys.argv[-1]))
    print(json.dumps(a,separators=(',',':'),sort_keys=True))
