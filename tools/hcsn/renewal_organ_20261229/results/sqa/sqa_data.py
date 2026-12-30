"""Read a named SQA 1.0 partition. Keep public text, per-item predictions and keys local."""
from collections import Counter
from pathlib import Path
import argparse,ast,csv,hashlib,io,json,re,zipfile
NAME={'train':'random-split-1-train.tsv','dev':'random-split-1-dev.tsv','test':'test.tsv'}
COUNT={'train':12276,'dev':2265,'test':3012}
ZIP='791a07ef90d6e736c186b25009d3c10cb38624b879bb668033445a3ab8892f64'
def require(c,msg):
    if not c:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def line(v):return (json.dumps(v,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n').encode()
def array(s):
    x=ast.literal_eval(s)
    require(type(x)is list and all(type(t)is str for t in x),'string array')
    return x
def xy(t):
    m=re.fullmatch(r'\((\d+),\s*(\d+)\)',t)
    require(m,'coordinate')
    return tuple(map(int,m.groups()))
def validate(a,folder):
    b=Path(a).read_bytes()
    require(len(b)==4796932 and sha(b)==ZIP,'archive')
    z=zipfile.ZipFile(io.BytesIO(b))
    prefix='SQA Release 1.0/'
    require(len(z.namelist())==len(set(z.namelist())),'duplicate member')
    t=z.read(prefix+NAME[folder])
    def stream(b):return io.StringIO(b.decode('utf-8-sig'),newline='')
    tables={};groups={};counts=Counter();ids={};raw={};dims=Counter()
    for r in csv.DictReader(stream(t),delimiter='\t'):
        u=r['table_file']
        require(re.fullmatch(r'table_csv/\d+_\d+\.csv',u),'filename')
        if u not in tables:
            f=z.read(prefix+u)
            table=list(csv.reader(stream(f)))
            require(len(table)>1 and len(table[0]) and all(len(row)==len(table[0])for row in table),'rectangle')
            tables[u]=table;raw[u]=sha(f)
        table=tables[u]
        i=(r['id'],r['annotator']);p=int(r['position']);question=r['question']
        require(ids.setdefault(i,u)==u,'table drift')
        q=groups.setdefault(i,{})
        require(p>=0 and p not in q,'position')
        ans=list(map(xy,array(r['answer_coordinates'])))
        require(all(x<len(table)-1 and y<len(table[0])for x,y in ans),'out of bounds')
        txt=array(r['answer_text'])
        unique=sorted(set(ans));cols=set(y for x,y in unique)
        counts.update(turns=1,duplicates=len(ans)-len(unique),empty=int(not ans),multicolumn=int(len(cols)>1),
                      text_mismatch=int(Counter(txt)!=Counter(table[x+1][y]for x,y in ans)),
                      full_column=int(len(cols)==1 and len(unique)==len(table)-1),
                      single=int(len(unique)==1))
        dims[p]+=1
        q[p]=(question,unique)
    require(counts['turns']==COUNT[folder],'count changed')
    for g in groups.values():require(sorted(g)==list(range(len(g))),'noncontiguous')
    content={u:sha(line(t))for u,t in tables.items()}
    # Only the table and one question at each step enter inference.
    def sequences():
        for i,g in groups.items():
            yield tables[ids[i]],[g[j][0]for j in range(len(g))],[g[j][1]for j in range(len(g))]
    stats=dict(archive=ZIP,split=folder,questions=sha(t),files=sha(line(sorted(raw.items()))),
               tables=len(tables),unique_tables=len(set(content.values())),sessions=len(groups),positions=dict(dims),
               max_rows=max(len(t)-1 for t in tables.values()),max_cols=max(len(t[0])for t in tables.values()),**counts)
    return stats,sequences
def prepare(archive,split,out):
    d=Path(out);d.mkdir(exist_ok=False,mode=0o700)
    s,f=validate(archive,split)
    with (d/'input.jsonl').open('xb')as obs,(d/'key.jsonl').open('xb')as gold:
        for t,q,y in f():
            obs.write(line([t,q]))
            gold.write(line(y))
    for k in ['input','key']:s[k]=sha((d/(k+'.jsonl')).read_bytes())
    (d/'audit.json').write_bytes(line(s))
    return s
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('archive');p.add_argument('split',choices=NAME);p.add_argument('output')
    a=p.parse_args();print(json.dumps(prepare(a.archive,a.split,a.output),sort_keys=True))
