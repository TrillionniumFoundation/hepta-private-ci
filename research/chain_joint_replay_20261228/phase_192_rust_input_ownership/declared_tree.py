"""A Git-bound source census under exactly the seven private packages; never executes Starlark."""
from pathlib import Path
import json,hashlib,zlib,base64,time,os,subprocess as sp,sys
D=Path(__file__).resolve().parent
LIBS=['hepta-fleet','hepta-neuron','hepta-agentd','hepta-infer-worker-host','hepta-bellman-operator','hepta-ndu','hepta-types']
def check(ok,msg):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def pack(body):return base64.b64encode(zlib.compress(body,9)).decode()
def utc():return time.strftime('%FT%TZ',time.gmtime())
def facts(v):
    root=D.parent/('strict'+v);sys.path.insert(0,str(root))
    import common as c
    check(c.D==root and c.PRIVATE.startswith(v),'pinned module')
    tree,files=c.source(c.J)
    check(tree==c.EXPECTED and c.sh(c.D/'inputs.json')==json.loads((c.D/'ready.json').read_bytes())['input_hash'],'sealed inputs')
    prefixes=tuple('codex-rs/'+lib+'/'for lib in LIBS)
    index={name:row for name,row in files.items()if name=='defs.bzl'or name.startswith(prefixes)}
    items={}
    for name,(mode,h)in index.items():
        p=c.S/name
        check(mode in ('100644','100755') and p.is_file()and not p.is_symlink(),'tracked regular input')
        b=p.read_bytes()
        check(c.obj('blob',b).hex()==h,'physical tracked input')
        if name=='defs.bzl'or name in {prefix+'BUILD.bazel'for prefix in prefixes}:items[h]=pack(b)
    check(len(set(items))>=2 and c.source(c.J)[0]==tree,'stable source')
    return dict(index=index,code=items,root=tree,pins=c.sh(root/'inputs.json'))
def capture():
    start=utc()
    check(D.name=='research-pass'and os.nice(0)>=12,'isolated reading')
    def collect(version):
        return json.loads(sp.check_output([sys.executable,'-IBO',__file__,version],cwd=D,timeout=45))
    a,b=[collect(v)for v in ('562','883')]
    x,y=a.pop('index'),b.pop('index')
    code=a.pop('code')|b.pop('code')
    changed={k:y.get(k)for k in x.keys()|y.keys()if x.get(k)!=y.get(k)}
    payload=dict(start=start,end=utc(),script=sha(Path(__file__).read_bytes()),observations={'562':a,'883':b},
        packages=LIBS,prior=x,delta=changed,source=code)
    raw=(json.dumps(payload,sort_keys=True,separators=(',',':'))+'\n').encode();out=D/'declared-tree.json'
    with out.open('xb')as f:f.write(raw)
    print('TREE',sha(raw),pack(raw),flush=True)
if __name__=='__main__':
    if len(sys.argv)==2:print(json.dumps(facts(sys.argv[1]),sort_keys=True))
    else:capture()
