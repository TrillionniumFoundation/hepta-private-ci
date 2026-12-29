"""Positive, read-only two-index checks and exact development-only gate receipts."""
from pathlib import Path
import hashlib, json, os, subprocess as sp, sys, time
B8='b8aacd0cacfcc399b6dbd0131f4754225a3f4f93'
D0='d00c48b13c296983eb9b7e5e14c5bb7df07e3178'
TREES={B8:'4bb549babbc13c9cf304a74bd439e519ba20fda3',D0:'afbc1f953d34cbc86cfe687f254ce94db068b111'}
CHANGED={'trillionnium/crates/trnm-data-availability/tests/route_hot.rs':'d6c7e28b5a80d8f56e80b4d631b25f2c2e11364d',
         'trillionnium/crates/trnm-data-availability/tests/adopted/route_delta.rs':'af2507034b8c17007b8bf10ea66e788cf4869787'}
CFG='config/pon/joint-consensus-qualification-v1.json'
GATE='formal/pon-nakamoto-v1/joint_consensus_qualification.py'
LOCK='trillionnium/Cargo.lock'
NODE='trillionnium/crates/trnm-pon-node/src/'
CASE=NODE+'store/growth/tests/confirmation.rs'
EXTRA={CFG,GATE,CASE,NODE+'ingress.rs',NODE+'main.rs',NODE+'growth_cli.rs','scripts/ci/pq_source_reader.py','scripts/project-preflight.sh','AGENTS.md'}
def need(x,msg):
    if not x: raise ValueError(msg)
def sha(b):
    return hashlib.sha256(b).hexdigest()
def obj(t,b):
    return hashlib.sha1(f'{t} {len(b)}\0'.encode()+b).digest()
def meta(b):
    return dict(bytes=len(b),sha256=sha(b),blob=obj('blob',b).hex())
def dump(x):return (json.dumps(x,separators=(',',':'),sort_keys=True)+'\n').encode()
def tree(d):
    def part(k):
        mode,oid=('40000',tree(d[k]))if isinstance(d[k],dict)else d[k]
        return mode.encode()+b' '+k+b'\0'+oid
    return obj('tree',b''.join(part(k)for k in sorted(d,key=lambda k:k+b'/'if isinstance(d[k],dict)else k)))
def index(path,details=False):
    raw=sp.check_output(['git','--no-optional-locks','ls-files','--stage','-z'],cwd=path)
    root={};rows={};absent=0
    for line in raw.rstrip(b'\0').split(b'\0'):
        hdr,rel=line.split(b'\t',1);mode,oid,stage=hdr.decode().split()
        name=os.fsdecode(rel)
        need(stage=='0'and mode in ['100644','100755','120000']and name not in rows,'index')
        parts=rel.split(b'/');sub=root
        for k in parts[:-1]:sub=sub.setdefault(k,{})
        sub[parts[-1]]=(mode,bytes.fromhex(oid));rows[name]=(mode,oid)
        if details:
            p=path/name
            if not p.exists()and not p.is_symlink():
                need(name.startswith('evidence/'),'source presence '+name)
                absent+=1;continue
            method='120000'if p.is_symlink()else ('100755'if p.stat().st_mode&0o111 else '100644')
            b=os.fsencode(os.readlink(p))if p.is_symlink()else p.read_bytes()
            need(method==mode and obj('blob',b).hex()==oid,'tracked file '+name)
    return dict(tree=tree(root).hex(),index=len(rows),missing_evidence=absent if details else None,index_sha256=sha(raw)),rows
def gate(path):
    records={}
    for opt in ('-B','-BO'):
        for flag,rc in [('--check',0),('--require-qualified',3)]:
            args=['python3',opt,GATE,flag]
            v=sp.run(args,cwd=path,capture_output=True,timeout=75)
            need(v.returncode==rc and not v.stderr,'gate rc '+str(v.returncode)+' '+v.stderr.decode()[-160:])
            q=json.loads(v.stdout)
            need(q['qualification']=='HOLD_NO_GO'and q['finalized']is False and q['execution_authority']is False and q['production_activation']is False,'closed')
            need(q['actual_lifetime_failure_bound']is None and q['unknown_parameter_count']==18 and len(q['open_obligations'])==13,'unknown')
            records[opt+' '+flag]=dict(cmd=args,rc=v.returncode,stdout=meta(v.stdout),stderr_sha256=sha(v.stderr))
    return records
def capture(path,commit):
    summary,rows=index(path,True)
    need(summary['tree']==TREES[commit],commit+' tree '+summary['tree'])
    cfg=(path/CFG).read_bytes()
    need(sha(cfg)=='31f8d97b2f22efa969b597b175fb09e620b3d8dd0a041ce92868b5945b3fff90','registry')
    reg=json.loads(cfg);sources=reg['source_sha256']
    allfiles=set(sources)|EXTRA|set(v['contract']for v in reg['obligations'].values())
    files={k:meta((path/k).read_bytes())for k in sorted(allfiles)}
    need(len(sources)==23 and all(files[k]['sha256']==h for k,h in sources.items()),'registered paths')
    need(all(rows[k][1]==files[k]['blob']for k in allfiles),'source tree')
    need(files[GATE]['blob']=='b52e2f4586bcf2c1a079c047c4e2df3abb4ed9f3','gate identity')
    gates=gate(path)
    again,rows2=index(path,True)
    need(again==summary and rows2==rows,'stable source')
    return dict(commit=commit,**summary,files=files,registered=len(sources),gates=gates),rows,cfg
def main(paths):
    os.environ.update(PYTHONDONTWRITEBYTECODE='1',GIT_OPTIONAL_LOCKS='0',GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='file')
    (one,r1,c1),(two,r2,c2)=[capture(Path(path),commit)for path,commit in zip(paths,[B8,D0],strict=True)]
    need(c1==c2 and one['files']==two['files']and one['gates']==two['gates'],'pair')
    changed={k:r2[k][1]for k in r1.keys()|r2.keys()if r1.get(k)!=r2.get(k)}
    need(changed==CHANGED,'delta')
    print(dump(dict(sources=[one,two],delta=changed,script=sha(Path(__file__).read_bytes()))).decode(),end='')
if __name__=='__main__':main(sys.argv[1:])
