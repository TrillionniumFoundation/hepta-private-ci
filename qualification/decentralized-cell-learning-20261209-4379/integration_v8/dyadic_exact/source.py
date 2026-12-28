"""Read checked dynamic input and attach conservative pre-existing reference radii per layout."""
from pathlib import Path
import sys,os,json,lzma,hashlib
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
ROOT=Path(__file__).resolve().parent
if not __debug__:raise RuntimeError('enable assertions')
def read(p):
    b=p.read_bytes()
    if p.suffix=='.xz':b=lzma.decompress(b)
    return json.loads(b)
def store(name,data):
    dest=ROOT/name
    if dest.exists():
        assert data==read(dest),name
        return
    content=(json.dumps(data,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()
    if dest.suffix=='.xz':content=lzma.compress(content,preset=3)
    with dest.open('xb') as f:f.write(content)
REGS=['1e-1','1e-2','1e-3','1e-4','1e-5','1e-6','1e-7','1e-8','0']
DIGITS=[10,11,12,13,14,15]
def load():
    parent=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else ROOT.parent
    old=parent/'dyadic_bounds'
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    assert sha(old/'CHECKSUMS.sha256')=='32c373d3094f50d2a4d4be3950f903efc0d7e54f26365ac33ee84bcb80f7abcb'
    for line in (old/'CHECKSUMS.sha256').read_text().splitlines():
        digest,name=line.split('  ')
        assert sha(old/name)==digest
    sys.path.insert(0,str(old))
    sys.path.insert(0,str(parent/'dyadic_kernel'))
    import audit
    r,m,t,z,data=audit.load()
    assert r['trace_sha256']=='2bf7c6551424ed6f748596d1731a4ded3cb66172056593909d640670a032a15e'
    stress=read(old/'STRESS.json')
    direct=read(old/'STRESS_DETAILS.json.xz')
    fields=read(old/'DETAILS.json.xz')['full_inputs']
    groups=stress['for_each_digest']
    assert {k for group in groups for k in group}==set(t)
    for group in groups:
        for name in group:
            left=t[group[0]]['references']
            right=t[name]['references']
            for k in left:
                if k!='physical_width':assert right[k]==left[k]
    def budget(k,n,reg,scope):
        v=fields[k]
        h=v['heads'][scope]['direct']
        e=direct[str(n)][reg][k]['direct']
        fixed=[v['state']['density'],v['state']['features'],h['gram'],h['cross']]
        truth=[e['parameters'],e['predictions']]
        return max(i['scaled_maximum'][1] for i in fixed+truth)
    return m,t,z,data,groups,budget
