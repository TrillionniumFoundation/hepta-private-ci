"""Local, revision-bound suffix edits for one fixed HCSN table.

Use dedicated private directories and retain the latest returned pin independently.
Methods never return Head or load numerical weights from a superseded revision.
"""
from pathlib import Path
from contextlib import contextmanager
import sys
import os
import tempfile
import fcntl
import json
import argparse

HERE=Path(__file__).resolve().parent
PRED=HERE.parent/'causal_lex_precision_20261229'
LEX=HERE.parent/'causal_lexical_20261229'
EXACT=HERE.parent/'causal_lex_exact_20261229'
sys.path.insert(0,str(PRED))
import predict as model
from runtime import Head,sha,check,load_table,LIMIT,SIZES,GAIN,Q
import exact


def canonical(d):
    return (json.dumps(d,sort_keys=True,ensure_ascii=True,separators=(',',':'))+'\n').encode()


def sync_folder(d):
    fd=os.open(d,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def publish(path,data):
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix='.new-')
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
        sync_folder(path.parent)
    finally:
        Path(tmp).unlink(missing_ok=True)


def profile(size):
    check(size in SIZES,'size')
    table=json.loads((LEX/'TABLES.json').read_bytes())['profiles'][size]
    check(table['size']==size,'profile')
    files=[HERE/'session.py',LEX/'vocabulary.py',LEX/'runtime.py',EXACT/'exact.py',EXACT/'exact.hepta',
           PRED/'predict.py',HERE.parent/'causal_bytes_20261229'/'english.py']
    return dict(size=size,table=table['sha256'],rows=table['rows'],physical=table['identity'],
                unit=Q,gains=list(GAIN),limit=LIMIT,files={p.name:sha(p.read_bytes()) for p in files})


def ids(entries):
    check(type(entries) in (list,tuple),'support sequence')
    keys=[]
    for pair in entries:
        check(type(pair) in (list,tuple) and len(pair)==2 and type(pair[0]) is int and
              0<pair[0]<2**63,'support id')
        keys.append(pair[0])
    check(keys==sorted(set(keys)),'duplicate or disordered support')
    check(len(keys)<=LIMIT,'support count')
    return keys


def source(v):
    if isinstance(v,Path):
        with v.open('rb') as f:
            v=f.read(LIMIT+2)
    check(type(v) is bytes and 2<=len(v)<=LIMIT+1,'support length')
    return v


def read_weight(path):
    with path.open('rb') as f:
        return f.read(17+55*LIMIT)


class Store:
    """The independent control directory is the live authority. One store per pair."""
    def __init__(self,storage,control,tables,size):
        self.storage=Path(storage).resolve()
        self.control=Path(control).resolve()
        self.tables=Path(tables).resolve()
        check(size in SIZES,'size')
        self.size=size
        paths=(self.storage,self.control,self.tables)
        check(all(a!=b and a not in b.parents for i,a in enumerate(paths)
                  for j,b in enumerate(paths) if i!=j),'separate directories')
        for p in (self.storage,self.control):
            p.mkdir(mode=0o700,parents=True,exist_ok=True)
        self.current=self.control/'latest.json'

    @contextmanager
    def lock(self,write):
        fd=os.open(self.control,os.O_RDONLY|os.O_DIRECTORY)
        try:
            fcntl.flock(fd,fcntl.LOCK_EX if write else fcntl.LOCK_SH)
            yield
        finally:
            os.close(fd)

    def _meta(self,pin):
        # No payload path has been selected at this point.
        check(type(pin) is str and len(pin)==64,'external pin')
        raw=self.current.read_bytes()
        check(sha(raw)==pin,'retired or mismatched revision')
        d=json.loads(raw)
        check(d.get('schema')=='lex-session-v1' and canonical(d)==raw and
              type(d['revision']) is int and d['revision']>0 and
              d['profile']==profile(self.size),'profile or format')
        return d

    def _path(self,revision,pin):
        return self.storage/f'e{revision}-{pin}.head'

    def _install(self,previous,old_pin,supports,kept):
        # Rebuild from active support only. Do not read the old head even if current.
        expected=profile(self.size)
        load_table(self.tables,self.size)
        h=Head()
        bindings=[]
        keys=ids(supports)
        check(keys[:len(kept)]==[v['id'] for v in kept],'retained ids')
        for j,(key,material) in enumerate(supports):
            b=source(material)
            info=dict(id=key,bytes=len(b),sha256=sha(b))
            if j<len(kept):
                check(info==kept[j],'retained support changed')
            h.support(b)
            bindings.append(info)
        rev=1 if previous is None else previous['revision']+1
        high=0 if previous is None else previous['highest_id']
        wire=h.pack()
        metadata=dict(schema='lex-session-v1',profile=expected,revision=rev,
                      highest_id=max([high]+keys),supports=bindings,steps=h.steps,
                      bytes=len(wire),head=sha(wire))
        encoded=canonical(metadata)
        pin=sha(encoded)
        path=self._path(rev,pin)
        publish(path,wire)
        try:
            publish(self.current,encoded)
            if previous is not None:
                self._path(previous['revision'],old_pin).unlink(missing_ok=True)
                sync_folder(self.storage)
        except OSError as problem:
            # Only inspect control metadata. Never open an old payload while recovering.
            if self.current.is_file() and self.current.read_bytes()==encoded:
                raise OSError('Revision switched. Check storage durability and cleanup. New pin '+pin) from problem
            path.unlink(missing_ok=True)
            raise
        return pin

    def create(self,supports):
        with self.lock(True):
            check(not self.current.exists() and not any(self.storage.glob('e*-*.head')),
                  'store already initialized')
            return self._install(None,None,supports,[])

    def append(self,pin,retained,new):
        with self.lock(True):
            live=self._meta(pin)
            keys=ids(retained)
            add=ids(new)
            check(keys==[r['id'] for r in live['supports']] and add and
                  add[0]>live['highest_id'],'support order')
            return self._install(live,pin,[*retained,*new],live['supports'])

    def withdraw(self,pin,remove,retained):
        with self.lock(True):
            live=self._meta(pin)
            check(type(remove) in (tuple,list) and remove and all(type(j) is int for j in remove)
                  and len(set(remove))==len(remove),'withdrawal')
            lost=set(remove)
            before=live['supports']
            kept=[r for r in before if r['id'] not in lost]
            check(len(before)-len(kept)==len(lost) and ids(retained)==[r['id'] for r in kept],
                  'withdrawal set')
            return self._install(live,pin,retained,kept)

    def _load(self,pin):
        live=self._meta(pin)
        f,table=load_table(self.tables,self.size)
        wire=read_weight(self._path(live['revision'],pin))
        check(len(wire)==live['bytes'],'truncated state')
        h=Head.unpack(wire,live['head'])
        check(h.steps==live['steps']==sum(r['bytes']-1 for r in live['supports']),'support clock')
        return live,f,table,h

    def restore(self,pin):
        with self.lock(False):
            live,_,_,h=self._load(pin)
            return dict(revision=live['revision'],size=self.size,steps=h.steps,
                        support_ids=[r['id'] for r in live['supports']])

    def distribution(self,pin,ctx,op=None):
        check(type(ctx) is bytes and 0<len(ctx)<=LIMIT+1,'context')
        with self.lock(False):
            _,f,t,h=self._load(pin)
            key=int(f.encode(ctx)[-1])
            prior=tuple(map(int,model.mass(t[key])))
            return model.Dist(prior,model.context(h,ctx[-5:])).all(op)

    def evaluate(self,pin,query,op=None):
        # Query feedback is ephemeral and absent from future committed versions.
        check(type(query) is bytes and 2<=len(query)<=LIMIT+1,'query')
        with self.lock(False):
            _,f,t,h=self._load(pin)
            table=tuple(tuple(map(int,model.mass(row))) for row in t)
            return model.evaluate(f,table,h,query,op)


def arg_sources(rows):
    return [(int(key),Path(path)) for key,path in rows]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('tables',type=Path)
    parser.add_argument('size',choices=SIZES)
    parser.add_argument('storage',type=Path)
    parser.add_argument('control',type=Path)
    subs=parser.add_subparsers(dest='mode',required=True)
    for cmd in ('create','append','withdraw','restore','query'):
        child=subs.add_parser(cmd)
        if cmd!='create':
            child.add_argument('pin')
        if cmd in ('create','append','withdraw'):
            child.add_argument('--support',action='append',nargs=2,metavar=('ID','FILE'),default=[])
        if cmd=='append':
            child.add_argument('--new',action='append',nargs=2,metavar=('ID','FILE'),required=True)
        if cmd=='withdraw':
            child.add_argument('--remove',type=int,action='append',required=True)
        if cmd=='query':
            child.add_argument('file',type=Path)
            child.add_argument('--hia',action='store_true')
    a=parser.parse_args()
    s=Store(a.storage,a.control,a.tables,a.size)
    if a.mode=='create':
        out=dict(pin=s.create(arg_sources(a.support)))
    elif a.mode=='append':
        out=dict(pin=s.append(a.pin,arg_sources(a.support),arg_sources(a.new)))
    elif a.mode=='withdraw':
        out=dict(pin=s.withdraw(a.pin,a.remove,arg_sources(a.support)))
    elif a.mode=='restore':
        out=s.restore(a.pin)
    else:
        out=s.evaluate(a.pin,source(a.file),exact.Kernel() if a.hia else None)
    print(json.dumps(out))


if __name__=='__main__':
    main()
