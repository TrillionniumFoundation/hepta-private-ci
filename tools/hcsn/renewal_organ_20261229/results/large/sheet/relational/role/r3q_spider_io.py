"""Dr.Spider public dev and nine NLQ perturbations, local projection only."""
import json,sqlite3,hashlib,gzip
from pathlib import Path
from collections import Counter
from sheet_split import check,sha,canonical
from r3q_spider_fetch import SOURCE,DIGEST,SIZE
from rq_slots import words
BASE='Spider-dev/'
PRIMARY='Spider-dev'
CATEGORIES=tuple('NLQ_'+v for v in ('column_attribute','column_carrier','column_synonym','column_value',
                     'keyword_carrier','keyword_synonym','multitype','others','value_synonym'))
SPLITS=[PRIMARY]+[c+'/'+s for c in CATEGORIES for s in ('pre','post')]
def identifier(s):
    check(type(s)is str and len(s)<=256 and '\0'not in s,'name')
    return '"'+s.replace('"','""')+'"'
class Source:
    def __init__(self,folder):
        self.folder=Path(folder)
        self.manifest=json.loads((self.folder/'manifest.json').read_bytes())
        m=self.manifest
        check(m['source']==SOURCE and m['bytes']==SIZE and m['sha256']==DIGEST,'manifest')
        self.schema={x['db_id']:x for x in json.loads(self.member(BASE+'tables.json'))}
        check(len(self.schema)==20,'db count')
        self.connections={}
    def member(self,name):
        key,n=self.manifest['members'][name]
        check(len(key)==64 and all(c in '0123456789abcdef'for c in key)and n<67108864,'member')
        raw=gzip.decompress((self.folder/(key+'.gz')).read_bytes())
        check(len(raw)==n and sha(raw)==key,'bytes')
        return raw
    def rows(self,split):
        check(split in SPLITS,'split')
        name=BASE+'questions.json'if split==PRIMARY else split.split('/')[0]+'/questions_'+split.split('/')[1]+'_perturbation.json'
        return json.loads(self.member(name))
    def project(self,split):
        return [(x['db_id'],x['question'])for x in self.rows(split)]
    def db(self,k):
        if k not in self.connections:
            name=BASE+'databases/'+k+'/'+k+'.sqlite'
            b=self.member(name)
            db=sqlite3.connect(':memory:')
            db.deserialize(b)
            db.execute('PRAGMA trusted_schema=OFF')
            db.execute('PRAGMA query_only=ON')
            tables={name.casefold()for name,sql in db.execute("SELECT name,sql FROM sqlite_master WHERE type='table'")
                    if sql and sql.lstrip().casefold().startswith('create table')}
            check(all(t.casefold()in tables for t in self.schema[k]['table_names_original']),'base tables')
            self.connections[k]=db
        return self.connections[k]
    def close(self):
        for db in self.connections.values():db.close()
    def columns(self,k,i):
        s=self.schema[k]
        return [j for j,(t,n)in enumerate(s['column_names_original'])if t==i]
    def read(self,k,i):
        s=self.schema[k];table=s['table_names_original'][i]
        ids=self.columns(k,i)
        columns=[s['column_names_original'][j][1]for j in ids]
        types=['real'if s['column_types'][j]=='number'else'text' for j in ids]
        sql='SELECT '+','.join(map(identifier,columns))+' FROM '+identifier(table)
        rows=self.db(k).execute(sql).fetchall()
        # Full schemas are retained. Use schema-only lexical grounding for oversize tables.
        large=len(rows)>5000
        view=dict(header=[s['column_names'][j][1]for j in ids],types=types,
                  rows=[]if large else [[x if type(x)in (int,float,str)else '' for x in row]for row in rows])
        return view,ids,len(rows),large

def fingerprint(q):
    return sha(canonical(words(q)))
def prior_questions(folder):
    from r2q_frame import project
    keys=set()
    for split in ('dev','train'):
        t,qs,_=project(folder,split)
        keys.update(fingerprint(q)for k,q in qs)
        del t
    return keys
