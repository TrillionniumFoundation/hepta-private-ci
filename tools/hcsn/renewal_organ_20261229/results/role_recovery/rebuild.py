"""Independent recovery from formula assignments and the frozen 0.1B inventory.
No corpus, optimizer, other snapshots or native extensions from archives.
"""
from pathlib import Path
import ast, sys, json, hashlib, math, io, itertools, tempfile, zipfile
from collections import Counter
from types import SimpleNamespace as NS
import numpy as np
R=Path.cwd()
D=R/'src'
assert Path(__file__).resolve().parent == R
meta=json.loads((R/'git_blobs.json').read_text())
for k,h in meta.items():
    b=(D/k).read_bytes()
    assert hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()==h,k
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def need(v,why):
    if not v: raise ValueError(why)
def extract(path,allow,**args):
    """Only whitelisted function/class/assignment nodes of verified files."""
    src=(D/path).read_text()
    d=dict(np=np,math=math,Path=Path,__file__=str(D/path),hashlib=hashlib,
           Counter=Counter,io=io,json=json,sha256=hashlib.sha256,itertools=itertools,
           check=need,**args)
    nodes=[]
    for node in ast.parse(src).body:
        if isinstance(node,(ast.FunctionDef,ast.ClassDef)) and node.name in allow:
            nodes.append(node)
        elif isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id in allow for g in node.targets for t in ast.walk(g)):
            nodes.append(node)
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(D/path),'exec'),d)
    assert set(allow)<=d.keys(),set(allow)-d.keys()
    return NS(**{name:d[name] for name in allow})
def digest(x):
    return hashlib.sha256(x.tobytes()).hexdigest()
manifest=(D/'weights/0.1B.json').read_bytes()
PIN=hashlib.sha256(manifest).hexdigest()
assert PIN=='c1b046e0e54098d90faaac554495f862fdfc2db80376043949ce4efcf6a06caf'
m=json.loads(manifest)
for key,h in m['source'].items():
    f=(D/(key+'.py')) if key in ('forge','ink') else D/'direct'/key
    assert sha(f)==h,key
pins=extract('cell_workbench.py',['PINS']).PINS
print('sources',len(meta), 'numpy',np.__version__, 'manifest',PIN,flush=True)
cfg=NS(width=1024,dt_min=.05,dt_max=1.,initial_boundary=.5,initial_ready=.5,
       rms_eps=1e-6,effective_residual_scale=24**-.5)
program=extract('direct/program.py',['dct_basis','DirectProgram'])
pack=extract('pack.py',['digest','table_index','indices','encode','restore'])
ink=extract('ink.py',['STROKES','paths','distance','features','bank'])
basis=program.dct_basis(cfg.width)
specs=[NS(name=k,numel=spec['count'],shape=tuple(spec['shape'])) for k,spec in m['tensors'].items()]
body=NS(specs=specs,config=cfg,basis=basis)
P=R/'raw'
P.mkdir(exist_ok=True)
def save(path,**kw):
    if not path.exists():
        np.savez_compressed(path,**kw)
    with np.load(path,allow_pickle=False) as z:
        assert z.files==list(kw)
        for k,a in kw.items():
            assert z[k].shape==a.shape and z[k].dtype==a.dtype and z[k].tobytes()==a.tobytes(),k

def parent():
    data=dict(manifest=np.frombuffer(manifest,'u1'))
    errs=[]
    for s in specs:
        key=s.name
        if key.startswith('blocks.') and key.endswith('.weight') and key not in ('blocks.0.drive.weight','blocks.0.out.weight'):
            continue
        if key=='ink.weight':
            w,_=ink.bank()
            a=(w.transpose(1,0,2)@((8./np.sqrt(1024))*basis[:,:32].T)).astype('<f4')
        else:
            a=program.DirectProgram.fill(body,s,0,s.numel).reshape(s.shape)
        if pack.digest(a)!=m['tensors'][key]['sha256']:
            errs.append([key,pack.digest(a)])
        if key=='blocks.0.drive.weight':
            r,c=pack.indices(1024,0,'drive')
            base=np.empty_like(a)
            base[np.ix_(r,c)]=a
        elif key=='blocks.0.out.weight':
            out=a.T.copy()
        else:
            data[key]=a
    print('initial exceptions',len(errs),errs[:4],flush=True)
    assert not [k for k,d in errs if k!='ink.weight']
    t=pack.table_index(1024)
    for k,x in (('basis',base),('output',out)):
        table=np.zeros(2050,dtype='<f4')
        table[t]=x
        idx=np.flatnonzero(table[t].view('u4')!=x.view('u4'))
        data[k]=table
        data[k+'_idx']=idx.astype('<i4')
        data[k+'_patch']=x.ravel()[idx]
    bfile=P/'0.1B.npz'
    save(bfile,**data)
    print('parent',sha(bfile),bfile.stat().st_size,sha(bfile)==pins[bfile.name],flush=True)
    if not errs:
        print('pack.restore',pack.restore(bfile,expected_manifest=PIN),flush=True)
    edge=R/'edge_arrays'
    edge.mkdir(exist_ok=True)
    stripped=edge/'0.1B.npz'
    save(stripped,**{k:data[k] for k in sorted(data) if k!='ink.weight'})
    checked={}
    with np.load(stripped,allow_pickle=False) as z:
        def unpack(k):
            a=z[k][t]
            a.flat[z[k+'_idx']]=z[k+'_patch']
            return a
        b,o=unpack('basis'),unpack('output').T.copy()
        for name,desc in m['tensors'].items():
            if name=='ink.weight':
                continue
            if name.startswith('blocks.') and name.endswith('.weight'):
                _,i,site,_=name.split('.')
                if site=='out':
                    a=o
                else:
                    a=b[np.ix_(*pack.indices(1024,int(i),site))]
                    if site!='drive':a*=.5
            else:
                a=z[name]
            actual=pack.digest(a)
            assert actual==desc['sha256'] and list(a.shape)==desc['shape'],name
            checked[name]=actual
    (R/'parent_tensors.json').write_text(json.dumps(checked,indent=1,sort_keys=True)+'\n')
    print('role body',len(checked),sum(m['tensors'][k]['count'] for k in checked),sha(stripped),flush=True)
    return data,base,out

def intent():
    ll=extract('language_cell.py',['NAMES','ROWS','PRIORITY','HALF','SUM','lexicon'],S=1<<38)
    keys,w=ll.lexicon()
    path=P/'intent.npz'
    if not path.exists():
        np.savez(path,tokens=np.array([' '.join(k) for k in keys]),weights=w,
             decoder=np.asarray((8./np.sqrt(1024))*basis[:,:14].T,dtype='<f4'),
             parent=np.array(PIN),priority=ll.PRIORITY,
             half=np.array(ll.HALF,dtype='<i8'),combine=np.array(ll.SUM,dtype='<i8'))
    print('vocabulary',sha(path),path.stat().st_size,sha(path)==pins[path.name],flush=True)
    assert sha(path)==pins[path.name]
    dest=R/'edge_arrays/intent.npz'
    patch=extract('intent_patch.py',['create'],SOURCE=D/'weights/intent_overlay.json',
          cell=NS(PINS=pins),names=ll.NAMES,sha=sha)
    if not dest.exists():
        print('patch',patch.create(P,dest),flush=True)
    with np.load(dest,allow_pickle=False) as z:
        assert digest(z['weights'])=='29d0d494994527b3e4bdcc7c5da615d73f7a43c79f2ccbc93f3313e567924e82'
    print('overlay',sha(dest),dest.stat().st_size,flush=True)

if __name__=='__main__':
    parent()
    intent()
