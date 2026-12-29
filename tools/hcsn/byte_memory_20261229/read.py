"""Predeclared causal byte memory with two exact event states per sparse transition."""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256
import json,math,resource,time,re
from pathlib import Path
import numpy as np

DOC=Path(__file__).resolve().parents[3]/'research/hcsn_byte_memory_20261229'
NAMES=('static','event','single','count')
LAGS=(0,32,128,256)

def need(ok,reason):
    if not ok:raise ValueError(reason)

def source(folder,i):
    data=(folder/f'pg{i}.txt').read_bytes()
    record=json.loads((DOC/'SOURCES.json').read_bytes())['reference' if i==11 else 'confirmation']
    need(len(data)==record['bytes'] and sha256(data).hexdigest()==record['sha256'],'source')
    data.decode('utf-8-sig')
    headings=list(re.finditer(rb'(?m)^CHAPTER ([IVXLCDM]+)\.[ \t]*\r?$',data))
    need([m[1].decode() for m in headings]=='I II III IV V VI VII VIII IX X XI XII'.split(),'chapters')
    end=re.search(rb'(?m)^\*\*\* END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK .*\*\*\*[ \t]*\r?$',data)
    need(end and end.start()>headings[-1].end(),'footer')
    indices=[m.start() for m in headings]+[end.start()]
    return [data[a:b] for a,b in zip(indices,indices[1:])]


def reference(chapters):
    d=defaultdict(Counter)
    for text in chapters:
        for j,y in enumerate(text):
            for k in range(min(j,6)+1):
                d[text[j-k:j]][y]+=1
    table={k:(dict(c),sum(c.values()),len(c)) for k,c in d.items()}
    return table


def static(table,ctx,target):
    base,n,_=table[b'']
    p=(base.get(target,0)+.1)/(n+25.6)
    for i in range(1,min(6,len(ctx))+1):
        row=table.get(ctx[-i:])
        if row is None:break
        d,n,t=row
        p=(d.get(target,0)+t*p)/(n+t)
    return p


class Reader:
    def __init__(self,tab):
        self.tab=tab
        self.t=0
        self.ctx=b''
        self.rows=defaultdict(dict)
    def feed(self,y):
        self.t+=1
        for i in range(2,len(self.ctx)+1):
            d=self.rows[self.ctx[-i:]]
            if y in d:
                prev,b,a,c,n=d[y]
                lag=self.t-prev
                decay=2.**(-lag/256)
                a=1-(1-a)*2.**(-lag/32)
                d[y]=(self.t,b*decay+a,.5*a,c*decay+1,n+1)
            else:
                d[y]=(self.t,1.,.5,1.,1)
        self.ctx=(self.ctx+bytes([y]))[-6:]
    def issue(self):
        # Read all live values before the next byte is available.
        for i in range(len(self.ctx),1,-1):
            d=self.rows.get(self.ctx[-i:])
            if not d:continue
            mass={}
            total=[0.,0.,0.]
            g=2.**(i-6)
            for v,(prev,b,_,c,n) in d.items():
                scale=g*(2.**((prev-self.t)/256))
                val=(scale*b,scale*c,g*n)
                mass[v]=val
                for j,x in enumerate(val):total[j]+=x
            return self.ctx,mass,tuple(1+x for x in total)
        return self.ctx,{},(1.,1.,1.)


def score(tab,issued,y):
    ctx,mass,den=issued
    p=static(tab,ctx,y)
    m=mass.get(y,(0.,0.,0.))
    prob=(p,)+tuple((p+x)/d for x,d in zip(m,den))
    need(min(prob)>0 and max(prob)<=1.,'probabilities')
    return [-math.log(x) for x in prob]


def chunk(table,sequence,prefix=b''):
    agent=Reader(table)
    for x in prefix:agent.feed(x)
    series=[]
    for j in range(len(sequence)-1):
        agent.feed(sequence[j])
        predicted=agent.issue()
        series.append(score(table,predicted,sequence[j+1]))
    return np.array(series,dtype=np.float64)


def windows(book):
    seq=[(sha256(f'2961:{idx}:{j}'.encode()).digest(),idx,j,text[j:j+385])
        for idx,text in enumerate(book,1) for j in range(0,len(text)-384,385)]
    need(len(seq)==445,'candidates')
    return sorted(seq)[:128]


def book_score(tab,chapters):
    rows=[]
    for i,text in enumerate(chapters,1):
        blocks=[]
        bigram=0.
        for j in range(0,len(text)-1,256):
            blocks.append(chunk(tab,text[j:j+257]))
        for v,y in zip(text,text[1:]):
            d,n,_=tab.get(bytes([v]),({},0,0))
            bigram-=math.log((d.get(y,0)+.1)/(n+25.6))
        losses=np.vstack(blocks)
        need(len(losses)==len(text)-1,'targets')
        rows.append(dict(chapter=i,n=len(losses),chunks=len(blocks),bigram=bigram/len(losses),
                         **dict(zip(NAMES,losses.mean(0)))))
    n=sum(v['n'] for v in rows)
    need(n==173278 and sum(v['chunks'] for v in rows)==682,'book')
    summary={k:math.fsum(v[k]*v['n'] for v in rows)/n for k in ('bigram',*NAMES)}
    need(abs(summary['bigram']-2.337201612329482)<1e-12,'reference')
    return rows,dict(n=n,**summary)

def assess(table,segments,out):
    rows=[]
    for i,(_,ch,off,span) in enumerate(segments):
        variants=[span[:64],segments[i-1][-1][:64],b'']
        vals=np.stack([chunk(table,span[64:],pre) for pre in variants])
        need(vals.shape==(3,320,4),'shape')
        need(np.array_equal(vals[0,5:,0],vals[1,5:,0]) and
             np.array_equal(vals[0,5:,0],vals[2,5:,0]),'static leaky')
        for lag in LAGS:
            for j,name in enumerate(NAMES):
                c,w,a=vals[:,lag:lag+64,j].mean(1)
                rows.append([i,ch,off,lag,j,c,w,a])
    data=np.array(rows)
    files={}
    summary={}
    for j,name in enumerate(NAMES):
        part=data[data[:,4]==j]
        fn=out/(name+'.csv')
        np.savetxt(fn,part,fmt=['%d']*5+['%.17g']*3,delimiter=',',comments='',
                   header='i,chapter,offset,lag,arm,correct,wrong,absent')
        files[fn.name]=sha256(fn.read_bytes()).hexdigest()
        by_lag={}
        for lag in LAGS:
            sel=part[part[:,3]==lag,5:]
            c,w,a=sel.T
            by_lag[str(lag)]=dict(n=len(c),mean=c.mean(),wrong=(w-c).mean(),absent=(a-c).mean(),
                         wins_wrong=int((w>c).sum()),wins_absent=int((a>c).sum()))
        summary[name]=by_lag
    return summary,files


def run(folder,out):
    out.mkdir(exist_ok=False)
    start=time.monotonic()
    ref=source(folder,11)[:8]
    table=reference(ref)
    build=time.monotonic()-start
    confirmation=source(folder,12)
    cases=windows(confirmation)
    need(not any(span in text for _,_,_,span in cases for text in ref),'exact window overlap')
    need(not any(cases[i-1][-1][:64]==cases[i][-1][:64] for i in range(len(cases))),'paired prefix')
    chapter,book=book_score(table,confirmation)
    whole=time.monotonic()-start-build
    prefix,files=assess(table,cases,out)
    arms=('static','single','count')
    upstream=bool(book['event']<=2.3939009969+.01 and all(prefix['event'][str(t)][k]>0
                      for k in ('wrong','absent') for t in (128,256)))
    beats={k:dict(book=bool(book['event']<book[k]),
                  long=all(prefix['event'][str(t)]['mean']<prefix[k][str(t)]['mean'] for t in (128,256)))
           for k in arms}
    passed=upstream and all(x['book'] and x['long'] for x in beats.values())
    data=dict(reference_keys=len(table),sparse_reference_entries=sum(len(v[0]) for v in table.values()),
             book=book,chapters=chapter,arms=list(NAMES),prefix=prefix,files=files,
             upstream=upstream,beats=beats,passed=passed,build_seconds=build,book_seconds=whole,
             total_seconds=time.monotonic()-start,rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    (out/'RESULT.json').write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:data[k] for k in ['book','upstream','beats','passed','total_seconds']}))
    print(json.dumps(prefix['event']))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('out',type=Path)
    run(**vars(p.parse_args()))
