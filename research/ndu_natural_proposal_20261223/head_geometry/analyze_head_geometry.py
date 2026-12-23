"""Read-only 152-site geometry; reconstruct ideal tanh, never execute the model."""
import hashlib,importlib.util,json,math,os,struct,sys,time,traceback,zipfile
from pathlib import Path
B=Path('/home/qian-qi/.local/state/hepta-output-portfolio-54bd/head_geometry_readonly_v1')
OUT=B/'geometry_full_v1'
ARCHIVE=B.parent/'natural_proposal_capability_train_v1/originals/precollect/proposal_capability_results.original.zip'
ARCHIVE_SHA='e59ad0d05752501e9519f7cc1b23d8dc2a38e290ae55384a6bc1372bca22100f'
PINS={'sites/frozen_sites.json':(46644,'66b6a4a5bc6cc063fcd204c83af8796b50c0eb123380c9bb428efb4e29200387'),'sites/labels.json':(1320,'464c74ae183f4b6fe016cdae29161d26b27753135251889afc236bd1932cc15a')}
def digest(p):
 h=hashlib.sha256();n=0
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b);n+=len(b)
 return {'bytes':n,'sha256':h.hexdigest()}
def save_raw(name,raw):
 p=OUT/name;p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
 with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def save(name,obj):return save_raw(name,(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+chr(10)).encode())
def identities(manifest):
 ans={}
 for name,pin in manifest['files'].items():
  p=B/name;got=digest(p);assert got==pin,(name,got,pin);ans[name]=got
 for name,(n,h) in PINS.items():
  got=digest(B/'originals'/name);assert got=={'bytes':n,'sha256':h};ans['input/'+name]=got
 got=digest(ARCHIVE);assert got=={'bytes':47396463,'sha256':ARCHIVE_SHA};ans['original_archive']=got
 return ans
def spectrum(matrix,np):
 s=np.linalg.svd(matrix,full_matrices=False,compute_uv=False)
 tol=np.finfo(np.float64).eps*max(matrix.shape)*s[0]
 energy=np.cumsum(s*s)/np.sum(s*s)
 return {'shape':list(matrix.shape),'singular_values':s.tolist(),'lapack_rank_tolerance':float(tol),'numerical_rank_at_stated_tolerance':int(np.sum(s>tol)),'condition_if_smallest_nonzero':float(s[0]/s[-1]) if s[-1]>0 else None,'cumulative_squared_singular_fraction':energy.tolist()}
def matrices_report(name,rows,lengths,np,g):
 units,den=g.matrix_units(rows);x=np.asarray([[float(g.F(v,den)) for v in row] for row in units],dtype=np.float64)
 h=x[:,:16];mu=h.mean(axis=0);centered=h-mu;sd=np.sqrt(np.mean(centered*centered,axis=0))
 standardized=centered/np.where(sd>0,sd,1)
 linear={'augmented':spectrum(x,np),'centered_features':spectrum(centered,np),'standardized_augmented_diagnostic_only':spectrum(np.column_stack((standardized,np.ones(len(h)))),np),'coordinate_mean':mu.tolist(),'coordinate_rms_centered':sd.tolist(),'coordinate_min':h.min(axis=0).tolist(),'coordinate_max':h.max(axis=0).tolist(),'all_coordinate_range':[float(h.min()),float(h.max())]}
 report={'rows':len(rows),'unique_word_rows':len(set(rows)),'integer_common_denominator':den,'exact_rank':g.rank_exact(units),'linear_algebra':linear,'balanced_8x19_decomposition':g.anova(units,den),**g.grams(units,den,lengths)}
 save(name+'/report.json',report)
 raw=b''.join(struct.pack('<16I',*row) for row in rows);ident=save_raw(name+'/features.f32le',raw)
 save(name+'/matrix_descriptor.json',{'dtype':'<f4','shape':[len(rows),16],**ident,'augmented_intercept':1,'values':'original_saved_state' if name=='raw' else 'independently_reconstructed_ideal_tanh_rounded_f32'})
 for sign in(-1,0,1):
  idx=[i for i,r in enumerate(SITES) if r['sign']==sign]
  save(name+'/spectrum_sign_'+str(sign)+'.json',spectrum(x[idx],np))
 return report

OUT.mkdir(mode=0o700)
started=time.perf_counter();passed=False;failure=None
try:
 manifest=json.loads((B/'ANALYSIS_SOURCE_MANIFEST.json').read_bytes())
 before=identities(manifest);save('SOURCE_INPUT_BEFORE.json',before)
 save_raw('sources/ANALYSIS_SOURCE_MANIFEST.json',(B/'ANALYSIS_SOURCE_MANIFEST.json').read_bytes())
 for name in manifest['files']:save_raw('sources/'+name,(B/name).read_bytes())
 for name in PINS:save_raw('inputs/'+name,(B/'originals'/name).read_bytes())
 spec=importlib.util.spec_from_file_location('saved_head_geometry_exact_v1',B/'geometry_exact.py')
 g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
 import numpy as np
 assert 'torch' not in sys.modules
 sdata=json.loads((B/'originals/sites/frozen_sites.json').read_bytes());ldata=json.loads((B/'originals/sites/labels.json').read_bytes())
 SITES=sdata['sites'];assert len(SITES)==152 and sdata['context_order']==list(range(8,16))
 assert [(r['context_index'],r['node_index'],r['sign'],r['payload_index']) for r in SITES]==[(c,n,sign,payload) for c in range(8,16) for n,sign,payload in [(0,0,0),(0,-1,4),(0,1,13)]+[(n,sign,5+9*(n-1)+(sign==1)) for n in range(1,9) for sign in(-1,1)]]
 labels={r['context_index']:bytes.fromhex(r['utf8_hex']) for r in ldata['labels']}
 for r in ldata['labels']:
  b=labels[r['context_index']];assert len(b)==r['bytes'] and hashlib.sha256(b).hexdigest()==r['sha256']
 raw_rows=[g.words(r['state_f32_hex']) for r in SITES]
 reconstructed=[];pre_words=[];enclosure_errors=[];add_errors=[];delta_errors=[];matches=0
 delta=[g.f32_bits(g.F(2*j-15,240)) for j in range(16)]
 for j,b in enumerate(delta):
  assert b==struct.unpack('<I',struct.pack('<f',(2*j-15)/240))[0]
  delta_errors.append(abs(g.from_bits(b)-g.F(2*j-15,240)))
 # Known exact/tie cases guard our independent rounding routine; no candidate code is run.
 assert g.f32_bits(g.F(1))==0x3f800000
 assert g.f32_bits(g.F(1)+g.F(1,2**24))==0x3f800000
 assert g.f32_bits(g.F(1)+g.F(3,2**24))==0x3f800002
 for r,row in zip(SITES,raw_rows):
  sign=r['sign']
  if sign==0:
   reconstructed.append(row);pre_words.append(None);continue
  pr=[];rr=[]
  for j,b in enumerate(row):
   exact_add=g.from_bits(b)+sign*g.from_bits(delta[j]);p=g.f32_bits(exact_add);pr.append(p)
   add_errors.append(abs(g.from_bits(p)-exact_add))
   q,lo,hi,err=g.ideal_tanh_word(p);rr.append(q);enclosure_errors.append(err)
   expected=struct.unpack('<I',struct.pack('<f',math.tanh(float(g.from_bits(p)))))[0]
   matches+=int(q==expected)
  pre_words.append(tuple(pr));reconstructed.append(tuple(rr))
 save('reconstruction.json',{'method':'source binary32 delta and add; fixed-degree80 rational enclosure of ideal real tanh; nearest-even binary32','actual_unsaved_torch_tanh_words_reproduced':False,'unknown_original_torch_error_bound':None,'degree':80,'coordinate_evaluations':len(enclosure_errors),'distinct_pre_activation_words':g.ideal_tanh_word.cache_info().currsize,'correct_rounding_resolved_all':True,'libm_tanh_f64_to_f32_comparison_matches':matches,'max_delta_rounding_error_exact':g.ratio(max(delta_errors)),'max_add_rounding_error_exact':g.ratio(max(add_errors)),'max_ideal_tanh_to_f32_rounding_error_exact':g.ratio(max(enclosure_errors)),'pre_activation_words':[None if row is None else struct.pack('<16I',*row).hex() for row in pre_words],'delta_words':struct.pack('<16I',*delta).hex(),'conditional_pair_margin_error_formula':'if each original feature coordinate differs by at mostE: margin_upper<=4*d_reconstructed+128*E'})
 lengths=[len(labels[r['context_index']]) for r in SITES]
 raw_report=matrices_report('raw',raw_rows,lengths,np,g)
 rec_report=matrices_report('reconstructed',reconstructed,lengths,np,g)
 for name,rows in(('raw',raw_rows),('reconstructed',reconstructed)):
  pairs=g.pair_bounds(rows,SITES,labels);save(name+'/all_context_pairs.json',pairs)
 exact_roots=json.loads((B/'root_pairs_exact_v1/RESULT.json').read_bytes())
 # Cross-check only existing exact root results; no old scientific program is imported.
 rp=g.pair_bounds(reconstructed,SITES,labels)
 assert [x['sign0']['margin_upper_exact'] for x in rp]==[x['common_margin_upper_exact'] for x in exact_roots['all_pairs']]
 near=min(rp,key=lambda x:g.F(*x['all']['margin_upper_exact']))
 summary={'schema':'saved-training-head-geometry-result-v1','original_archive':ARCHIVE_SHA,'saved_sites':152,'contexts':8,'rows_are_not_iid':True,'raw_distinct':raw_report['unique_word_rows'],'reconstructed_distinct':rec_report['unique_word_rows'],'raw_exact_rank':raw_report['exact_rank']['exact_rank'],'reconstructed_exact_rank':rec_report['exact_rank']['exact_rank'],'raw_singular_values':raw_report['linear_algebra']['augmented']['singular_values'],'reconstructed_singular_values':rec_report['linear_algebra']['augmented']['singular_values'],'raw_anova':raw_report['balanced_8x19_decomposition'],'reconstructed_anova':rec_report['balanced_8x19_decomposition'],'reconstructed_nearest_conflicting_pair':near,'exact_sign0_minimum_common_margin_upper':exact_roots['minimum_common_margin_upper'],'exact_sign0_maximum_common_margin_upper':exact_roots['maximum_common_margin_upper'],'first_byte_target_class_count':len(set(v[0] for v in labels.values())),'maximum_active_target_position':max(lengths),'numpy_version':np.__version__,'model_or_torch_imported':False,'eval_read':False,'training_updates':0,'result_is_posthoc_diagnostic_not_new_model_selection':True}
 save('SUMMARY.json',summary)
 after=identities(manifest);save('SOURCE_INPUT_AFTER.json',after);assert before==after
 assert not any(k=='torch' or k.startswith('torch.') for k in sys.modules)
 passed=True
except BaseException as e:
 failure=''.join(traceback.TracebackException.from_exception(e,capture_locals=False).format())
 save('FAILURE.json',{'traceback':failure});raise
finally:
 save('ANALYSIS_STATUS.json',{'numerical_passed':passed,'failure':failure,'elapsed_seconds':time.perf_counter()-started,'model_or_eval_execution':False,'complete_success_also_requires_external_terminal_and_native_exit0':True})
 files={str(p.relative_to(OUT)):digest(p) for p in sorted(OUT.rglob('*')) if p.is_file()}
 save('FILE_MANIFEST.json',files)
 archive=B/'geometry_full_v1.original.zip'
 finalized=False;final_error=None
 try:
  with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
   for p in sorted(OUT.rglob('*')):
    if p.is_file():z.write(p,str(p.relative_to(OUT)))
  with archive.open('rb') as f:os.fsync(f.fileno())
  with zipfile.ZipFile(archive) as z:
   assert z.testzip() is None
   assert set(z.namelist())==set(files)|{'FILE_MANIFEST.json'}
   for name,pin in files.items():
    raw=z.read(name);assert {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}==pin
  finalized=True
 except BaseException as e:
  final_error=''.join(traceback.TracebackException.from_exception(e,capture_locals=False).format())
  save('FINALIZATION_FAILURE.json',{'traceback':final_error})
  raise
 finally:
  terminal={'passed':passed and finalized,'archive_finalized':finalized,'archive_identity':digest(archive) if archive.is_file() else None,'numerical_failure':failure,'finalization_failure':final_error,'native_exit0_also_required':True}
  data=(json.dumps(terminal,sort_keys=True,indent=2)+chr(10)).encode()
  with (B/'geometry_full_v1.TERMINAL.json').open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
 print(json.dumps({'passed':passed and finalized,'archive':str(archive),**digest(archive),'output':str(OUT)},sort_keys=True))
