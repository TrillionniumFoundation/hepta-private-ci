"""Post-score structural check with all label bytes excluded before decoding."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
from functools import lru_cache
import sys,os,json,re
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import meta_project as mp
def check(ok):
    if not ok:raise ValueError('support audit mismatch')
def sha(b):return sha256(b).hexdigest()
@lru_cache(maxsize=8192)
def tokens(t):
    out=[];seq=''
    for x in t.lower().replace('[]','\0'):
        if 'a'<=x<='z' or '0'<=x<='9':
            seq+=x
        else:
            if seq:out.append(seq);seq=''
            if x=='\0':out.append('[]')
    if seq:out.append(seq)
    value=tuple(out)
    check(value==tuple(re.findall(r'\[\]|[a-z0-9]+',t.lower())))
    return value
def visible(source,pins,h,split,s,n):
    raw=mp.verified(source,f'{h}-hop/{s}/qa_{split}.txt',pins)
    count=0
    for line in raw.splitlines():
        question,sep,_=line.partition(b'\t')
        check(sep and question.count(b'[')==question.count(b']')==1)
        left,_,suffix=question.partition(b'[')
        name,close,right=suffix.partition(b']')
        check(name and close and b'\0' not in question)
        template=(left+b'[]'+right).decode('utf8')
        yield template,tokens(template)
        count+=1
    check(count==n)
def analyse(source,owner,extra):
    train=(HERE/'training_only_pins.json').read_bytes()
    test=(owner/'projection_inputs.json').read_bytes()
    check(sha(train)=='0f4ac5f04510490a8c580782154ada4ba36d7431092ca0aee3c34757fdc7735c')
    check(sha(test)=='6b9a344e5a0d2ce5881b57db2afdf3ebc7fbe9dfbaa2cd549280a7d5e994596a')
    train,test=map(json.loads,(train,test))
    actual={}
    for k in ('parent','back','g1','g2','g3','g4','fine'):
        path=extra/(k+'.jsonl')
        check(not path.is_symlink()and path.is_file())
        actual[k]=sha(path.read_bytes())
    pins=json.loads((HERE/'adapt_seals.json').read_bytes())['sha']
    check(all(actual[k]==pins['pulse'if k in ('parent','back')else k]for k in actual))
    groups={}
    for s in ('vanilla','ntm'):
        counts=Counter();tok=Counter();summary={}
        for h,n in enumerate(mp.TRAIN,1):
            for t,k in visible(source,train,h,'train',s,n):
                counts[t]+=1;tok[k]+=1
        for h,n in enumerate(mp.TEST,1):
            z=Counter();v=set();l=set()
            for t,k in visible(source,test,h,'test',s,n):
                z['n']+=1;v.add(t);l.add(k)
                z['literal_missing']+=counts[t]==0
                z['tokens_missing']+=tok[k]==0
                z['token_support_one']+=tok[k]==1
                z['token_support_multiple']+=tok[k]>=2
            check(z['tokens_missing']+z['token_support_one']+z['token_support_multiple']==n)
            summary[h]=dict(z,distinct_templates=len(v),distinct_keys=len(l))
        groups[s]=dict(train_rows=sum(counts.values()),unique_templates=len(counts),unique_keys=len(tok),coverage=summary)
    return dict(program=sha(Path(__file__).read_bytes()),coverage=groups,outputs=actual,restored=True)
if __name__=='__main__':
    os.umask(0o077)
    check(len(sys.argv)==4)
    print(json.dumps(analyse(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
