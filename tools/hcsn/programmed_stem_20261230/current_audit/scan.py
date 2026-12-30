"""Check every file without extraction or executing archive code."""
import hashlib,json,tarfile,sys,os,io,urllib.request
from pathlib import Path
from collections import Counter,defaultdict
REPO='TrillionniumFoundation/hepta-private-ci'
REF='db55ef2e792dd03a86b890ce6ad3e177fbaa083f'
ROOT='cc779099932e1876904c7bec33ed4d3580233805'
INDEX='https://api.github.com/repos/'+REPO+'/git/trees/'+ROOT+'?recursive=1'
ARCHIVE='https://codeload.github.com/'+REPO+'/tar.gz/'+REF
GROUPS={
 'hcsn':('hcsn','continuous spiking network','continuous spiking neural','连续脉冲网络','连续尖峰神经'),
 'hia':('q24_lerp','hia_','hia.',' hia ','.hepta'),
 'theory':('parameter field','parameter_field','parameter-field','参数场','theta_theory','theta theory','θ理论','时钟变换'),
 'consumer':('tick_reference_memory','memorycellmodel','cellparameterbundle','neuronruntime','multimodalstemprojection','hcsnq001'),
 'stem':('stem cell','stem_cell','基座干细胞','stem_organ','stem weight'),
 'edit':('weight edit','weight-edit','weight_edit','权重编辑','直接赋权','直接写权重','权重编程'),
 'rsi':('self-improv','self_edit','self-edit','递归自改','递归改进','rsi_','_rsi')
}
def verify(v,what):
    if not v:raise ValueError(str(what))
def objectid(mode,b):
    return hashlib.sha1(mode+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()
def acquire():
    with urllib.request.urlopen(INDEX,timeout=150) as f:doc=json.load(f)
    verify(doc['truncated'] is False and doc['sha']==ROOT,'index')
    return [[x['path'],x['mode'],x['sha'],x.get('size',0)] for x in doc['tree']]
def index(entries):
    folders=defaultdict(list)
    paths={p:(mode,sha,size) for p,mode,sha,size in entries}
    verify(len(paths)==len(entries),'duplicate entries')
    for path,(mode,sha,size) in paths.items():
        parent,_,name=path.rpartition('/')
        isdir=mode=='040000'
        key=name.encode()+ (b'/' if isdir else b'')
        record=mode.lstrip('0').encode()+b' '+name.encode()+b'\0'+bytes.fromhex(sha)
        folders[parent].append((key,record))
    for folder,rows in folders.items():
        actual=objectid(b'tree',b''.join(v for _,v in sorted(rows)))
        verify(actual==(ROOT if not folder else paths[folder][1]),folder)
    return paths
def scan(entries,source,save):
    paths=index(entries)
    remaining={k for k,t in paths.items() if t[0] not in ('040000','160000')}
    out={}
    tally=Counter()
    labels=Counter()
    body=Counter()
    flags={k:tuple(t.encode() for t in vals) for k,vals in GROUPS.items()}
    digest=hashlib.sha256()
    with tarfile.open(fileobj=source,mode='r|gz',bufsize=256*1024) as a:
        for i,member in enumerate(a):
            root,_,name=member.name.partition('/')
            verify(root==REPO.split('/')[1]+'-'+REF,'archive prefix '+root)
            if member.isdir():continue
            verify(name in remaining,'absent or duplicate '+name)
            mode,sha,size=paths[name]
            if member.issym():
                data=member.linkname.encode()
                verify(mode=='120000',name)
            else:
                verify(member.isfile() and member.size==size and mode in ('100644','100755'),name)
                data=a.extractfile(member).read(size+1)
            verify(len(data)==size and objectid(b'blob',data)==sha,'hash '+name)
            remaining.remove(name)
            text=b'\0' not in data
            if text:
                try:data.decode('utf8')
                except UnicodeDecodeError:text=False
            tally['bytes']+=size
            tally['utf8' if text else 'binary']+=1
            tally['utf8_bytes' if text else 'binary_bytes']+=size
            plain=name.lower().encode()
            content=data.lower() if text else b''
            byname=[k for k,v in flags.items() if any(word in plain for word in v)]
            bytext=[k for k,v in flags.items() if any(word in content for word in v)]
            labels.update(set(byname+bytext))
            body.update(set(bytext)-set(byname))
            out[name]=[sha,size,text,byname,bytext]
            if i%6000==0:print('checked',i,tally['bytes'],flush=True,file=sys.stderr)
    stats=Counter()
    matched=set()
    for name,(sha,size,text,n,b) in sorted(out.items()):
        digest.update(json.dumps([name,sha,size,text,n,b],separators=(',',':')).encode()+b'\n')
        if 'hcsn' in n+b:
            matched.add(sha)
            stats['any']+=1
            stats['in_name' if 'hcsn' in n else 'only_content']+=1
            stats['also_consumer']+=int('consumer' in n+b)
            stats['also_write']+=int('edit' in n+b)
    result=dict(ref=REF,tree=ROOT,paths=len(paths),submodules=sum(v[0]=='160000' for v in paths.values()),
           folders=sum(v[0]=='040000' for v in paths.values()),matched=dict(stats),distinct_hcsn=len(matched),
           checked=len(out),totals=tally,topics=labels,inside_only=body,
           catalogue_sha256=digest.hexdigest(),remaining=sorted(remaining))
    if save is not None:
        with Path(save).open('x') as f:json.dump(out,f,separators=(',',':'))
    return result

if __name__=='__main__':
    records=json.loads(Path(sys.argv[1]).read_bytes()) if len(sys.argv)>1 else acquire()
    with urllib.request.urlopen(ARCHIVE,timeout=150) as f:
        report=scan(records,f,sys.argv[2] if len(sys.argv)>2 else None)
    print(json.dumps(report,sort_keys=True,indent=1))
    verify(not report['remaining'],'missing archive files')
