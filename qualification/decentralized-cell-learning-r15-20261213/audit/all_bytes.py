"""Re-hash every blob at frozen tips without checking out or executing their contents."""
import argparse,collections,contextlib,csv,gzip,hashlib,json,os,subprocess,sys,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'decentralized-cell-learning-r13-20261212'/'audit'))
import walk

def lookup(git,keys):
    output=subprocess.check_output(git+['cat-file','--batch-check=%(objectname) %(objecttype)'],
                              input=''.join(k+'\n' for k in keys).encode())
    return {r.split()[0] for r in output.decode().splitlines() if r.endswith(' missing')}

def read(git,keys,env):
    with subprocess.Popen(git+['cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,env=env) as p:
        for k in keys:
            p.stdin.write((k+'\n').encode())
            p.stdin.flush()
            h=p.stdout.readline().split()
            if h[:2]!=[k.encode(),b'blob']:raise ValueError('unavailable '+k)
            n=int(h[2])
            sha=hashlib.sha1(b'blob '+h[2]+b'\0')
            raw=hashlib.sha256()
            rem=n
            while rem:
                data=p.stdout.read(min(rem,1<<20))
                if not data:raise ValueError('short read')
                sha.update(data)
                raw.update(data)
                rem-=len(data)
            if sha.hexdigest()!=k or p.stdout.read(1)!=b'\n':raise ValueError('object mismatch')
            yield (k,n,raw.hexdigest())
        p.stdin.close()
        if p.wait()!=0:raise RuntimeError('cat-file failed')

def fetch(git,repo,keys,work):
    with tempfile.TemporaryDirectory(dir=work) as staging:
        env=os.environ.copy()
        env['GIT_OBJECT_DIRECTORY']=staging
        env['GIT_ALTERNATE_OBJECT_DIRECTORIES']=str((repo/'.git/objects').resolve())
        for name in ['pack','info']:(Path(staging)/name).mkdir()
        proc=subprocess.run(['git','-C',str(repo),'-c','fetch.negotiationAlgorithm=noop','-c','gc.auto=0',
                    'fetch','-q','--no-tags','--no-write-fetch-head','--no-auto-maintenance','--stdin','origin'],
                    env=env,input=''.join(v+'\n' for v in keys).encode(),stderr=subprocess.PIPE)
        if proc.returncode:
            if len(keys)==1:raise RuntimeError('Fetch failed at '+keys[0])
            return None
        return list(read(git,keys,env))

def go(a):
    name=a.name
    repo=a.repo.resolve()
    git=['git','--no-lazy-fetch','-C',str(repo)]
    work=a.work.resolve()
    work.mkdir(exist_ok=True,parents=True)
    original=json.loads((HERE/'updated'/(name+'.json')).read_bytes())
    tip=(HERE/'updated'/(name+'_tips.csv')).read_bytes()
    if not a.resume or not (work/(name+'_index.csv.gz')).exists():
        entries=csv.DictReader(tip.decode().splitlines())
        (work/(name+'.refs')).write_text(''.join(v['commit']+'\t'+v['ref']+'\n' for v in entries))
        walk.D=work
        with contextlib.redirect_stdout(sys.stderr):walk.paths(str(repo),name)
    assert gzip.decompress((work/(name+'_tips.csv.gz')).read_bytes()).replace(b'\r\n',b'\n')==tip
    summary=json.loads((work/(name+'_summary.json')).read_bytes())
    assert all(original[k]==v for k,v in summary.items())
    with gzip.open(work/(name+'_index.csv.gz'),'rt') as fd:
        files={r['oid']:r['example_path'] for r in csv.DictReader(fd)}
    assert len(files)==summary['blobs']
    cache=work/(name+'_digest.csv')
    saved={}
    if a.resume and cache.exists():
        with cache.open() as fd:
            for k,n,h in csv.reader(fd):
                assert len(h)==64 and k in files
                saved[k]=(int(n),h)
    needed=sorted(files.keys()-saved.keys())
    missing=sorted(lookup(git,needed))
    local=sorted(set(needed)-set(missing))
    print(name,'local',len(local),'fetch',len(missing),'continued',len(saved),file=sys.stderr,flush=True)
    with cache.open('a' if a.resume else 'w') as f:
        dst=csv.writer(f,lineterminator='\n')
        def save(rows):
            for k,n,h in rows:
                assert k not in saved
                saved[k]=(n,h)
                dst.writerow([k,n,h])
            f.flush()
        def batch(keys):
            values=fetch(git,repo,keys,work)
            if values is None:
                mid=len(keys)//2
                batch(keys[:mid])
                batch(keys[mid:])
            else:
                save(values)
                print(name,len(saved),sum(t[0] for t in saved.values()),file=sys.stderr,flush=True)
        for j in range(0,len(missing),a.batch):batch(missing[j:j+a.batch])
        save(read(git,local,None))
    assert files.keys()==saved.keys()
    raw=subprocess.check_output(git+['ls-tree','-rz',summary['head']])
    main=[x.split(b'\t',1)[0].split()[-1].decode() for x in raw.split(b'\0')[:-1]]
    assert len(main)==summary['main_files'] and set(main)<=saved.keys()
    digest=hashlib.sha256()
    prefix=collections.defaultdict(hashlib.sha256)
    counts=collections.Counter()
    size=collections.Counter()
    for k,(n,h) in sorted(saved.items()):
        ext=Path(files[k]).suffix.lower()
        ext=ext if ext in ['.rs','.py','.md','.hia','.hepta','.toml','.json','.gz','.xz','.zip','.csv','.bin','.npz','.yml','.log','.txt','.pt','.safetensors'] else 'other'
        counts[ext]+=1
        size[ext]+=n
        line=f'{k} {n} {h}\n'.encode()
        digest.update(line)
        prefix[k[:2]].update(line)
    answer=dict(**summary,manifest=hashlib.sha256(tip).hexdigest(),unique_bytes=sum(size.values()),
          main_path_bytes=sum(saved[v][0] for v in main),main_unique_blobs=len(set(main)),
          objects_read=len(saved),main_paths_read=len(main),counts=counts,sizes=size,digest=digest.hexdigest(),
          per_prefix={k:v.hexdigest() for k,v in prefix.items()})
    print(json.dumps(answer,sort_keys=True,indent=2))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('name',choices=('chain','hepta'))
    p.add_argument('repo',type=Path)
    p.add_argument('work',type=Path)
    p.add_argument('--batch',type=int,default=800)
    p.add_argument('--resume',action='store_true',help='use only a trusted local checkpoint built from this snapshot')
    args=p.parse_args()
    if args.batch<1:raise ValueError('positive batch')
    go(args)
