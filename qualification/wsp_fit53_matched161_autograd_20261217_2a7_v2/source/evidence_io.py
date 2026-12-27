"""Only sanitized P/R evidence; no old direct candidate or solver inputs."""
from pathlib import Path
from fractions import Fraction as F
import gzip,hashlib,io,json,os
import numpy as np
from fixed_value_core import prepare_law,verify_baseline

LAWS=('independent','learned')
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(x):
    if type(x) is F:return [hex(x.numerator),hex(x.denominator)]
    if isinstance(x,np.ndarray):return x.tolist()
    if isinstance(x,np.generic):return x.item()
    if isinstance(x,Path):return str(x)
    raise TypeError(type(x))
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False,default=enc).encode()
def unpack(x):return F(int(x[0],16),int(x[1],16))
def read(p):
    p=Path(p);b=p.read_bytes();return json.loads(gzip.decompress(b) if p.suffix=='.gz' else b)
def save_bytes(p,b):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    return {'bytes':len(b),'sha256':sha(b)}
def save(p,x):
    b=canonical(x)+b'\n';return save_bytes(p,gzip.compress(b,mtime=0) if str(p).endswith('.gz') else b)
def arrays(raw):
    with np.load(io.BytesIO(raw),allow_pickle=False) as n:return {k:n[k].copy() for k in n.files}
def save_arrays(p,**a):
    f=io.BytesIO();np.savez_compressed(f,**a);return save_bytes(p,f.getvalue())
def exact(v):return {'exact':v,'value':float(v)}
def action_value(law,V,i,a):
    if not law['masks'][i][a]:raise ValueError('illegal action')
    if a in (0,4,5):return law['rewards'][i][a]
    return sum((p*(V[ch]-fee) for p,ch,fee in law['edges'][i][a]),F(0))

def load_worlds(root,cost,ledger):
    scope=read(root/'SANITIZED_WORLD_INDEX.json')['worlds'];worlds=[];offset=0
    for item in scope:
        base=root/'inputs/worlds'/item['key'];data={}
        for name in ('WORLD.private.json.gz','BASELINES.private.npz','VALUES.private.json.gz'):
            raw=(base/name).read_bytes();ledger.append({'path':str((base/name).relative_to(root)),
                'bytes':len(raw),'sha256':sha(raw),'role':'driver-P/R-only'})
            data[name]=arrays(raw) if name.endswith('.npz') else json.loads(gzip.decompress(raw))
        w=data['WORLD.private.json.gz'];c=data['BASELINES.private.npz'];v=data['VALUES.private.json.gz']
        n=len(w['states']);identity=sha(canonical({k:w[k] for k in ('public','states','masks','root','raw_laws')}))
        if (n,offset,w['root'],identity)!=(item['states'],item['offset'],item['root'],item['state_mask_law_identity']):raise ValueError('scope identity')
        if set(v)!=set(LAWS) or any(set(v[l])!={'parent','robust_f32'} for l in LAWS):raise ValueError('P/R only')
        w.update({'key':item['key'],'stratum':item['stratum'],'n':n,'offset':offset,
            'mask':np.asarray(w['masks'],bool),'values':{l:{a:list(map(F,row)) for a,row in v[l].items()} for l in LAWS},
            'actions':{'parent':c['parent_actions'].astype(int).tolist(),'robust_f32':c['robust_actions'].astype(int).tolist()},
            'parent_q':c['parent_q'],'robust_q':c['robust_q'],'robust_belief':c['robust_belief'],
            'robust_logit':c['robust_logit'],'mass':c['mass'],'bank':c['bank'],
            'parent_value_provenance':item['parent_value_provenance']})
        for name,qname in (('parent','parent_q'),('robust_f32','robust_q')):
            q=w[qname]
            if q.shape!=(n,6) or not np.isfinite(q).all() or np.where(w['mask'],q,-np.inf).argmax(1).tolist()!=w['actions'][name]:raise ValueError('cached baseline argmax')
        w['laws']={l:prepare_law(w['raw_laws'][l],w['states'],w['masks'],cost) for l in LAWS}
        for l in LAWS:
            for name in ('parent','robust_f32'):verify_baseline(w['laws'][l],w['actions'][name],w['values'][l][name],cost)
        w['floor']={l:max(w['values'][l]['parent'][w['root']],w['values'][l]['robust_f32'][w['root']]) for l in LAWS}
        names={l:('parent' if w['values'][l]['parent'][w['root']]>w['values'][l]['robust_f32'][w['root']] else 'robust_f32') for l in LAWS}
        w['teacher_names']={'root_selected':names}
        w['teachers']={'root_selected':{l:w['values'][l][names[l]] for l in LAWS}}
        if any(w['teachers']['root_selected'][l][w['root']]!=w['floor'][l] for l in LAWS):raise ValueError('whole-policy root teacher')
        offset+=n;worlds.append(w)
    if len(worlds)!=161 or offset!=71433:raise ValueError('full161 scope')
    return worlds

def store_values(path,values):
    table=[];lookup={};indices={}
    for name,row in values.items():
        ids=[]
        for v in row:
            if type(v) is not F:raise TypeError('exact value required')
            if v not in lookup:lookup[v]=len(table);table.append(v)
            ids.append(lookup[v])
        indices[name]=ids
    return save(path,{'encoding':'hex rational table and full integer indices','table':table,'indices':indices})
