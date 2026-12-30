"""Read only the specified question/table members. Hash-only overlap analysis."""
from probes import ROOT,fold,digest,need,sha256,sys,json,exact_set
from fractions import Fraction
import io,tarfile

sys.path.insert(0,str(ROOT.parent/'table_reason'))
import audit as prior
wtq=prior.original
SQLPIN='755c728ab188e364575705c8641f3fafd86fb089cb8b08e8c03f01832aae0881'
SPLIT='training'


def shape(header,rows):
    h=list(map(fold,header))
    def coerce(x):
        t=next(iter(exact_set([x])))
        return 'n'+str(t) if isinstance(t,Fraction) else 's'+t
    text=digest([h,sorted([list(map(fold,row)) for row in rows])])
    numeric=digest([h,sorted([list(map(coerce,row)) for row in rows])])
    return text,numeric


class Bank:
    def __init__(self,prompts,tables):
        self.path=set(tables)
        self.index={name:shape(h,rows) for name,(issue,h,rows) in tables.items()}
        self.text={x[0] for x in self.index.values()}
        self.numeric={x[1] for x in self.index.values()}
        self.keys=[(digest(fold(q)),k) for q,k in prompts]
        self.questions={w for w,k in self.keys}
        self.pairs={(w,self.index[k][1]) for w,k in self.keys}

    def sql_overlap(self,sql):
        t=sum(t in sql.text for t,n in self.index.values())
        v=sum(n in sql.numeric for t,n in self.index.values())
        return dict(n=len(self.keys),tables=len(self.path),unique_wording_overlap=len(self.questions&sql.questions),
                    question_occurrences=sum(w in sql.questions for w,k in self.keys),
                    text_tables=t,numeric_tables=v,
                    on_numeric_tables=sum(self.index[k][1] in sql.numeric for w,k in self.keys),
                    pair_occurrences=sum((w,self.index[k][1]) in sql.pairs for w,k in self.keys))

    def partition(self,others):
        new_words=[]
        new_tables=[]
        seen=set()
        for i,(w,k) in enumerate(self.keys):
            t,num=self.index[k]
            if w not in seen and all(w not in prior.questions for prior in others):
                new_words.append(i)
            seen.add(w)
            if all(k not in prior.path and t not in prior.text and num not in prior.numeric for prior in others):
                new_tables.append(i)
        return dict(all=list(range(len(self.keys))),novel_question=new_words,cross_table=new_tables,
                    both=sorted(set(new_words)&set(new_tables)))


def sql_bank():
    raw=(ROOT.parent.parent/'data/wikisql_cffb42.tar.bz2').read_bytes()
    need(sha256(raw).hexdigest()==SQLPIN)
    dims={'data/train.jsonl':10511763,'data/train.tables.jsonl':33179166}
    files={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:bz2') as ar:
        for p in ar:
            if p.name in dims:
                need(p.isfile() and p.size==dims[p.name] and p.name not in files)
                files[p.name]=ar.extractfile(p).read().splitlines()
    tables={}
    for line in files['data/train.tables.jsonl']:
        row=json.loads(line)
        key='sql/'+row['id']
        need(key not in tables)
        tables[key]=(None,row['header'],row['rows'])
    prompts=[]
    for line in files['data/train.jsonl']:
        obj=json.loads(line)
        prompts.append((obj['question'],'sql/'+obj['table_id']))
    need(len(prompts)==56355)
    return Bank(prompts,tables)


def old(want):
    # Reuse the two prior frozen WTQ loaders, without ever invoking their label readers.
    rows,grids,info,sealed=want
    return Bank(rows,grids)


def read():
    sql=sql_bank()
    raw=wtq.SOURCE.read_bytes()
    need(sha256(raw).hexdigest()==wtq.PIN)
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as ar:
        diagnostic=old(prior.data(ar,False))
        confirm=old(prior.data(ar,True))
        def fetch(name):
            m=ar.getmember(wtq.ROOT+name)
            need(m.isfile() and 0<m.size<=16000000)
            z=ar.extractfile(m).read()
            need(len(z)==m.size)
            return z
        buf=fetch('data/'+SPLIT+'.tsv')
        need(len(buf)==1327249)
        lines=buf.decode('utf-8-sig').split('\n')
        header=lines[0].rstrip('\r').split('\t')
        i,j,k,l=[header.index(n) for n in ('id','utterance','context','targetValue')]
        records=[s.rstrip('\r').split('\t') for s in lines[1:] if s.rstrip('\r')]
        need(len(records)==14152 and len({x[i] for x in records})==14152)
        prompts=[]
        for fields in records:
            q=wtq.unescape(fields[j])
            name=wtq.unescape(fields[k])
            if name.endswith('.csv'):name=name[:-4]+'.tsv'
            prompts.append((q,name))
        tables={}
        fingerprints={}
        for name in sorted(set(p[1] for p in prompts)):
            need(prior.re.fullmatch(r'csv/\d+-csv/\d+\.tsv',name))
            contents=fetch(name)
            fingerprints[name]=sha256(contents).hexdigest()
            data=[list(map(wtq.unescape,z.rstrip('\r').split('\t'))) for z in contents.decode('utf-8-sig').split('\n')]
            if data[-1]==['']:data.pop()
            issue=None
            if len(data)<2:issue='empty'
            elif len(data)>100001 or len(data[0])>128 or any(len(t)>4096 for t in data[0]):issue='oversize'
            elif any(len(r)!=len(data[0]) for r in data):issue='shape'
            tables[name]=(issue,data[0],data[1:])
    fresh=Bank(prompts,tables)
    splits=fresh.partition([diagnostic,confirm,sql])
    stats=dict(sql_source=SQLPIN,wtq_source=wtq.PIN,sql_n=len(sql.keys),sql_tables=len(sql.path),
               question_digest=sha256(buf).hexdigest(),table_digest=digest(fingerprints),
               against_sql={key:v.sql_overlap(sql) for key,v in [
                     ('diagnostic',diagnostic),('confirm',confirm),('training',fresh)]},
               distinct_tables={key:len({prompts[i][1] for i in ids}) for key,ids in splits.items()},
               split_digest=digest(splits))
    def targets():
        return [exact_set([wtq.unescape(x) for x in z[l].split('|')]) for z in records]
    return prompts,tables,splits,stats,targets
