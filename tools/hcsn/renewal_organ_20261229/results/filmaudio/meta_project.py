"""Trusted public-data preparation only. Do not call this in the predictor.
All source paths, question and answer strings and mappings stay on the owner side.
Only the three explicitly named projections are permitted on the other side."""
from pathlib import Path
from hashlib import sha256
import os,sys,json,re
TRAIN=(96106,118980,114196)
DEV=(9992,14872,14274)
TEST=(9947,14872,14274)
TOTAL=2*sum(TEST)
def need(x):
    if not x:raise ValueError('projection or receipt mismatch')
def identity(b):
    return sha256(b).hexdigest()
def encode(o):
    return (json.dumps(o,ensure_ascii=False,separators=(',',':'),sort_keys=True)+'\n').encode()
def commit(seed):
    need(type(seed)==bytes and len(seed)==32)
    return identity(b'MetaQA-ordering-commitment-v1\0'+seed)
def order(seed):
    indexed=[]
    for h,n in enumerate(TEST,1):
        for style in ('vanilla','ntm'):
            for j in range(n):
                rank=sha256(b'MetaQA-source-order-v1\0'+seed+f'{h}:{style}:{j}'.encode('ascii')).digest()
                indexed.append((rank,h,style,j))
    indexed.sort()
    need(len(indexed)==TOTAL and len({z[0]for z in indexed})==TOTAL)
    return [(h,s,j)for _,h,s,j in indexed]
def verified(base,path,pins):
    p=base/path
    need(p.is_file()and not p.is_symlink())
    b=p.read_bytes()
    need((len(b),identity(b))==tuple(pins[path]))
    return b
def lines(raw,n):
    # Keep every UTF-8 question byte except terminal CR/LF and the answer field.
    a=raw.decode('utf-8').split('\n')
    if a[-1]=='':a.pop()
    need(len(a)==n)
    for row in a:
        row=row.removesuffix('\r')
        need(row.count('\t')==1)
        yield row
def qpart(row):
    s=row.partition('\t')[0]
    need(s and '\n'not in s and '\r'not in s)
    return s
def build(base,dest,pins,seed):
    # Training inputs and the graph are processed separately from all test
    # records. Nothing derived from test values can affect the template list.
    need(not dest.exists())
    kb=verified(base,'kb.txt',pins)
    common=set()
    for h,n in enumerate(TRAIN,1):
        raw=verified(base,f'{h}-hop/vanilla/qa_train.txt',pins)
        for row in lines(raw,n):
            s=qpart(row)
            left,sep,rest=s.partition('[')
            entity,close,right=rest.rpartition(']')
            need(sep and close and entity and '['not in right and ']'not in left)
            template=left+'[]'+right
            need(template.count('[')==template.count(']')==1 and '\t'not in template)
            common.add(template)
    templates=('\n'.join(sorted(common))+'\n').encode('utf-8')
    banks={}
    for h,n in enumerate(TEST,1):
        for style in ('vanilla','ntm'):
            raw=verified(base,f'{h}-hop/{style}/qa_test.txt',pins)
            banks[h,style]=[qpart(row)for row in lines(raw,n)]
    data=b''.join(encode(banks[h,s][j])for h,s,j in order(seed))
    need(data.count(b'\n')==TOTAL and b'\t'not in data)
    files={'kb.txt':kb,'vanilla_train_templates.txt':templates,'blind_questions.jsonl':data}
    dest.mkdir(mode=0o700)
    receipt={}
    for name,b in files.items():
        with(dest/name).open('xb')as f:
            f.write(b);f.flush();os.fsync(f.fileno())
        need((dest/name).read_bytes()==b)
        receipt[name]=[len(b),identity(b)]
    return dict(order_commitment=commit(seed),files=receipt,protocol=identity(Path(__file__).read_bytes()))
if __name__=='__main__':
    os.umask(0o077)
    if len(sys.argv)!=5:raise SystemExit('Usage: meta_project.py SOURCE PINS PRIVATE_ORDER_FILE FRESH_OUTPUT')
    source,pins,order_file,output=map(Path,sys.argv[1:])
    print(json.dumps(build(source,output,json.loads(pins.read_bytes()),order_file.read_bytes()),sort_keys=True))
