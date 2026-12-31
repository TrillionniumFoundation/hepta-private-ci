"""Single-database read-only sessions and an explicit held-out projection."""
from pathlib import Path
import hashlib,json,re,sqlite3,zipfile,math
from functools import lru_cache
from collections import Counter
from sheet_split import check,canonical,sha
from r4q_fetch import validate,SHA
from r3q_spider_io import Source as Previous,SPLITS,PRIMARY,identifier,fingerprint,prior_questions
from rq_slots import words
ROOT='spider_data/'
MAX_DB=512*1024*1024
def schema_id(s):
    rows=[]
    for i,name in enumerate(s['table_names_original']):
        cols=sorted(words(col)for t,col in s['column_names_original']if t==i)
        rows.append([words(name),cols])
    return sha(canonical(sorted(rows)))
class Archive:
    def __init__(self,path,split):
        check(split in ('held','transfer'),'partition')
        self.group='test_database'if split=='held'else'database'
        self.samples='test.json'if split=='held'else'train_spider.json'
        self.meta=validate(path)
        self.zip=zipfile.ZipFile(path)
        self.schema={v['db_id']:v for v in self.meta_json('test_tables.json'if split=='held'else'tables.json')}
    def meta_json(self,name):
        it=self.zip.getinfo(ROOT+name)
        check(0<it.file_size<64000000,'json member')
        return json.loads(self.zip.read(it))
    def sqlite(self,k):
        check(k in self.schema and '/'not in k and '..'not in k,'database')
        it=self.zip.getinfo(ROOT+self.group+'/'+k+'/'+k+'.sqlite')
        check(0<it.file_size<MAX_DB,'database size')
        return self.zip.read(it)
    def project(self):
        # Do not return any SQL annotations from this interface.
        return [(r['db_id'],r['question'])for r in self.meta_json(self.samples)]
    def labels(self):
        return self.meta_json(self.samples)
    def close(self):self.zip.close()
class Old:
    def __init__(self,folder):
        self.source=Previous(folder);self.schema=self.source.schema
    def sqlite(self,k):return self.source.member('Spider-dev/databases/'+k+'/'+k+'.sqlite')
    def project(self):return self.source.project(PRIMARY)
    def labels(self):return self.source.rows(PRIMARY)
    def close(self):self.source.close()
def opened(a):return Archive(a.archive,a.split)if a.split!='dev'else Old(a.corpus)
def roster(a,source):
    q=source.project()
    old=Previous(a.corpus)
    known=set();schemas=set();keys=set()
    if a.split!='dev':
        if a.split=='held':
            sibling=source.meta_json('train_spider.json')
            known.update(fingerprint(r['question'])for r in sibling)
            keys.update(r['db_id']for r in sibling)
            check(len(sibling)==7000,'split length')
            schemas.update(schema_id(source.schema[k])for k in keys)
            del sibling
        known.update(prior_questions(a.data))
        for name in SPLITS:known.update(fingerprint(s)for k,s in old.project(name))
        schemas.update(schema_id(x)for x in old.schema.values());keys.update(old.schema)
    old.close()
    hits={k:k in keys or schema_id(source.schema[k])in schemas for k in set(k for k,s in q)}
    seen=set();keep=[];count=Counter()
    for k,text in q:
        h=fingerprint(text)
        ok=h not in known and not hits[k]
        keep.append(ok)
        count.update(n=1,database_overlap=hits[k],question_overlap=h in known,kept=ok,repeated=h in seen)
        seen.add(h)
    count.update(databases=len(hits),retained_databases=len(set(k for (k,text),ok in zip(q,keep)if ok)))
    check(q and len(q)==len(keep)and count['kept']>0,'membership')
    check((len(q),count['databases'])=={'dev':(1034,20),'held':(2147,40),'transfer':(7000,140)}[a.split],'counts')
    return q,keep,dict(counts=count,projection=sha(canonical(q)),kept=sha(canonical(keep)),schema=sha(canonical(source.schema)))
class Database:
    def __init__(self,source,k):
        self.k=k;self.info=s=source.schema[k]
        self.schema={k:s}
        self.ids={i:[j for j,(t,n)in enumerate(s['column_names_original'])if t==i]for i in range(len(s['table_names']))}
        check(len(s['column_names'])==len(s['column_names_original'])==len(s['column_types']),'schema length')
        self.conn=db=sqlite3.connect(':memory:')
        body=source.sqlite(k)
        db.deserialize(body)
        self.sha=sha(body)
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA query_only=ON')
        db.execute('PRAGMA temp_store=MEMORY')
        db.text_factory=lambda b:b.decode('utf-8','replace')
        names={name.casefold()for name,sql in db.execute("SELECT name,sql FROM sqlite_schema WHERE type='table'")
               if sql and re.match(r'^\s*create\s+table\b',sql,re.I)}
        self.usable={i for i,t in enumerate(s['table_names_original'])if t.casefold()in names and self.ids[i]}
        for i in sorted(self.usable):
            original=s['table_names_original'][i]
            actual={v[0].casefold()for v in db.execute('SELECT name FROM pragma_table_info(?)',[original])}
            required={s['column_names_original'][j][1].casefold()for j in self.ids[i]}
            if not required<=actual:self.usable.remove(i)
        self.read=lru_cache(None)(self._read)
    def db(self,k):
        check(k==self.k,'key');return self.conn
    def close(self):
        self.read.cache_clear();self.conn.close()
    def columns(self,k,i):
        check(k==self.k,'key');return self.ids[i]
    def tn(self,i):
        check(i in self.usable,'unavailable table')
        return identifier(self.info['table_names_original'][i])
    def cn(self,j):
        check(type(j)is int and 0<j<len(self.info['column_names_original']),'column')
        return identifier(self.info['column_names_original'][j][1])
    def _read(self,k,i):
        s=self.info;ids=self.columns(k,i)
        if i in self.usable:
            sql='SELECT '+','.join(self.cn(j)for j in ids)+' FROM '+self.tn(i)+' LIMIT 5001'
            rows=self.conn.execute(sql).fetchall()
        else:rows=[]
        large=len(rows)>5000
        headers=[s['column_names'][j][1]for j in ids]
        ty=['real'if s['column_types'][j]=='number'else'text'for j in ids]
        view=dict(header=headers,types=ty,rows=[]if large else [[x if type(x)in (int,str)or type(x)is float and math.isfinite(x)else '' for x in row]for row in rows])
        return view,ids,len(rows),large
