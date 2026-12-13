"""Git directory expansion, content verification and statistics."""
from collections import Counter,defaultdict
from pathlib import Path
import csv,gzip,hashlib,io,json,subprocess as sp,sys,os,re,ast
assert __debug__, 'Run without -O'
def sha(b):return hashlib.sha256(b).hexdigest()
def objid(kind,data):
    return hashlib.sha1(kind.encode()+b' '+str(len(data)).encode()+b'\0'+data).hexdigest()
def refs(p):
    raw=[r.split('\t')for r in p.read_text().splitlines()]
    assert all(re.fullmatch('[0-9a-f]{40}',s)and ref.startswith('refs/heads/')for s,ref in raw)
    table={ref[11:]:s for s,ref in raw}
    assert len(table)==len(raw)
    return table
def read_csv(path):
    with gzip.open(path,'rt',newline='')as f:
        yield from csv.DictReader(f)
def gzwrite(path,lines):
    with path.open('wb')as raw,gzip.GzipFile(fileobj=raw,filename='',mode='wb',mtime=0,compresslevel=6)as f:
        for line in lines:f.write(line)
def dump_csv(p,header,rows):
    if p.suffix=='.gz':
        with p.open('wb')as raw,gzip.GzipFile(fileobj=raw,filename='',mode='wb',mtime=0,compresslevel=6)as gz,io.TextIOWrapper(gz,newline='')as stream:
            w=csv.writer(stream);w.writerow(header);w.writerows(rows)
    else:
        with p.open('w',newline='')as stream:
            w=csv.writer(stream);w.writerow(header);w.writerows(rows)
def dump_json(p,value):
    p.write_text(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
def jline(x):return (json.dumps(x,ensure_ascii=False,separators=(',',':'))+'\n').encode()
def frame(pairs,main,total):
    stats={name:Counter() for name in ['all','rust','hepta']}
    rows=[];modes=Counter();objects=set();extensions=defaultdict(set)
    by_path=defaultdict(list)
    for (path,mode,oid),n in pairs.items():
        assert mode in ['100644','100755','120000'] and 0<n<=total
        by_path[path].append((mode,oid,n))
        objects.add(oid);modes[mode]+=n
        suffix=path.rsplit('.',1)[-1]
        if suffix in ('py','rs','md','hia','hepta'):extensions['.'+suffix].add(oid)
    assert set(main)<=set(by_path)
    for path,variants in sorted(by_path.items()):
        ref=main.get(path)
        present=sum(n for mode,oid,n in variants)
        assert 1<=present<=total
        same=sum(n for mode,oid,n in variants if (mode,oid)==ref)
        assert bool(same)==bool(ref)
        rows.append([path,present,len(variants),same,present-same if ref else 0,total-present,ref[1]if ref else ''])
        keys=['all']
        if path.endswith('.rs'):
            keys.append('rust')
            if path.startswith(('codex-rs/hepta-','codex-rs/ext/hepta-')):keys.append('hepta')
        for name in keys:
            stats[name].update(paths=1,main=int(bool(ref)),outside=int(not ref),varying=int(len(variants)>1),
                              all_heads=int(present==total),pairs=len(variants),entries=present)
    return rows,dict(**stats,modes=modes,heads=total,objects=len(objects),
                     extensions={e:len(x)for e,x in extensions.items()}),objects
class Git:
    def __init__(self,repo):
        self.base=['git','--no-replace-objects','--no-lazy-fetch','-C',str(repo)]
        self.inventory=self.refs()
        self.pipe=None
    def call(self,*args,data=None):
        return sp.check_output([*self.base,*args],input=data)
    def refs(self):
        return self.call('for-each-ref','--format=%(objectname) %(refname)')
    def fetch(self,oids,commits=False):
        self.close()
        def missing():
            raw=self.call('cat-file','--batch-check',data=('\n'.join(sorted(oids))+'\n').encode())
            return [line.split()[0]for line in raw.splitlines()if line.endswith(b' missing')]
        need=missing()
        extra=['--depth=1','--filter=blob:none'] if commits else []
        for i in range(0,len(need),750):
            self.call('fetch','-q','--no-auto-maintenance','--no-tags','--no-write-fetch-head','--refmap=',
                      '--no-recurse-submodules',*extra,'origin','--stdin',data=b'\n'.join(need[i:i+750])+b'\n')
        assert not missing() and self.inventory==self.refs()
    def read(self,oid,kind):
        if self.pipe is None:
            self.pipe=sp.Popen([*self.base,'cat-file','--batch'],stdin=sp.PIPE,stdout=sp.PIPE)
        p=self.pipe;p.stdin.write(oid.encode()+b'\n');p.stdin.flush()
        header=p.stdout.readline().decode().split()
        assert len(header)==3 and header[:2]==[oid,kind],header
        data=p.stdout.read(int(header[2]))
        assert p.stdout.read(1)==b'\n' and objid(kind,data)==oid
        return data
    def close(self):
        if self.pipe:
            self.pipe.stdin.close();self.pipe.stdout.close()
            assert self.pipe.wait()==0
            self.pipe=None
def parse_tree(raw):
    i=0;names=set();nodes=[]
    while i<len(raw):
        j=raw.index(b'\0',i);mode,name=raw[i:j].split(b' ',1)
        oid=raw[j+1:j+21].hex();i=j+21
        assert mode in (b'40000',b'100644',b'100755',b'120000')
        assert name and b'/'not in name and name not in names and name not in (b'.',b'..')
        names.add(name)
        nodes.append([mode.decode(),name.decode(),oid])
    assert i==len(raw)
    return nodes
