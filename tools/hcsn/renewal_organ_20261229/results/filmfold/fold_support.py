"""Pre-scoring independent blocked-split commitments.
Reads only the two label-free projections. No row, token or ID output."""
from pathlib import Path
from functools import lru_cache
from hashlib import sha256
import json,os,sys,re
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from support_check import tokens,check,sha
PAIR_SHA='1eaa757b1606030b1d9fb5e5f6ae642292c3e75fff83a5a397373b0c292bfee1'
TEST_SHA='d7d7e1909bd55eeba90bf37e925afafe292e859760ab63476844e5f7eaa67875'
CUTS=(329282//8,329282//4,329282//2,329282)
FOLDS=tuple(range(5))
@lru_cache(maxsize=8192)
def bucket(form):
    key=tokens(form)
    raw=json.dumps(key,ensure_ascii=False,separators=(',',':')).encode('utf8')
    digest=sha256(b'hepta-movie-fold-v1\0'+raw).digest()
    return int.from_bytes(digest[:8],'big')%5
def mask(q):
    if q.count('[')!=1 or q.count(']')!=1:return ''
    start,_,suffix=q.partition('[')
    name,end,rest=suffix.partition(']')
    if not end or not name.strip():return ''
    return start+'[]'+rest
def read(path,pin,expected):
    check(path.is_file()and not path.is_symlink())
    h=sha256();count=0
    with path.open('rb')as f:
        for b in f:
            check(b.endswith(b'\n'))
            count+=1;h.update(b)
            yield count,b,json.loads(b.decode('utf8'))
    check(count==expected and h.hexdigest()==pin)
def take(h,n):return dict(n=n,sha256=h.hexdigest())
def build(pairs,questions):
    h=[sha256()for _ in FOLDS];n=[0]*5;result=[];seen={}
    for i,raw,(_src,dst)in read(pairs,PAIR_SHA,CUTS[-1]):
        b=bucket(dst)
        check(seen.setdefault(tokens(dst),b)==b)
        for f in FOLDS:
            if f!=b:
                h[f].update(raw);n[f]+=1
        if i in CUTS:
            check(sum(n)==i*4)
            result.append([take(h[f],n[f])for f in FOLDS])
    test=[sha256()for _ in FOLDS];total=[0]*5;malformed=0
    for i,raw,q in read(questions,TEST_SHA,78186):
        dst=mask(q);malformed+=not dst
        f=bucket(dst)
        check(seen.get(tokens(dst),f)==f)
        test[f].update(raw);total[f]+=1
    check(len(result)==4 and sum(total)==78186)
    return dict(code=sha(Path(__file__).read_bytes()),dependency=sha((HERE/'support_check.py').read_bytes()),
                inputs=[PAIR_SHA,TEST_SHA],cuts=CUTS,train=result,test=[take(test[f],total[f])for f in FOLDS],
                malformed=malformed)
def compare(own,other):
    check(own['train']==other['train'] and own['test']==other['test'])
    return dict(heldout_hash_tested=5,train_hash_tested=20,consistent=True)
if __name__=='__main__':
    os.umask(0o077)
    check(len(sys.argv)in (3,4))
    result=build(*map(Path,sys.argv[1:3]))
    if len(sys.argv)==4:result=compare(result,json.loads(Path(sys.argv[3]).read_bytes()))
    print(json.dumps(result,indent=2,sort_keys=True))
