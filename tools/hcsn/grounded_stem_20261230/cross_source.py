"""Frozen CrossWOZ Chinese address map and prefix-only aggregate extraction."""
from pathlib import Path
import sys,re,hashlib,json,zipfile,io
REF='df82c9fdff91b9b130f2d6b89110d3870ba6260e'
SPECS={
 'train':('train',13624132,'57eb9cbd004a2e59f301f9e1bdc5500ddf2a98ef',[0,512,1024,1593,2163,2733,3302,3872,4442,5012]),
 'dev':('val',1368203,'6de13a813f308802dab90d851132a17bc5064a73',[0,250,500]),
 'test':('test',1367462,'5408e20adcc61347533b5ab1fa9ca4e65f269743',[0,500])}
END=re.compile(r'再见|拜拜|不用了|没别的|没有了|没问题了|就这些|谢谢|多谢|辛苦|感谢|不需要了|没事了|够了|可以了')
CLOSE=re.compile(r'再见|拜拜|不客气|不用谢|别客气|应该的|很高兴|祝您|祝你|旅途愉快|玩得开心|一路顺风|为您服务')
ASK=re.compile(r'还需|请问|吗|么[？?。！!]*$|哪[个些家儿里]|多少|几[人位点星]|是否|什么|能否|要不要|有没有|如何|怎么')
DONE=re.compile(r'已为|已经|成功|为您叫|帮您叫|给您叫|车牌|车型|预订好|行程|一路平安|出行愉快|再见|不用谢|不客气')

def need(v):
    if not v:
        raise ValueError('structure')

def routed(seq):
    last=recent=n=0
    for role,s in seq:
        need(role in ('usr','sys') and type(s) is str)
        t=''.join(s.split())
        if role=='usr':
            n+=int(last!='usr')
            recent=int(bool(END.search(t)))
        else:
            question='?' in t or '？' in t
            asking=question or bool(ASK.search(t))
            c=4*recent+2*bool(CLOSE.search(t))+asking
            b=sum(n>=i for i in (2,5,8))
            extra=question if asking else bool(DONE.search(t))
            yield 8*c+2*b+int(extra),n
        last=role

def examples(seq):
    total=sum(role=='usr' and (not j or seq[j-1][0]!='usr') for j,(role,_) in enumerate(seq))
    return [(i,int(total>=n+1),int(total>=n+3)) for i,n in routed(seq)]

def panel(seen,seqs,lo,hi):
    a=dict(lo=lo,hi=hi,dialogs=hi-lo,positions=0,full=[[0]*3 for _ in range(64)],
           distinct=[[0]*3 for _ in range(64)])
    dup=0
    need(len(seqs)==hi-lo)
    for seq in seqs:
        rows=examples(seq)
        prior=seq in seen
        dup+=prior
        seen.add(seq)
        for i,x,y in rows:
            a['positions']+=1
            for k in (['full'] if prior else ['full','distinct']):
                entry=a[k][i]
                entry[0]+=1
                entry[1]+=x
                entry[2]+=y
    return a,dup

def read(raw,stage):
    base,n,blob,cuts=SPECS[stage]
    need(len(raw)==n and hashlib.sha1(('blob %d\0'%len(raw)).encode()+raw).hexdigest()==blob)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        files=[f for f in z.infolist() if f.filename==base+'.json']
        need(len(files)==1 and files[0].file_size<700000000)
        data=json.loads(z.read(files[0]))
    need(type(data) is dict and len(data)==cuts[-1])
    out=[]
    for obj in data.values():
        seq=tuple((v['role'],v['content']) for v in obj['messages'])
        need(len(seq)>0 and all(type(s) is str and r in ('sys','usr') for r,s in seq))
        out.append(seq)
    return out

def extract(stage,files):
    names=list(SPECS)
    need(stage in names and len(files)==names.index(stage)+1)
    seen=set()
    history=[]
    for part,path in zip(names,files):
        raw=path.read_bytes()
        rows=read(raw,part)
        if part!=stage:
            seen.update(rows)
            continue
        cuts=SPECS[stage][3]
        blocks=[]
        for a,b in zip(cuts,cuts[1:]):
            block,duplicates=panel(seen,rows[a:b],a,b)
            history.append(duplicates)
            blocks.append(block)
        meta=dict(ref=REF,sha256=hashlib.sha256(raw).hexdigest(),turns=sum(map(len,rows)),duplicates=history)
        return {'metadata':meta,part:blocks[0] if part=='test' else blocks}
    raise ValueError('absent')

def selftest():
    seq=(('usr','请推荐地铁'),('usr','希望近一点'),('sys','您在哪儿？'),('sys','请问'),
         ('usr','你好'),('sys','已为您叫车'),('usr','行'),('sys','好的'),('usr','谢谢'),('sys','不客气'))
    need(examples(seq)==[(9,1,1),(8,1,1),(3,1,0),(2,1,0),(51,0,0)])
    need(list(routed(seq))[0]==list(routed(seq[:3]))[0])
    need(examples(seq[:3])==[(9,0,0)])
    row,n=panel(set(),[seq,seq],0,2)
    need(n==1 and row['positions']==10 and sum(v[0] for v in row['distinct'])==5)
    for k in SPECS:
        try:
            read(b'',k)
        except ValueError:
            continue
        raise ValueError('accepted')
    return dict(prefix=True,duplicates=True,roles=True,stages=len(SPECS))
if __name__=='__main__':
    out=selftest() if sys.argv[1:]==['--selftest'] else extract(sys.argv[1],list(map(Path,sys.argv[2:])))
    print(json.dumps(out,sort_keys=True,separators=(',',':')))
