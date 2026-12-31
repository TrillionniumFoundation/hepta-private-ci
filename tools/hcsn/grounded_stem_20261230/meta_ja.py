"""Only the designated public JMultiWOZ archive. No unpickling or remote code."""
import hashlib,json,re,sys,zipfile,unicodedata
from pathlib import Path

def check(v):
    if not v:
        raise ValueError("JMultiWOZ split or fixture")

def normalize(text):
    return unicodedata.normalize('NFKC',text).lower().strip()

def cues(u,s,mode):
    if mode=='position':
        return 0
    if mode=='english':
        f=bool(re.search(r"\b(thanks?|thank you|bye|goodbye|no more|nothing else)\b",u))
        g=bool(re.search(r"\b(goodbye|have a nice day|thank you for|welcome|take care)\b",s))
        q='?' in s or bool(re.search(r"\b(which|what|would you|how many|anything else)\b",s))
    else:
        check(mode=='ja')
        f=bool(re.search(r'ありがとう|有難う|以上|これで|それだけ|他にはない|結構です|大丈夫です|助かり|さようなら|もういい',u))
        g=bool(re.search(r'ありがとうございまし|ご利用ありがとう|またの|お待ちして|良い旅|よい旅|お気をつけ|良い一日|お楽しみ|さようなら|失礼いたし',s))
        q='?' in s or bool(re.search(r'ですか|ますか|しょうか|いかが|お教え|教えて|どちら|何名|何時|お伺い|他に|ほかに',s))
    return 4*int(f)+2*int(g)+int(q)

def project(turns,mode):
    current=''
    last='SYSTEM'
    runs=0
    history=[]
    for role,s in turns:
        if role=='USER':
            if last!=role:
                runs+=1
            current=normalize(s)
        else:
            c=cues(current,normalize(s),mode)
            history.append((4*c+sum(runs>=k for k in (2,5,8)),runs))
        last=role
    for idx,t in history:
        yield idx,int(runs-t>=1),int(runs-t>=3)

def at(groups,prior,mode):
    a=[[0]*3 for _ in range(32)]
    b=[[0]*3 for _ in range(32)]
    skipped=0
    for turns in groups:
        key=tuple(turns)
        known=key in prior
        prior.add(key)
        skipped+=int(known)
        for ix,x,y in project(turns,mode):
            for v in ([a] if known else [a,b]):
                v[ix][0]+=1
                v[ix][1]+=x
                v[ix][2]+=y
    return dict(full=a,distinct=b,duplicates=skipped,dialogs=len(groups))

def process(f):
    raw=f.read_bytes()
    check(len(raw)==11016438 and hashlib.sha1(b'blob 11016438\0'+raw).hexdigest()=='d5652056febc647bd5907aadd39ce39fe2ea2702')
    with zipfile.ZipFile(f) as z:
        def read(name):
            keys=[n for n in z.namelist() if n.split('/')[-1]==name]
            check(len(keys)==1 and z.getinfo(keys[0]).file_size<512000000)
            return json.loads(z.read(keys[0]))
        tx=read('dialogues.json')
        ids=read('split_list.json')
    train,dev,test=map(ids.get,('train','dev','test'))
    all_ids=train+dev+test
    check(len(tx)==len(all_ids)==len(set(all_ids)) and set(all_ids)==set(tx))
    check(len(train)>=3584 and len(dev)>0 and len(test)>0)
    turns={k:[(v['speaker'],v['utterance']) for v in tx[k]['turns']] for k in all_ids}
    check(all(t and all(role in ('USER','SYSTEM') and type(s) is str for role,s in t) for t in turns.values()))
    slices=[train[:1024],train[1024:2048],train[2048:2560],train[2560:3072],train[3072:3584],train[3584:],dev,test]
    out=dict(splits=list(map(len,(train,dev,test))),sha256=hashlib.sha256(raw).hexdigest(),modes={})
    for mode in ['ja','english','position']:
        seen=set()
        out['modes'][mode]=[at([turns[k] for k in batch],seen,mode) for batch in slices]
    return out

if __name__=='__main__':
    print(json.dumps(process(Path(sys.argv[1])),sort_keys=True))
