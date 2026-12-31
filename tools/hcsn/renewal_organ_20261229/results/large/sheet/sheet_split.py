"""Prospective verified-400 content split. Never extracts or opens golden sheets.
The original CC BY-SA 4.0 archive is supplied locally. No filesystem paths are taken from it.
"""
from __future__ import annotations
import hashlib,json,re,sys,tarfile,unicodedata,io,zipfile
from pathlib import Path,PurePosixPath
from collections import defaultdict,Counter
OWNER='RUCKBReasoning/SpreadsheetBench'
COMMIT='49b73a94775fb489063f60ca1865e3a650079a79'
BLOB='b6baaf0f23ef5adc1cd22078f4eeb3102b4a7c72'
SIZE=14958255
SHA='10ef893dd29cb13ab97143ea787e68cdc9574a13873ab9a54e50b31dc03fc949'
FILENAME='data/spreadsheetbench_verified_400.tar.gz'
PREFIX='spreadsheetbench_verified_400'
DOMAIN=b'hepta/verified400/content-cluster/v1\0'
def check(ok,msg):
    if not ok:raise ValueError(msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(o):return (json.dumps(o,sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n').encode('utf8')
def write(p,obj):
    z=canonical(obj)
    with p.open('xb')as f:f.write(z)
    return sha(z)
def archive(p):
    b=p.read_bytes()
    check(len(b)==SIZE and sha(b)==SHA,'archive')
    check(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==BLOB,'upstream')
    return tarfile.open(fileobj=io.BytesIO(b),mode='r:gz')
def folders(a):
    members=a.getmembers()
    valid=lambda m:not m.name.startswith('/')and '..'not in PurePosixPath(m.name).parts and (m.isfile()or m.isdir())
    check(len(members)==1603 and all(map(valid,members))and sum(v.size for v in members)==21973295,'directory')
    inputs={};references={}
    for m in members:
        if not m.isfile():continue
        p=PurePosixPath(m.name)
        if p.name.endswith('_init.xlsx')or p.name=='initial.xlsx':side=inputs
        elif p.name.endswith('golden.xlsx'):side=references
        else:continue
        check(str(p.parent)not in side,'ambiguous directory')
        side[str(p.parent)]=m
    check(set(inputs)==set(references)and len(inputs)==400,'incomplete pairing')
    return inputs,references
def read(a,m):
    check(m.isfile()and 0<m.size<=1048576,'size')
    raw=a.extractfile(m).read(m.size+1)
    check(len(raw)==m.size,'read')
    return raw
def bind(a):
    inputs,refs=folders(a)
    metadata=json.loads(read(a,a.getmember(PREFIX+'/dataset.json')))
    check(isinstance(metadata,list)and len(metadata)==400,'catalogue')
    names=defaultdict(set)
    for path in inputs:names[PurePosixPath(path).name].add(path)
    output=[];used=set()
    for i,row in enumerate(metadata):
        if not isinstance(row.get('instruction'),str):raise ValueError('instruction format')
        source=PurePosixPath(str(row['spreadsheet_path']).replace('\\','/'))
        # An exact name or the final component resolves references. Neither is a model feature or fold key.
        c=set()
        for t in (str(row['id']),source.name,source.parent.name):
            c.update(names.get(t,()))
        check(len(c)==1,'ambiguous record')
        path=c.pop()
        check(path not in used,'repeated directory')
        used.add(path)
        output.append((row,inputs[path],refs[path]))
    return output
def terms(s):
    s=unicodedata.normalize('NFKC',s).casefold()
    s=re.sub(r'(?<!\w)\$?[a-z]{1,3}\$?[0-9]+(?!\w)',' coordinate ',s)
    s=re.sub(r'[0-9]+(?:[.,][0-9]+)*',' number ',s)
    return tuple(re.findall(r'[^\W_]+',s,flags=re.UNICODE))
def signature(b):
    # Hash only workbook structure and literal worksheet byte slices. Never process URLs, formulas or code.
    fallback=sha(b)
    try:
        with zipfile.ZipFile(io.BytesIO(b))as z:
            infos=z.infolist()
            if len(infos)>4096 or sum(i.file_size for i in infos)>32000000:return fallback
            keep=[i for i in infos if re.fullmatch(r'xl/(worksheets/sheet\d+|sharedStrings)\.xml',i.filename)]
            if not keep:return fallback
            sig=sorted((i.filename,sha(z.read(i)))for i in keep)
            return sha(canonical(sig))
    except (zipfile.BadZipFile,RuntimeError,OSError,ValueError,KeyError):return fallback
def clusters(documents):
    # Documents are (instruction, exact input bytes). Original IDs, formatting type and target addresses are absent.
    features=[]
    for text,payload in documents:
        t=terms(text)
        triples=set(zip(t,t[1:],t[2:]))if len(t)>=8 else set()
        features.append((sha(canonical(t)),signature(payload),triples))
    labels=list(range(len(features)))
    def root(i):
        while labels[i]!=i:i=labels[i]
        return i
    for i,(a,b,c)in enumerate(features):
        for j,(d,e,f)in enumerate(features[:i]):
            if a==d or b==e or(c and f and 5*len(c&f)>=4*len(c|f)):
                labels[root(i)]=root(j)
    members=defaultdict(list)
    for i in range(len(features)):members[root(i)].append(i)
    result=[None]*len(features)
    for contained in members.values():
        key=sorted(set(features[i][0]for i in contained))
        tag=hashlib.sha256(DOMAIN+canonical(key)).digest()
        group='hold'if int.from_bytes(tag[:8],'big')%4==0 else'dev'
        for i in contained:result[i]=(group,tag.hex())
    return result
def perform(path):
    with archive(path)as a:
        data=bind(a)
        split=clusters([(row['instruction'],read(a,f))for row,f,_ in data])
    n=Counter(g for g,t in split)
    groups={k:Counter(t for g,t in split if g==k)for k in ('dev','hold')}
    check(n['dev']+n['hold']==400 and not(set(groups['dev'])&set(groups['hold'])),'partition')
    manifest=dict(source=dict(repository=OWNER,rev=COMMIT,git=BLOB,bytes=SIZE,sha256=SHA),split_sha=sha(canonical(split)),
                  implementation=sha(Path(__file__).read_bytes()),n=dict(n),
                  clusters={k:len(v)for k,v in groups.items()},
                  sizes={k:dict(Counter(v.values()))for k,v in groups.items()})
    return split,manifest
if __name__=='__main__':
    split,manifest=perform(Path(sys.argv[1]))
    print(canonical(manifest).decode(),end='')
