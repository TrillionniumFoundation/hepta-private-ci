"""Use public Flickr8k captions and authenticated quantized text frames to recover row identities."""
import argparse,collections,hashlib,itertools,json,re,zipfile
from pathlib import Path
import numpy as np

PERM=np.asarray(list(itertools.permutations(range(5))),dtype='i1')
CAP=np.arange(5)[None,:]
BOUNDS=(0,6000,7000,8000)


def load(root,tokenizer):
    with zipfile.ZipFile(root/'Flickr8k_text.zip') as z:
        captions={}
        for ln in z.read('Flickr8k.token.txt').decode().splitlines():
            a,c=ln.split('\t',1);n,idx=a.rsplit('#',1);captions.setdefault(n,[None]*5)[int(idx)]=c.strip()
        names=sum([z.read('Flickr_8k.'+s+'Images.txt').decode().split() for s in ('train','dev','test')],[])
    assert len(set(names))==8000
    data=np.load(root/'original-panel.npz',allow_pickle=False)
    lens=data['text_active_pairs'].reshape(8000,5).astype(int)
    bits=np.unpackbits(data['text_3bit'],bitorder='little').reshape(-1,3)
    frames=(bits@np.asarray([1,2,4],dtype='u1')).astype('i4').reshape(8000,5,8,7)
    integers=(frames@np.asarray([8**i for i in range(7)],dtype='i4'))
    book={};hashed=[];lengths=[]
    for name in names:
        p=[];ls=[]
        for sentence in captions[name]:
            words=re.findall(tokenizer,sentence.lower())[:16]
            pair=[tuple(words[i:i+2]) for i in range(0,len(words),2)]
            ls.append(max(1,len(pair)));p.append([book.setdefault(x,len(book)) for x in pair]+[-1]*(8-len(pair)))
        hashed.append(p);lengths.append(ls)
    return names,captions,np.asarray(hashed),np.asarray(lengths),lens,integers,book


def groups(lengths):
    out=collections.defaultdict(list)
    for i,row in enumerate(lengths):out[tuple(sorted(row))].append(i)
    return out


def anchors(lex,raw,ids,codes,partition=None):
    a=groups(lex);b=groups(raw);observed=collections.defaultdict(set)
    for sig,ss in a.items():
        tt=b.get(sig,[])
        if len(ss)!=1 or len(tt)!=1:continue
        if partition is not None and hashlib.sha256(bytes(sig)).digest()[0]%2!=partition:
            continue
        i,j=ss[0],tt[0]
        for k in range(5):
            options=np.flatnonzero(raw[j]==lex[i,k])
            if len(options)!=1:continue
            l=options[0]
            for idx,v in zip(ids[i,k],codes[j,l]):
                if idx!=-1:observed[idx].add(int(v))
    return {i:next(iter(vals)) for i,vals in observed.items() if len(vals)==1}


def align_block(ids,lens,raw,codes,table,offset):
    N=len(ids);gt=groups(raw)
    values=table[ids];predicted=values>=0
    relations={};reverse=collections.Counter();unique_pairs={}
    for i in range(N):
        matches=[]
        targets=gt.get(tuple(sorted(lens[i])),[])
        if not targets:continue
        for j in targets:
            valid=(lens[i,:,None]==raw[j,None,:])&np.all((~predicted[i,:,None,:])|(values[i,:,None,:]==codes[j,None,:,:]),axis=-1)
            if not valid.any(0).all() or not valid.any(1).all():continue
            good=PERM[np.all(valid[CAP,PERM],axis=1)]
            if not len(good):continue
            matches.append(j);reverse[j]+=1
            if len(matches)==1:unique_pairs[(i,j)]=good
        if len(matches)==1:relations[i]=matches[0]
    return [(i+offset,j+offset,unique_pairs[(i,j)]) for i,j in relations.items() if reverse[j]==1]


def restore(root,tokenizer,partition=None):
    names,cap,ids,lens,raw,codes,book=load(root,tokenizer);table=np.full(len(book)+1,-1,dtype='i4')
    first=anchors(lens,raw,ids,codes,partition)
    for idx,code in first.items():table[idx]=code
    steps=[]
    for itr in range(12):
        paired=[]
        for a,b in zip(BOUNDS,BOUNDS[1:]):
            paired.extend(align_block(ids[a:b],lens[a:b],raw[a:b],codes[a:b],table,a))
        votes=collections.defaultdict(lambda:collections.defaultdict(set));strong=set();resolved=0
        for i,j,perms in paired:
            hitframes=table[ids[i]]>=0;caption_support=(hitframes.sum(axis=-1)>=1).sum()
            for k in range(5):
                v=np.unique(perms[:,k])
                if len(v)!=1:continue
                resolved+=1;l=int(v[0])
                for idx,code in zip(ids[i,k],codes[j,l]):
                    if idx<0:continue
                    votes[int(idx)][int(code)].add(i)
                    if hitframes[k].sum()>=2 and caption_support>=2:strong.add((int(idx),int(code)))
        conflicts=0;new=0
        for idx,v in votes.items():
            if len(v)!=1:
                conflicts+=1;continue
            c,photos=next(iter(v.items()))
            if table[idx]>=0:
                if table[idx]!=c:raise ValueError('changed anchored observation')
            elif len(photos)>=2 or (idx,c) in strong:
                table[idx]=c;new+=1
        steps.append(dict(iteration=itr,photos=len(paired),captions=resolved,new_token_pairs=new,conflicts=conflicts,total_dictionary=int((table>=0).sum())))
        print(steps[-1],flush=True)
        if not new:break
    records=[]
    for i,j,perms in paired:
        caps=[]
        for l in range(5):
            opts=np.unique(np.where(perms==l)[1])
            if len(opts)!=1:caps.append(None);continue
            k=int(opts[0]);valid=ids[i,k]>=0
            nknown=int((table[ids[i,k,valid]]>=0).sum())
            caps.append(dict(source_caption_number=k,text=cap[names[i]][k],agreed_known_frames=nknown,active_frames=int(lens[i,k])))
        records.append(dict(panel_image_index=j,jpeg=names[i],official_split='train' if i<6000 else 'validation' if i<7000 else 'test',captions_in_panel_order=caps))
    records.sort(key=lambda r:r['panel_image_index'])
    dest=root/'identifier-restoration';dest.mkdir(exist_ok=True)
    obj=dict(tokenizer=tokenizer,steps=steps,records=records,initial_dictionary=len(first),matched_per_split=[sum(a<=r['panel_image_index']<b for r in records) for a,b in zip(BOUNDS,BOUNDS[1:])])
    (dest/'matched-v1.json').write_text(json.dumps(obj,separators=(',',':'),sort_keys=True))
    np.savez_compressed(dest/'learned-token-pairs.npz',left=np.array([k[0] for k in book]),right=np.array([k[1] if len(k)>1 else '' for k in book]),code=table[:-1])
    print('final',obj['matched_per_split'],len(records),len(first),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('--tokenizer',default='[a-z0-9]+');p.add_argument('--seed-partition',type=int,choices=[0,1]);a=p.parse_args()
    restore(a.root,a.tokenizer,a.seed_partition)
