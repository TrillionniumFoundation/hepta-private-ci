"""Descriptive overlap only, disconnected from model and scoring. Exclude all splice windows."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import volumes
from hashlib import sha256
def segments(root,file,bucket):
    data=json.loads((root/file).read_bytes())
    each={}
    for item,info in data['books'].items():
        raw=(bucket/(item+'.txt')).read_bytes()
        assert sha256(raw).hexdigest()==info['sha256']
        each[item]=volumes.book(raw)
    out=[]
    for block in data['streams']:
        seq=[]
        for z in block['pieces']:
            q=each[str(z['title'])][z['lo']:z['hi']]
            assert sha256(q).hexdigest()==z['digest']
            seq.append(q)
        assert sha256(b''.join(seq)).hexdigest()==block['stream_sha256']
        out.append(seq)
    return out

def emit(book,k):
    for part in book:
        for t in range(k,len(part)+1):yield part[t-k:t]

def count(work):
    dev=segments(D.parent/'joint_context_return','REGISTER.json',work/'context_return/new')
    first=segments(D,'REGISTER.json',work/'joint_context_rank/new')
    later=segments(D,'FOLLOWUP_REGISTER.json',work/'joint_context_rank/new')
    tally={}
    for k in [9,16,64]:
        history=set()
        row={}
        for label,parts in zip(['devA','devB','A','B','C','D'],dev+first+later,strict=True):
            occurrences=list(emit(parts,k))
            count=sum(key in history for key in occurrences)
            row[label]=dict(total=len(occurrences),in_any_previous=count)
            history.update(occurrences)
        tally[str(k)]=row
    return tally
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(count(Path(sys.argv[1])),sort_keys=True,indent=1))
