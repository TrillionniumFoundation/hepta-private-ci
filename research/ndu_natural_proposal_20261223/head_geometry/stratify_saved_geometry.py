"""Additional deterministic views requested after the primary read-only diagnostic.
No model, tanh reconstruction, SVD or optimizer is re-executed.
"""
import hashlib,importlib.util,json,os,struct,sys,traceback,zipfile
from fractions import Fraction as F
from pathlib import Path
B=Path('/home/qian-qi/.local/state/hepta-output-portfolio-54bd/head_geometry_readonly_v1')
OUT=B/'stratified_saved_views_v1'
def sha(raw):return hashlib.sha256(raw).hexdigest()
def write(name,obj):
 raw=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+chr(10)).encode()
 with (OUT/name).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return {'bytes':len(raw),'sha256':sha(raw)}
def pair(x):return [x.numerator,x.denominator]
paths={'raw':B/'geometry_full_v1/raw/features.f32le','reconstructed':B/'geometry_full_v1/reconstructed/features.f32le','sites':B/'originals/sites/frozen_sites.json','labels':B/'originals/sites/labels.json','exact_source':B/'geometry_exact.py','namespace':B/'ARCHIVE_NAMESPACE.json','self':Path(__file__)}
OUT.mkdir(mode=0o700);passed=False
try:
 raw={k:p.read_bytes() for k,p in paths.items()};before={k:{'bytes':len(v),'sha256':sha(v)} for k,v in raw.items()}
 write('SOURCE_INPUT_BEFORE.json',before)
 for k in('self','exact_source'):
  with (OUT/(k+'.py')).open('xb') as f:f.write(raw[k]);f.flush();os.fsync(f.fileno())
 assert before['exact_source']=={'bytes':5755,'sha256':'7ab9c68f6bbc95c05eb00085a68c4afc2c89c12223b998510a026f2368137016'}
 assert before['sites']=={'bytes':46644,'sha256':'66b6a4a5bc6cc063fcd204c83af8796b50c0eb123380c9bb428efb4e29200387'}
 assert before['labels']=={'bytes':1320,'sha256':'464c74ae183f4b6fe016cdae29161d26b27753135251889afc236bd1932cc15a'}
 arc=(B/'geometry_full_v1.original.zip').read_bytes()
 assert(len(arc),sha(arc))==(89543,'bc6a6db030cc7afe665a205b0640ba971c6d8d6e8989dcd45b6845126688f84e')
 with zipfile.ZipFile(B/'geometry_full_v1.original.zip') as z:manifest=json.loads(z.read('FILE_MANIFEST.json'))
 assert (B/'geometry_full_v1/FILE_MANIFEST.json').read_bytes()==json.dumps(manifest,sort_keys=True,indent=2,allow_nan=False).encode()+bytes([10])
 for k in('raw','reconstructed'):assert before[k]==manifest[k+'/features.f32le']
 spec=importlib.util.spec_from_file_location('head_geometry_exact_read_view',paths['exact_source']);g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
 sites=json.loads(raw['sites'])['sites'];labels={r['context_index']:bytes.fromhex(r['utf8_hex']) for r in json.loads(raw['labels'])['labels']}
 groups={name:[i for i,r in enumerate(sites) if ((r['node_index']==0)==isroot and r['sign']==sign)] for name,isroot,sign in [('root0',True,0),('root_minus',True,-1),('root_plus',True,1),('child_minus',False,-1),('child_plus',False,1)]}
 partition=list(groups)
 groups['root_all']=[i for i,r in enumerate(sites) if r['node_index']==0]
 groups['children_all']=[i for i,r in enumerate(sites) if r['node_index']>0]
 for a in range(4):groups['first_action_'+str(a)]=[i for i,r in enumerate(sites) if r['node_index'] in(2*a+1,2*a+2)]
 assert sorted(i for k in partition for i in groups[k])==list(range(152))
 results={}
 for kind in('raw','reconstructed'):
  rows=[struct.unpack('<16I',raw[kind][64*i:64*(i+1)]) for i in range(152)]
  units,den=g.matrix_units(rows);sub={}
  for name,idx in groups.items():
   us=[units[i] for i in idx];n=len(idx)
   sums=[[sum(r[j]*r[k] for r in us) for k in range(17)] for j in range(17)]
   gram=[[F(v,n*den*den) for v in row] for row in sums]
   mean=[F(sum(r[j] for r in us),n*den) for j in range(17)]
   centered_trace=sum((gram[j][j]-mean[j]*mean[j] for j in range(16)),F(0))
   weighted=[[sum((F(units[i][j]*units[i][k],152*den*den*(len(labels[sites[i]['context_index']])+1)) for i in idx),F(0)) for k in range(17)] for j in range(17)]
   sub[name]={'rows':n,'row_indices':idx,'exact_rank':g.rank_exact(us),'unique_words':len(set(rows[i] for i in idx)),'mean_augmented':[pair(v) for v in mean],'normalized_gram':[[pair(v) for v in row] for row in gram],'contribution_to_full_gram':[[pair(v*F(n,152)) for v in row] for row in gram],'first_token_CE_gram_contribution':[[pair(v) for v in row] for row in weighted],'centered_feature_energy_per_row':pair(centered_trace)}
  for j in range(17):
   for k in range(17):
    got=sum((F(*sub[name]['contribution_to_full_gram'][j][k]) for name in partition),F(0))
    expected=F(sum(r[j]*r[k] for r in units),152*den*den)
    assert got==expected
  write(kind+'_strata.json',sub);results[kind]={k:{f:v[f] for f in('rows','exact_rank','unique_words','centered_feature_energy_per_row')} for k,v in sub.items()}
 # Preserve the first namespace file verbatim, and document its literal-backslash-n suffix.
 nsraw=raw['namespace'];fixed_suffix=nsraw.endswith(b'\\n')
 ns=json.loads(nsraw[:-2] if fixed_suffix else nsraw)
 nsdata=(json.dumps(ns,sort_keys=True,indent=2)+chr(10)).encode()
 with (OUT/'ARCHIVE_NAMESPACE.canonical.json').open('xb') as f:f.write(nsdata);f.flush();os.fsync(f.fileno())
 names=[r['name'] for r in ns['all_members']]
 candidate=[n for n in names if not n.startswith('evidence/source/') and (any(t in n.lower() for t in('phase','trace','state','f64')) or n.endswith(('.npy','.npz')))]
 write('PHYSICAL_STATE_RETENTION_NAMESPACE.json',{'members':len(names),'candidate_non_source_member_names':candidate,'no_member_payloads_opened_for_this_search':True,'namespace_format_correction':{'old_sha256':sha(nsraw),'old_bytes':len(nsraw),'literal_backslash_n_suffix_removed':fixed_suffix,'canonical_bytes':len(nsdata),'canonical_sha256':sha(nsdata)},'old_namespace_original_preserved':True,'interpretation_requires_already_read_PhaseInitial_and_tree_record_source':True})
 # Display an already saved exact error fraction without JavaScript Number overflow.
 rec=json.loads((B/'geometry_full_v1/reconstruction.json').read_bytes())
 err=F(*rec['max_ideal_tanh_to_f32_rounding_error_exact'])
 write('SUMMARY.json',{'schema':'saved-head-stratified-gram-views-v1','groups':results,'disjoint_partition':partition,'partition_sum_equals_original_full_gram':True,'ideal_tanh_to_f32_max_error':float(err),'physical_state_namespace_candidates':candidate,'no_model_or_reconstruction_or_SVD_reexecuted':True,'new_scientific_inputs':False})
 after={k:{'bytes':len(p.read_bytes()),'sha256':sha(p.read_bytes())} for k,p in paths.items()}
 write('SOURCE_INPUT_AFTER.json',after);assert before==after
 passed=True
 print(json.dumps({'passed':True,'groups':{k:{n:{'rows':v['rows'],'rank':v['exact_rank']['exact_rank'],'unique':v['unique_words']} for n,v in row.items()} for k,row in results.items()},'physical_state_namespace_candidates':candidate,'max_tanh_rounding_error':float(err)},sort_keys=True))
except BaseException as e:
 write('FAILURE.json',{'traceback':''.join(traceback.TracebackException.from_exception(e,capture_locals=False).format())})
 raise
finally:
 write('TERMINAL.json',{'passed':passed,'requires_native_exit0':True})
