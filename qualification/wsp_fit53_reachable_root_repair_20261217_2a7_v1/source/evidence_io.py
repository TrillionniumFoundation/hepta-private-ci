"""Frozen, already exposed world archives. No generation or policy mutation."""
from pathlib import Path
from fractions import Fraction as F
import gzip,hashlib,io,json,os,tarfile
import numpy as np
from fixed_value_core import prepare_law,verify_baseline

LAWS=('independent','learned')
PRIORITY=('iid_20','iid_57','ood_10','iid_05','iid_30','iid_35','iid_40','iid_41','iid_46','ood_06','ood_44')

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

def load_new(root,item):
    path=root/'inputs/new128'/Path(item['path']).name;b=path.read_bytes()
    if (len(b),sha(b))!=(item['bytes'],item['sha256']):raise ValueError('archive pin')
    with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz') as t:
        members=t.getmembers()
        if len(members)!=6 or not all(m.isfile() for m in members):raise ValueError('archive extent')
        d={m.name:t.extractfile(m).read() for m in members}
    man=json.loads(d['WORLD_CONTENT_MANIFEST.json'])
    if set(d)!={r['path'] for r in man['files']}|{'WORLD_CONTENT_MANIFEST.json'}:raise ValueError('archive manifest')
    for r in man['files']:
        if (len(d[r['path']]),sha(d[r['path']]))!=(r['bytes'],r['sha256']):raise ValueError('archive content pin')
    w=json.loads(gzip.decompress(d['INPUTS.private.json.gz']));f=arrays(d['FULL_FORWARD.private.npz'])
    table=list(map(unpack,json.loads(gzip.decompress(d['EXACT_VALUE_TABLE.private.json.gz']))['table']))
    vi=arrays(d['EXACT_VALUE_INDICES.private.npz']);values={k:[table[int(i)] for i in row] for k,row in vi.items()}
    w.update({'key':Path(item['path']).name.removesuffix('.tar.gz'),'stratum':'new128','forward':f,
        'values':{l:{a:values[a+'__'+l] for a in ('parent','robust_f32','robust_duallaw_gate')} for l in LAWS},
        'actions':{a:f[a+'__actions'].astype(int).tolist() for a in ('parent','robust_f32','robust_duallaw_gate')},
        'robust_q':f['robust_f32__q'],'robust_belief':f['robust_f32__belief'],'robust_logit':f['robust_f32__logit'],
        'mass':f['common_mass'],'bank':f['common_bank'],'parent_q':f['parent__q']})
    return w

def load_old(root,item):
    key=item['phase']+'_'+str(item['index']).zfill(2);base=root/'inputs/old33'
    raw=(base/'worlds'/(key+'.json.gz')).read_bytes()
    if sha(raw)!=item['sha256']:raise ValueError('old world pin')
    w=json.loads(gzip.decompress(raw));f=arrays((base/'forward'/(key+'.npz')).read_bytes())
    p=arrays((base/'prior'/(key+'.npz')).read_bytes());v=read(base/'values'/(key+'.values.json.gz'))
    w.update({'key':key,'stratum':'old33','forward':{},'values':{l:{'parent':list(map(F,v[l]['parent'])),
        'robust_f32':list(map(F,v[l]['candidate']))} for l in LAWS},
        'actions':{'parent':p['parent_f32_actions'].astype(int).tolist(),'robust_f32':f['actions'].astype(int).tolist()},
        'robust_q':f['q'],'robust_belief':f['belief'],'robust_logit':f['logit'],
        'mass':p['mass'],'bank':p['bank'],'parent_q':p['parent_f32_q'],
        'old_parent_actions_fp64_equal_f32':bool(np.array_equal(p['parent_fp64_actions'],p['parent_f32_actions']))})
    return w

def load_worlds(root,cost):
    new=read(root/'inputs/NEW128_RESULT.json')['world_archives']
    keyed={Path(x['path']).name.removesuffix('.tar.gz'):x for x in new}
    order=list(PRIORITY)+sorted(set(keyed)-set(PRIORITY))
    if len(order)!=128 or len(set(order))!=128:raise ValueError('all fixed new128 worlds')
    worlds=[load_new(root,keyed[k]) for k in order]
    worlds.extend(load_old(root,x) for x in read(root/'inputs/OLD33_ORDER.json')['inputs'])
    offset=0
    for w in worlds:
        n=len(w['states']);w['n']=n;w['offset']=offset;offset+=n
        w['mask']=np.asarray(w['masks'],bool)
        if w['robust_q'].shape!=(n,6) or not np.isfinite(w['robust_q']).all():raise ValueError('cached robust extent')
        if np.where(w['mask'],w['robust_q'],-np.inf).argmax(1).tolist()!=w['actions']['robust_f32']:raise ValueError('cached robust argmax')
        if w['parent_q'].shape!=(n,6) or not np.isfinite(w['parent_q']).all():raise ValueError('cached parent extent')
        if np.where(w['mask'],w['parent_q'],-np.inf).argmax(1).tolist()!=w['actions']['parent']:raise ValueError('cached parent F32 argmax')
        if w['stratum']=='old33' and not w['old_parent_actions_fp64_equal_f32']:raise ValueError('old F64/F32 parent action equivalence not established')
        w['laws']={l:prepare_law(w['raw_laws'][l],w['states'],w['masks'],cost) for l in LAWS}
        for l in LAWS:
            for a,v in w['values'][l].items():verify_baseline(w['laws'][l],w['actions'][a],v,cost)
        w['floor']={l:max(w['values'][l]['parent'][w['root']],w['values'][l]['robust_f32'][w['root']]) for l in LAWS}
        select={l:('parent' if w['values'][l]['parent'][w['root']]>w['values'][l]['robust_f32'][w['root']] else 'robust_f32') for l in LAWS}
        b='robust_duallaw_gate' if w['stratum']=='new128' else 'robust_f32'
        w['teacher_names']={'root_selected':select,'saved_gate':{l:b for l in LAWS}}
        w['teachers']={arm:{l:w['values'][l][name[l]] for l in LAWS} for arm,name in w['teacher_names'].items()}
        for arm in w['teachers']:
            if any(w['teachers'][arm][l][w['root']]<w['floor'][l] for l in LAWS):raise ValueError('fixed teacher root below target')
        del w['forward']
    if len(worlds)!=161 or offset!=71433:raise ValueError('full frozen scope')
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
