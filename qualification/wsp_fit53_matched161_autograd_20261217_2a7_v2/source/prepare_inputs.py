#!/usr/bin/env python3
"""P/R-only transport preparation; no Actor, value DP, solver or training.

Reads sealed design161 artifacts only. No scientific module is imported.
The directA3 file is copied/hashed as opaque bytes into a separate eval role.
"""
from pathlib import Path
from fractions import Fraction as F
import argparse,gzip,hashlib,io,json,os,sys,tarfile,time,traceback
import numpy as np

MANIFEST_SHA='83e7f21bf9c537045e6bba9e9c3fe65b25ed3bd9bb2ea049dfaaebe19712690b'
SCOPE_SHA='13cb6f9a455661c67adcd127704839fbceaf8fc98cb1dcce8b0e0775f0fd4c7b'
HIDDEN_SHA='87b0998485a4c0063231378486fbca93a20da5f4db58a1b1ebb821c8255307be'
MODEL_SHA={'parent':'f4ffb8bb33d261299accdef21610ab4b09f7e090848664e719a0dc91cad83bfa',
 'robust_f32':'4fb6dc02dfd1ed5f6c7622efbe61d0d7650dd195fa3d0a356a12c482eb14e429',
 'directA3':'932b1783c795956621097a09a788be905522062d5b2371586381810e034eeac2'}
LAWS=('independent','learned');WORLD_FIELDS=('public','states','masks','root','raw_laws')
ARRAY_FIELDS=('parent_q','robust_q','parent_actions','robust_actions','robust_belief','robust_logit','mass','bank')
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

class Reader:
    def __init__(self,root):
        self.root=root.resolve();self.ledger=[];self.index={}
        raw=self.raw('SCIENTIFIC_OUTPUT_MANIFEST.json','source manifest',MANIFEST_SHA)
        records=json.loads(raw)['files'];self.index={r['path']:r for r in records}
        if len(self.index)!=len(records):raise ValueError('duplicate source records')
    def raw(self,name,role,expected=None):
        rel=Path(name);p=self.root/rel
        if rel.is_absolute() or '..' in rel.parts or p.is_symlink() or not p.resolve().is_relative_to(self.root):
            raise ValueError('contained regular source path')
        if not p.is_file() or p.stat().st_size>64*1024*1024:raise ValueError('bounded source file')
        b=p.read_bytes();digest=sha(b);pin=self.index.get(name)
        valid=pin is not None and (len(b),digest)==(pin['bytes'],pin['sha256'])
        if name in ('SCIENTIFIC_OUTPUT_MANIFEST.json','WORLD_SCOPE.json') and expected:
            valid=digest==expected and (pin is None or valid)
        elif expected:valid=valid and digest==expected
        self.ledger.append({'sequence':len(self.ledger),'path':name,'role':role,'bytes':len(b),
            'sha256':digest,'matches_sealed_identity':bool(valid)})
        if not valid:raise ValueError('source SHA/size '+name)
        return b
    def obj(self,name,role,expected=None):
        b=self.raw(name,role,expected)
        return json.loads(gzip.decompress(b) if name.endswith('.gz') else b)
    def arrays(self,name,role,keys):return arrays(self.raw(name,role),keys)

def arrays(raw,keys):
    with np.load(io.BytesIO(raw),allow_pickle=False) as z:
        if any(k not in z.files for k in keys):raise ValueError('missing P/R field')
        return {k:z[k].copy() for k in keys}

class Writer:
    def __init__(self,root):self.root=root;self.files=[]
    def raw(self,name,b,role):
        rel=Path(name);p=self.root/rel
        if rel.is_absolute() or '..' in rel.parts:raise ValueError('relative output')
        p.parent.mkdir(parents=True,exist_ok=True)
        if not p.parent.resolve().is_relative_to(self.root.resolve()):raise ValueError('output containment')
        with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
        p.chmod(0o600);row={'path':name,'bytes':len(b),'sha256':sha(b),'role':role};self.files.append(row);return row
    def obj(self,name,x,role):
        b=canonical(x)+b'\n';return self.raw(name,gzip.compress(b,mtime=0) if name.endswith('.gz') else b,role)
    def arrays(self,name,a,role):
        b=io.BytesIO();np.savez_compressed(b,**a);return self.raw(name,b.getvalue(),role)

def read_new(reader,item,ledger):
    name='inputs/new128/'+Path(item['path']).name
    b=reader.raw(name,'P/R archive container integrity',item['sha256'])
    if len(b)!=item['bytes']:raise ValueError('archive extent')
    with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz') as tar:
        members=tar.getmembers();data={}
        if len(members)!=6 or sum(m.size for m in members)>16*1024*1024:raise ValueError('bounded6-member archive')
        for m in members:
            p=Path(m.name)
            if not m.isfile() or p.is_absolute() or '..' in p.parts or m.name in data:raise ValueError('regular unique archive members')
            data[m.name]=tar.extractfile(m).read()
    manifest=json.loads(data['WORLD_CONTENT_MANIFEST.json'])
    if set(data)!={r['path'] for r in manifest['files']}|{'WORLD_CONTENT_MANIFEST.json'}:raise ValueError('inner manifest')
    for row in manifest['files']:
        raw=data[row['path']];ok=(len(raw),sha(raw))==(row['bytes'],row['sha256'])
        ledger.append({'archive':name,'member':row['path'],'bytes':len(raw),'sha256':sha(raw),'integrity_pass':ok})
        if not ok:raise ValueError('inner SHA/size')
    w=json.loads(gzip.decompress(data['INPUTS.private.json.gz']))
    mapping={'parent_q':'parent__q','robust_q':'robust_f32__q','parent_actions':'parent__actions',
        'robust_actions':'robust_f32__actions','robust_belief':'robust_f32__belief','robust_logit':'robust_f32__logit',
        'mass':'common_mass','bank':'common_bank'}
    f=arrays(data['FULL_FORWARD.private.npz'],tuple(mapping.values()));a={k:f[v] for k,v in mapping.items()}
    valuekeys=[p+'__'+l for l in LAWS for p in ('parent','robust_f32')]
    indices=arrays(data['EXACT_VALUE_INDICES.private.npz'],valuekeys)
    # The shared table container includes other arms, but only selected P/R
    # indices are interpreted as Fraction values and exported.
    table=json.loads(gzip.decompress(data['EXACT_VALUE_TABLE.private.json.gz']))['table'];cache={};values={l:{} for l in LAWS}
    for law in LAWS:
        for policy in ('parent','robust_f32'):
            row=indices[policy+'__'+law];selected=[]
            if row.ndim!=1 or row.dtype.kind not in 'iu':raise ValueError('integer value indices')
            for k in row:
                k=int(k)
                if not 0<=k<len(table):raise ValueError('value index extent')
                if k not in cache:
                    v=table[k];cache[k]=F(int(v[0],16),int(v[1],16))
                selected.append(str(cache[k]))
            values[law][policy]=selected
    return w,a,values,None

def read_old(reader,key,item):
    base='inputs/old33/';w=reader.obj(base+'worlds/'+key+'.json.gz','old33 world',item['sha256'])
    f=reader.arrays(base+'forward/'+key+'.npz','R forward only',('q','belief','logit','actions'))
    p=reader.arrays(base+'prior/'+key+'.npz','P_F32 plus F64/F32 action equality',
        ('parent_f32_q','parent_f32_actions','parent_fp64_actions','mass','bank'))
    v=reader.obj(base+'values/'+key+'.values.json.gz','P/R saved exact values')
    if not np.array_equal(p['parent_f32_actions'],p['parent_fp64_actions']):raise ValueError('P_F32/F64 action mismatch')
    a={'parent_q':p['parent_f32_q'],'robust_q':f['q'],'parent_actions':p['parent_f32_actions'],
        'robust_actions':f['actions'],'robust_belief':f['belief'],'robust_logit':f['logit'],'mass':p['mass'],'bank':p['bank']}
    values={l:{'parent':[str(F(x)) for x in v[l]['parent']],
               'robust_f32':[str(F(x)) for x in v[l]['candidate']]} for l in LAWS}
    eq={'world':key,'states':int(p['parent_f32_actions'].size),'parent_fp64_f32_actions_equal':True,
        'prior_sha256':reader.index[base+'prior/'+key+'.npz']['sha256'],
        'value_sha256':reader.index[base+'values/'+key+'.values.json.gz']['sha256'],
        'new_Bellman_substitution':False}
    return w,a,values,eq

def validate_saved(w,a,v,n):
    mask=np.asarray(w['masks'],bool)
    if mask.shape!=(n,6) or not mask.any(axis=1).all():raise ValueError('complete legal masks')
    if set(a)!=set(ARRAY_FIELDS) or set(v)!=set(LAWS):raise ValueError('P/R only cache')
    for k,shape in [('parent_q',(n,6)),('robust_q',(n,6)),('robust_belief',(n,)),('robust_logit',(n,))]:
        x=a[k]
        if x.dtype!=np.dtype('float64') or x.shape!=shape or not np.isfinite(x).all():raise ValueError('saved binary64 '+k)
    for k in ('mass','bank'):
        x=a[k]
        if x.dtype!=np.dtype('float64') or x.ndim!=2 or x.shape[0]!=n or not np.isfinite(x).all():raise ValueError('saved physical representation')
    for k,q in (('parent_actions','parent_q'),('robust_actions','robust_q')):
        x=a[k]
        if x.shape!=(n,) or x.dtype.kind not in 'iu' or np.any(x<0) or np.any(x>5):raise ValueError('saved action words')
        if not np.array_equal(np.where(mask,a[q],-np.inf).argmax(1),x):raise ValueError('saved legal first-max')
        a[k]=x.astype(np.uint8,copy=True)
    for law in LAWS:
        if set(v[law])!={'parent','robust_f32'} or any(len(row)!=n for row in v[law].values()):raise ValueError('complete P/R values')

def prepare(oldroot,outroot):
    start=time.monotonic();oldroot=oldroot.resolve();outroot=outroot.resolve()
    if outroot==oldroot or outroot.is_relative_to(oldroot):raise ValueError('sealed source cannot be destination')
    outroot.mkdir(parents=True,exist_ok=True)
    if (outroot/'inputs').exists():raise FileExistsError('new input directory required; retain any previous preparation')
    reader=Reader(oldroot);writer=Writer(outroot);members=[];eqs=[]
    try:
        scope_raw=reader.raw('WORLD_SCOPE.json','complete161 order and exact byte copy',SCOPE_SHA)
        scope=json.loads(scope_raw)
        writer.raw('WORLD_SCOPE.json',scope_raw,'sealed-original-world-scope-exact-bytes')
        if scope['world_count']!=161 or scope['states']!=71433:raise ValueError('scope extent')
        newrows=reader.obj('inputs/NEW128_RESULT.json','old exposed128 index')['world_archives']
        new={Path(x['path']).name.removesuffix('.tar.gz'):x for x in newrows}
        oldrows=reader.obj('inputs/OLD33_ORDER.json','old33 order')['inputs']
        old={x['phase']+'_'+str(x['index']).zfill(2):x for x in oldrows}
        if len(new)!=128 or len(old)!=33 or set(new)&set(old):raise ValueError('world uniqueness')
        previous=reader.obj('output/BASELINE_VERIFICATION.private.json','previous original baseline verification')
        previous={r['world']:r for r in previous['worlds']}
        if len(previous)!=161:raise ValueError('complete previous verification')
        writer.raw('inputs/FIXED_HIDDEN49.private.npz',reader.raw('output/FIXED_HIDDEN49.private.npz',
            'opaque original R hidden49 byte copy',HIDDEN_SHA),'frozen-original-R-hidden')
        writer.raw('inputs/parent_template.private.json.gz',reader.raw('inputs/parent_template.private.json.gz',
            'physical template byte copy'),'shared-physical-template')
        for name in ('parent','robust_f32'):
            raw=reader.raw('inputs/models/'+name+'.safetensors','opaque baseline checkpoint',MODEL_SHA[name])
            if len(raw)!=17592:raise ValueError('complete baseline file extent')
            writer.raw('inputs/models/'+name+'.safetensors',raw,'baseline-P/R-only')
        sources=sorted(k for k in reader.index if k.startswith('inputs/original_sources/'))
        if len(sources)!=13:raise ValueError('original execution closure13')
        for name in sources:writer.raw(name,reader.raw(name,'original execution source/truth bytes'),'original-execution-closure')
        raw=reader.raw('output/root_selected/candidate_03/CANDIDATE_FROZEN.safetensors',
            'opaque A3 transportation only; evaluate after completeBP freeze',MODEL_SHA['directA3'])
        if len(raw)!=17592:raise ValueError('complete A3 file extent')
        writer.raw('inputs/eval_only/directA3.safetensors',raw,'eval-only-after-all-BP-endpoints-frozen')
        index=[];offset=0;argmax_checks=0
        for item in scope['worlds']:
            key=item['key']
            if item['stratum']=='new128' and key in new:w,a,v,e=read_new(reader,new[key],members)
            elif item['stratum']=='old33' and key in old:w,a,v,e=read_old(reader,key,old[key])
            else:raise ValueError('scope world/stratum')
            world={k:w[k] for k in WORLD_FIELDS};n=len(world['states']);ident=sha(canonical(world))
            if (n,offset,world['root'],ident)!=(item['states'],item['offset'],item['root'],item['state_mask_law_identity']):
                raise ValueError('exact frozen world/state/law scope')
            prior=previous[key]
            if any(prior[k]!=item[k] for k in ('states','offset','state_mask_law_identity')):raise ValueError('prior evidence identity')
            validate_saved(world,a,v,n);argmax_checks+=2*n
            prefix='inputs/worlds/'+key+'/'
            writer.obj(prefix+'WORLD.private.json.gz',world,'fixed-world-known-laws')
            writer.arrays(prefix+'BASELINES.private.npz',{k:a[k] for k in ARRAY_FIELDS},'P/R-only-saved-forward')
            writer.obj(prefix+'VALUES.private.json.gz',v,'P/R-only-saved-values')
            index.append({**item,'parent_value_provenance':prior['old_parent_value_provenance']})
            if e is not None:eqs.append(e)
            offset+=n
        if len(index)!=161 or offset!=71433 or len(eqs)!=33:raise ValueError('full output scope')
        inputs=[r for r in writer.files if r['path'].startswith('inputs/')]
        size=sum(r['bytes'] for r in inputs)
        if len(inputs)!=501:raise ValueError('501 independent input files')
        writer.obj('SANITIZED_WORLD_INDEX.json',{'worlds':index,'states':offset,'world_count':161,
            'original_world_scope_sha256':SCOPE_SHA,'new_worlds':0},'preparation-index')
        writer.obj('OLD33_PARENT_EQUIVALENCE.json',{'worlds':eqs,'all_equal':True,
            'meaning':'Original FP64 parent values can be associated with identical saved F32 actions; complete Bellman substitution is performed separately by the science verifier.',
            'new_value_DP':0},'preparation-evidence')
        writer.obj('INPUT_MANIFEST.json',{'files':inputs},'preparation-manifest')
        result={'schema':'matched161-sanitized-input-recovery-v2','status':'complete',
            'source_root':str(oldroot),'output_root':str(outroot),'source_manifest_sha256':MANIFEST_SHA,
            'preparation_source_sha256':sha(Path(__file__).read_bytes()),'input_files':len(inputs),'input_bytes':size,
            'historical_reference_input_bytes_with_A3':33649049,'matches_historical_serialized_byte_total':size==33649049,
            'byte_total_difference_not_adjusted':size-33649049,'serialization_change_is_retained_not_data_retuning':True,
            'original_H_raw_bytes_unchanged':True,'worlds':161,'states':71433,
            'old33_P_FP64_F32_actions_equal':True,'old33_equivalence_states':sum(x['states'] for x in eqs),
            'saved_legal_argmax_checks':argmax_checks,'checkpoint_numeric_decodes':0,'a3_only_opaque_copy':True,
            'semantic_world_cache_arrays_only_P_R':True,'source_containers_may_include_other_arms_for_integrity':True,
            'scientific_calls':{'Actor':0,'represent':0,'value_DP':0,'solver':0,'backprop':0,'new_world':0,'entropy':0},
            'read_roles_are_source_audit_not_OS_isolation':True,'numpy_preparation_version':np.__version__,
            'wall_seconds':time.monotonic()-start,'new_candidate_or_selection':False}
        writer.obj('PREPARATION_RESULT.json',result,'preparation-receipt');return result
    except BaseException as error:
        writer.obj('PREPARATION_FAILURE.json',{'error':repr(error),'traceback':traceback.format_exc(),
            'partial_written_files':len(writer.files),'new_scientific_calls':0},'preparation-failure')
        raise
    finally:
        writer.obj('PREPARATION_READ_LEDGER.json',reader.ledger,'preparation-read-ledger')
        writer.obj('PREPARATION_MEMBER_READ_LEDGER.json',members,'preparation-read-ledger')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--oldroot','--old-root',required=True)
    p.add_argument('--outroot','--out-root',required=True);args=p.parse_args()
    print(json.dumps(prepare(Path(args.oldroot),Path(args.outroot)),sort_keys=True))
