"""Rebuild the public task views from pinned upstream files. No corpus export."""
from pathlib import Path
from collections import defaultdict,Counter
import csv,hashlib,re,gzip,math,statistics,sys,time,json,subprocess
from sklearn.feature_extraction.text import TfidfVectorizer
import numpy as np
p=Path(__file__).resolve().parent
def key(s):return hashlib.sha256(s.encode()).hexdigest()
srcs=dict(wiki=('tjurczyk/WikiQA','8b2f16d8c51b67bbb9865311d101e2712d592dc1'),
          ins=('shuzi/insuranceQA','5c380dd086067adacc2fec3bfa920a78e57bdcf6'),
          cod=('github/CodeSearchNet','106e827405c968597da938f6b373d30183918869'),
          pocket=('The-Pocket/PocketFlow','f74d023f93607b8c3268133339a5e532a949898c'))
def fetch(d):
    for a,(repo,sha) in srcs.items():
        if not (d/a).exists():
            subprocess.run(['git','clone','--filter=blob:none','--no-checkout','https://github.com/'+repo+'.git',str(d/a)],check=True)
        def write(src,dst): (d/dst).write_bytes(subprocess.check_output(['git','-C',str(d/a),'show',sha+':'+src]))
        if a=='wiki':
            for part in ('train','test','dev'):write('WikiQA_data/WikiQA-'+part+'.tsv','wiki-'+part+'.tsv')
        elif a=='cod':write('resources/annotationStore.csv','ann.csv')
        elif a=='pocket':write('pocketflow/__init__.py','pocketflow.py')
        else:
            for row in (p/'data.sha256').read_text().splitlines():
                f=row.split()[1]
                if f.startswith(('Insurance','vocab')):write('V2/'+f,f)
def check(d):
    for row in (p/'data.sha256').read_text().splitlines():
        h,f=row.split();assert hashlib.sha256((d/f).read_bytes()).hexdigest()==h,f
def norm(s):return ' '.join(s.casefold().split())
def load(d,name,part='test',all_requests=False):
    docs={};tasks=[]
    if name=='wiki':
        g=defaultdict(list)
        for row in csv.DictReader((d/('wiki-'+part+'.tsv')).open(),delimiter='\t',quoting=csv.QUOTE_NONE):
            i=row['SentenceID'];v=norm(row['Sentence'])
            if i in docs:assert docs[i]==v
            docs[i]=v
            g[row['QuestionID'],norm(row['Question']),row['DocumentID']].append((i,int(row['Label'])))
        for (ref,q,group),items in g.items():tasks.append((ref,q,group,[i for i,y in items],{i for i,y in items if y}))
    elif name=='ins':
        terms=dict(x.rstrip('\n').split('\t',1)for x in (d/'vocabulary').open())
        def dec(s):return norm(' '.join(terms[i]for i in s.split()))
        for line in gzip.open(d/'InsuranceQA.label2answer.token.encoded.gz','rt'):
            i,v=line.rstrip('\n').split('\t');docs[i]=dec(v)
        for j,line in enumerate(gzip.open(d/('InsuranceQA.question.anslabel.token.100.pool.solr.'+part+'.encoded.gz'),'rt')):
            a,v,y,pool=line.strip().split('\t')
            tasks.append((str(j),dec(v),a,pool.split(),set(y.split())))
    else:
        assert name=='code' and part=='test'
        g=defaultdict(lambda:defaultdict(list))
        for row in csv.DictReader((d/'ann.csv').open()):
            i=row['GitHubUrl'];g[row['Language'],norm(row['Query'])][i].append(int(row['Relevance']))
            words=i.split('#')[0].split('/');path=' '.join(words[3:5]+words[7:])
            docs[i]=norm(re.sub('[^a-zA-Z0-9]+',' ',re.sub('([a-z])([A-Z])',r'\1 \2',path)))
        for (lang,q),pool in g.items():tasks.append((lang+q,q,q,list(pool),{i for i,v in pool.items() if statistics.mean(v)>=2}))
    stat=Counter(raw=len(tasks),docs=len(docs));valid=[]
    for ref,q,group,pool,truth in tasks:
        ids=sorted(set(pool),key=key);stat['duplicate_slots']+=len(pool)-len(ids)
        if not (set(ids)&truth):
            stat['no_positive']+=1
            if not all_requests:continue
        if name=='code' and len(ids)<2:stat['too_short']+=1;continue
        valid.append((key(q+'|'+ref),q,group,ids,truth))
    stat['scored']=len(valid)
    return docs,sorted(valid),dict(stat)
class Tool:
    def __init__(self,docs):
        self.idx={k:i for i,k in enumerate(sorted(docs,key=key))}
        corpus=[docs[k]for k in self.idx]
        self.vec=TfidfVectorizer(sublinear_tf=True,token_pattern=r'(?u)\b\w+\b')
        self.char=TfidfVectorizer(sublinear_tf=True,analyzer='char_wb',ngram_range=(3,4))
        self.m=self.vec.fit_transform(corpus);self.c=self.char.fit_transform(corpus)
        self.tok=self.vec.build_analyzer();df=Counter();self.tf=[];self.phr=[];self.L=[]
        for s in corpus:
            q=self.tok(s);self.L.append(len(q));self.tf.append(Counter(q));df.update(set(q));self.phr.append(set(zip(q,q[1:])))
        self.avg=statistics.mean(self.L)
        self.idf={k:math.log((len(corpus)+1)/(n+.5))for k,n in df.items()}
        self.calls=0
    def cheap(self,q,pool):
        ids=[self.idx[x]for x in pool]
        sim=(self.m[ids]@self.vec.transform([q]).T).toarray().ravel()
        top=np.argsort(-sim,kind='stable')[:32];docs=[ids[j]for j in top]
        tok=self.tok(q);u=sorted(set(tok));a,b,c=list(sim[top[:3]])+[0.]*(3-min(3,len(top)))
        return (round((a-b)*1e6),float(a),float(b-c),len(tok),len(u),sum(x in self.idf for x in u),self.L[docs[0]]),docs
    def rerank(self,q,docs):
        self.calls+=1
        tokens=self.tok(q);terms=sorted(set(tokens));pairs=sorted(set(zip(tokens,tokens[1:])))
        chars=(self.c[docs]@self.char.transform([q]).T).toarray().ravel()
        values=[]
        for i,j in enumerate(docs):
            K=1.2*(.25+.75*self.L[j]/self.avg)
            tf=self.tf[j];idf=self.idf
            t=sum(idf[x]*2.2*tf[x]/(tf[x]+K)for x in terms if x in tf)
            h=sum(min(idf[a],idf[b])for a,b in pairs if (a,b)in self.phr[j])
            values.append(round(t*1e6)+2*round(h*1e6)+7*round(chars[i]*10*1e6))
        return docs[int(np.argmax(values))]
def run(d,name,part):
    docs,tasks,stats=load(d,name,part);t=Tool(docs);out=[];groups={};print(name,stats,flush=True)
    for hid,q,group,pool,correct in tasks:
        x,top=t.cheap(q,pool);paid=t.rerank(q,top);truth={t.idx[a]for a in correct}
        out.append([groups.setdefault(group,len(groups)),*x,int(top[0]in truth),int(paid in truth),int(paid!=top[0])])
    with (p/(name+part+'.csv')).open('w')as f:
        w=csv.writer(f,lineterminator='\n');w.writerow("group gap highest second length distinct known len1 cheap paid changed".split());w.writerows(out)
    (p/(name+part+'.json')).write_text(json.dumps(stats,sort_keys=True))
if __name__=='__main__':
    d=Path(sys.argv[1]).resolve()
    if sys.argv[2]=='fetch':fetch(d);check(d)
    else:
        check(d)
        for name in sys.argv[3:]:run(d,name,sys.argv[2])
