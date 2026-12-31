"""ReDial prefix adapter. read() never emits workers, text, targets, or the dialogue ID."""
from pathlib import Path
import sys,json,io,zipfile,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from budget_source import cue,user,close,ask,need
from star_source import finished,refine
PIN='b48756681ec6f84e0af36979c5e9baa21ea8d9e7036b8764ea9b787bb0baf69b'
BLOB='ea92d9c739ea95537fa6a193ae863ac86df62f63'
def sha(x):
    return hashlib.sha256(x).hexdigest()
def printrow(*fields):
    print(json.dumps(fields,separators=(',',':')))
def steps(dialog):
    last=recent=runs=0
    for role,text in dialog:
        s=cue(text)
        if role=='customer':
            recent=int(bool(user.search(s)))
            runs+=int(last!=role)
        else:
            need(role=='agent')
            asking='?' in s or bool(ask.search(s))
            g=4*recent+2*int(bool(close.search(s)))+int(asking)
            sub=int('?' in s) if asking else int(bool(finished.search(s)))
            yield 'observe',runs,8*g+2*sum(runs>=k for k in (2,5,8))+sub
        last=role
    yield 'end',runs
def parse(d):
    a,b=d['initiatorWorkerId'],d['respondentWorkerId']
    need(a!=b)
    out=[]
    for m in d['messages']:
        sender=m['senderWorkerId']
        need(sender in (a,b) and type(m['text']) is str)
        out.append(('customer' if sender==a else 'agent',m['text']))
    return (a,b),d['conversationId'],tuple(out)
def read(z,part):
    path=part+'_data.jsonl'
    row,=[e for e in z.infolist() if e.filename==path]
    need(row.file_size=={'train':28762643,'test':3790112}[part])
    with z.open(row) as stream:
        for line in stream:
            if line.strip():
                yield parse(json.loads(line))
def verify(filename):
    d=filename.read_bytes()
    need(len(d)==5765261 and sha(d)==PIN and hashlib.sha1(b'blob 5765261\0'+d).hexdigest()==BLOB)
    return zipfile.ZipFile(io.BytesIO(d))
def recount(d):
    rows=list(steps(d))
    n=rows.pop()[1]
    v=[(i,int(n>t),int(n>=t+3)) for _,t,i in rows]
    need(v==list(refine(d)))
    return v
def run(mode,path):
    need(mode in ('train','stream'))
    workers,ids,known=set(),set(),set()
    with verify(path) as z:
        cases=[]
        turns=dups=dupids=0
        for people,key,d in read(z,'train'):
            turns+=len(d)
            workers.update(people)
            dups+=d in known
            dupids+=key in ids
            known.add(d)
            ids.add(key)
            if mode=='train':
                cases.append(recount(d))
        if mode=='train':
            need(len(cases)>5632)
            def panels(limit):
                breaks=[0,512]+[1024+(limit-1024)*j//7 for j in range(8)]
                out=[]
                for l,h in zip(breaks,breaks[1:]):
                    counts=[[0,0,0] for _ in range(64)]
                    for row in cases[l:h]:
                        for i,x,y in row:
                            counts[i][0]+=1
                            counts[i][1]+=x
                            counts[i][2]+=y
                    out.append(dict(lo=l,hi=h,full=counts))
                return out
            print(json.dumps(dict(pin=PIN,dialogs=len(cases),turns=turns,workers=len(workers),
                duplicate_ids=dupids,duplicate_seq=dups,train=panels(5632),extended=panels(len(cases))),
                sort_keys=True,separators=(',',':')))
            return
        unseen=set()
        overlap=set()
        ids2=set()
        same=duplicates=dupids=turns=0
        for people,key,d in read(z,'test'):
            overlap.update(p for p in people if p in workers)
            unseen.update(people)
            dupids+=int(key in ids or key in ids2)
            ids2.add(key)
            duplicates+=d in known
            known.add(d)
            turns+=len(d)
            printrow('begin')
            for event in steps(d):
                printrow(*event)
            same+=1
        printrow('meta',dict(dialogs=same,workers=len(unseen),overlap=len(overlap),duplicate_ids=dupids,
                     duplicate_seq=duplicates,turns=turns,pin=PIN))
def check():
    seq=(('customer','Hello'),('customer','how are you'),('agent','do you agree?'),
         ('agent','Confirmed'),('customer','thank you'),('agent','welcome'),
         ('customer','thanks'),('agent','ok'),('customer','done'))
    for i in range(len(seq)+1):
        need(list(steps(seq[:i]))[:-1]==list(steps(seq[:i]+(('customer','bye'),)))[:-1])
        recount(seq[:i])
    print(json.dumps(dict(prefix=True,labels=recount(seq))))
if __name__=='__main__':
    if len(sys.argv)==2 and sys.argv[1]=='test':
        check()
    else:
        run(sys.argv[1],Path(sys.argv[2]))
