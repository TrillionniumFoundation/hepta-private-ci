"""Word-address-only Android projection. No semantic oracle or test answer imports."""
from pathlib import Path
import sys,json,hashlib,struct
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pizza_sem_train import read,sha,data,write
from pizza_sem_forward import FIT
import pizza_sem_guard as g
from pizza_panel_wire import load,unpack,consume
WIRE='d2f83c9bbf286a92a917866fe506760bc499b4c53c3aa289cf71ab03f284b84b'
ROOT=Path(__file__).resolve().parent
ARMS=['parent','edited','undo','wrong']
def check(q):
    if not q:raise ValueError('support mismatch')
def address(s):
    if not 1<=len(s)<=8 or not all('a'<=c<='z'for c in s):return -1
    n=0
    for c in s:n=32*n+ord(c)-96
    return n
def compile_book(book):
    # No panel inputs examined when compiling. Every covered word in the entire allowed alphabet is retained.
    candidates={}
    for text,tag in g.ANCHOR.items():candidates.setdefault(text[-1],set()).add(tag)
    for text,v in book.items():
        if v[2]:candidates.setdefault(text,set()).add(v[2])
    rows={}
    for word,z in candidates.items():
        i=address(word)
        if i<0 or len(z)!=1:continue
        k=next(iter(z))
        if k not in g.LABEL:continue
        check(i not in rows)
        rows[i]=k
    return sorted([i,k]for i,k in rows.items())
def mobile(rows,item,code):
    x=item['focus']
    if item['text'].split().count(x)!=1:return 0
    i=address(x)
    if i<1:return 0
    w=rows.get(i,0)
    return w if 0<w==code else 0
def assess(d,folder):
    manifest=read(d/'pizza_sem_books.json',FIT)
    book=read(d/'output/books.json',manifest['pinned'])['A']
    rows=compile_book(book)
    exact=write(folder/'pizza_wordgate.json',dict(schema=1,rows=rows,role_f32le=g.proof()['f32le']))
    # Protocol projection and full source-aware guard are compared after the numeric dictionary is frozen.
    panel=load(ROOT/'pizza_panel_wire.json',WIRE)
    W=unpack(panel);lookup=dict(rows)
    raw=bytearray();allowed=bytearray();masked=bytearray()
    records={}
    for name in ARMS:
        x=[];y=[];z=[]
        events=panel['arms'][name]['events']
        for item,stream in zip(panel['inputs'],events):
            candidate,_=consume(W,item,stream)
            p=g.SYMBOL[candidate[0]]if candidate else 0
            expected=g.guard_by_source({'A':book},'A',item,candidate)
            actual=mobile(lookup,item,p)
            check(actual==(g.SYMBOL[expected[0]]if expected else 0))
            x.append(p);y.append(actual);z.append(int(actual!=0))
        raw.extend(x);allowed.extend(y);masked.extend(z)
        records[name]=dict(n=len(y),proposed=sum(bool(k)for k in x),accepted=sum(z),
              accepted_u8=sha(bytes(y)),proposed_u8=sha(bytes(x)),enabled_u8=sha(bytes(z)))
    ref=dict(source=sha(Path(__file__).read_bytes()),wordgate=exact,wire=WIRE,authority='A',version=1,fit=FIT,
             nrows=len(rows),order=ARMS,by_arm=records,n=len(allowed),accepted_u8=sha(allowed),
             proposed_u8=sha(raw),enabled_u8=sha(masked),different_from_general_guard=0)
    print(write(folder/'pizza_wordgate_check.json',ref))
    print(json.dumps(ref))
if __name__=='__main__':assess(Path(sys.argv[1]),Path(sys.argv[2]))
