"""Close reception using only saved bytes and normal read receipts."""
import hashlib,json,pathlib
from fractions import Fraction
B=pathlib.Path('/workspace/scratch/722d298732ac/.audit_tmp')
BASE=B/'shared_audio_fixed55_f32_v1';O=BASE/'full_reception';R=BASE/'actual_reception_complete'
checks=0
def need(ok,label):
 global checks
 if not ok:raise ValueError(label)
 checks+=1
def sha(raw):return hashlib.sha256(raw).hexdigest()
def git(raw):return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def load(path):return json.loads(path.read_bytes())
def save(name,obj):
 raw=(json.dumps(obj,sort_keys=True,indent=2)+'\n').encode()
 with (O/name).open('xb') as out:out.write(raw)
 return {'name':name,'bytes':len(raw),'sha256':sha(raw),'git_blob':git(raw)}
def f(x):return Fraction(int(x[0]),int(x[1]))
def pair(x):return [str(x.numerator),str(x.denominator)]
plan=load(BASE/'reception_pack_preparation/RECEPTION_DIFF.json')
oldraw=(B/'shared_audio_exact_f32_desktop_v1/full_reception/FULL105_RECONSTRUCTION_MAP.json').read_bytes();oldmap=json.loads(oldraw)
need(git(oldraw)=='600ceed5ca616e2ed2603e0ecd03c6b82ba1e953','fixed old105 map')
araw=(O/'FULL105_AUDIT.json').read_bytes();audit=json.loads(araw)
need(audit['passed'] and audit['checks']==844433 and sha(araw)=='7677d5cfad53f8e25d33cd45882737a6c96250a0dae66f1c2bc03a012489faea','actual saved-data report')
reuse=load(O/'CURRENT36_REUSE.json');primary=load(BASE/'actual_primary_root/PRIMARY_TRANSFER.json')
chunks=load(O/'XZ_CHUNKS_COMPLETE.json');receipt=load(O/'PACK.actual.receipt.json');index=load(O/'RECEPTION_INDEX.expected.json')
current={r['name']:r for r in reuse['files']}
need(reuse['complete'] is True and len(current)==36 and reuse['host']=='desktop','36 new normal identities')
prim={p['path'][len(plan['task_root'])+1:]:p for p in primary['files']}
need(len(prim)==9 and primary['host']=='desktop','9 normal primary reads')
rows=[]
for row in plan['received_primary']:
 name=row['name'];p=prim[name];raw=(R/name).read_bytes()
 need(p['path']==plan['task_root']+'/'+name and p['eof'] and p['size']==len(raw)==row['bytes'] and p['sha256']==sha(raw)==row['sha256'] and p['text'].encode()==raw,'primary exact original bytes')
 rows.append({'name':name,'bytes':len(raw),'sha256':sha(raw),'git_blob':git(raw),'storage':{'kind':'immutable_UTF8_Git_blob','git_blob':git(raw)},'current_remote_identity':{'host':'desktop','path':p['path'],'version':p['version'],'size':p['size'],'sha256':p['sha256'],'reception':'normal complete original byte read by ROOT'}})
for row in plan['old_bytes_available_but_current_remote_identity_pending']:
 name=row['name'];raw=(R/name).read_bytes();info=current[name]['current_file_info']
 need(info['path']==plan['task_root']+'/'+name and info['size']==len(raw)==row['bytes'] and info['sha256']==sha(raw)==row['sha256'],'current36 normal identity plus old complete bytes')
 matches=[x for x in oldmap['original_text_blobs'] if (x['bytes'],x['sha256'])==(len(raw),sha(raw))]
 if matches:
  t=matches[0];need(t['git_blob']==git(raw) and t['normal_create_return_equal'] and t['full_Git_text_readback_equal'],'old normal UTF8 Git evidence')
  storage={'kind':'inherited_immutable_UTF8_Git_blob','git_blob':t['git_blob'],'old_original_name':t['name'],'old105_map_git_blob':git(oldraw)}
 else:
  matches=[x for x in oldmap['reused_complete_bytes'] if (x['bytes'],x['sha256'])==(len(raw),sha(raw))]
  need(bool(matches) and bool(matches[0]['old_archive_members']),'old archive backing')
  ref=matches[0]['old_archive_members'][0];archive=oldmap['archives'][ref['archive']]
  localroot=B/('recovered_archives/old59' if ref['archive']=='failed59' else 'fixed55_restoration_v1/old44')
  need((localroot/ref['member']).read_bytes()==raw,'old full archive member equality')
  storage={'kind':'inherited_XZ_ZIP_original_member','archive':archive,'member':ref['member'],'old105_map_git_blob':git(oldraw)}
 rows.append({'name':name,'bytes':len(raw),'sha256':sha(raw),'git_blob':git(raw),'storage':storage,'current_remote_identity':{'host':'desktop','path':info['path'],'version':info['version'],'size':info['size'],'sha256':info['sha256'],'reception':'new normal full file_info plus complete old byte-identical originals; not fresh download'}})
objects={alias:r for r in index['objects'] for alias in r['aliases']};packed={r['name']:r for r in receipt['files']}
for row in plan['missing']:
 name=row['name'];raw=(R/name).read_bytes();obj=objects[name];observed=packed[name]
 need((len(raw),sha(raw))==(row['bytes'],row['sha256'])==(obj['bytes'],obj['sha256'])==(observed['bytes'],observed['sha256']),'packed full original identity')
 rows.append({'name':name,'bytes':len(raw),'sha256':sha(raw),'git_blob':git(raw),'storage':{'kind':'new_missing57_XZ_ZIP_object','archive_git_blob':'a62b9844d669113253ed92c348dbe88fde10cd63','archive_sha256':'1eb4ac1d1fba621b91c274d7657b885df11f9091fb51f6856fde4956114270a5','member':obj['name'],'aliases':obj['aliases']},'current_remote_identity':{'host':'desktop','path':plan['task_root']+'/'+name,'opened_file_stat_integers':observed['stat'],'size':observed['bytes'],'sha256':observed['sha256'],'reception':'completed approved readonly pack full original/alias reads and stable per-file descriptor/path; normal archive streaming'}})
need(len(rows)==105 and len({r['name'] for r in rows})==105 and sum(r['bytes'] for r in rows)==35181602,'complete immutable reconstruction cover')
need({r['name'] for r in rows}=={r['name'] for r in audit['source_inventory']},'same105 independent audit namespace')
quality=load(R/'run_01/quality_measures.json');floors=quality['fixed_floors']['rows'];baseline_margins=[]
for i in range(8):
 for m in range(4):
  d=f(quality['baseline']['contexts'][i]['policy_weighted_quality'][m])-f(floors[i]['policy_law_quality_floor'][m])
  need(d>=0,'current677d baseline respects original95899 kappa');baseline_margins.append(pair(d))
shape=[]
for cohort in ('train_baseline','train_candidate','retained_dev'):
 for i in range(8):
  t=load(R/f'run_01/{cohort}/tree_{i:02d}.json')
  counts={mode:sum(p['mode']==mode for p in t['payloads']) for mode in ('text','image','audio','video')}
  need(all(n==19 for n in counts.values()) and len(t['payloads'])==76,'19 payloads per modality')
  for leaf in t['leaves']:need([t['payloads'][j]['mode'] for j in leaf['payload_ids']]==['text','image','audio','video'],'four-modality leaf binding')
  shape.append({'cohort':cohort,'context_index':i,'payload_counts':counts})
install=load(R/'run_01/fixed55_installation.json');words=load(BASE/'FIXED55_NEW_WORDS.json')
need(install['changes']==words['changes'] and install['words_installed']==install['planned_word_count']==110 and install['requested_pairs']==55 and install['installed'] is True,'fixed110 installation record')
need(install['rejected_pair_indices']==[1,2,16,20,25,34,36,50,52] and install['failed_pairs_keep_original_bias_not_literal_zero'] is True and install['new_inverse_queries']==0 and install['prior_queries_reexecuted'] is False,'nine zero residual pairs retain old bias without inverse')
need(install['status']=='INSTALLED_FIXED110_WORDS_UNVERIFIED_PCM' and install['full_PCM_realization_checked_here'] is False,'installer is not full-realization proof')
admission=load(R/'run_01/baseline_admission.json')
need(admission['passed'] is True and admission['checkpoint_sha256']==audit['checkpoint_incumbent_sha256'] and admission['inverse_calls_so_far']==0 and admission['no_cross_backend_uniform_error_claim'] is True,'recorded fresh baseline admission')
source=(R/'run_01/source.original.py').read_bytes();inp=(R/'run_01/input.original.json').read_bytes()
need(len(source)==75661 and sha(source)=='c2680d7dadce1d75813d95b160e0aa3c9b35e9d477c9f01d03c7b5a566c43147','fixed scientific source')
need(len(inp)==54397 and sha(inp)=='d84eb4c2fc9f1ef8e99e3ec7a2747f241f7ba7ab106e7b60a3a09eadcb6089fc','fixed scientific INPUT')
neg=[]
for a in chunks['attempts']:
 if 'chunk_sha256' not in a['response']:neg.append({'channel':'XZ_binary_read','original':a})
for a in reuse['attempts']:
 if a['result'].get('isError') or 'tool_exception' in a['result']:neg.append({'channel':'current36_file_info','original':a})
need(len(neg)==15 and len(chunks['attempts'])==80 and len(reuse['attempts'])==41,'all15 observed read failures retained')
mapping={'schema':'hepta.fixed55.complete105-lossless-reception-map.v1','complete':True,'host':'desktop','task_root':plan['task_root'],'normal_science_job':'1a291c5a0fa-774e-b2e1','normal_readonly_pack_job':'1a291d88537-774e-b41c','files':sorted(rows,key=lambda r:r['name']),'total_files':105,'total_bytes':35181602,'normal_primary_files':9,'normal_info_and_old_byte_reuse_files':36,'newly_packed_paths':60,'new_pack_unique_objects':57,'archive':receipt['xz'],'raw_ZIP':receipt['archive'],'index_sha256':'c7c02a34125afe9699d37d609085ba8a72d39652fb068211b5b4e5c6b25daaae','same_multi_file_snapshot_atomicity_claimed':False,'new_science_model_codec_execution':False,'source_payload_execution':False,'reconstruction_steps':['Restore nine primary UTF8 Git blobs verbatim.','Restore36 reused objects from fixed UTF8 Git blobs or fixed old XZ/ZIP members; verify each size/SHA.','Verify new XZ whole SHA; bounded single CRC64 stream decodes to fixed raw ZIP.','Verify58 members/CRC/SHA and exact index; map57 objects to60 paths including aliases.','Verify exact105 namespace/every size/SHA; never import/execute archived source.']}
a=save('FULL105_RECONSTRUCTION_MAP.json',mapping)
n=save('READ_NEGATIVE_HISTORY.json',{'schema':'hepta.fixed55.reception-negative-history.v1','original_failures':neg,'original_failures_retained':15,'readonly_retries_only':True,'new_science_or_pack_launches_by_reviewer':0,'ROOT_pack_CREATE_and_old_reception_failures_scope':'separate original ROOT and old64 histories retained, not counted as these15'})
c=save('RECEPTION_CLOSURE_CHECKS.json',{'schema':'hepta.fixed55.reception-closure-checks.v1','passed':True,'checks':checks,'current_remote_file_info_complete':36,'original_primary_reads_complete':9,'packed_originals_complete':60,'scientific_saved_data_checks_separately':844433,'byte_restoration_checks_separately':695,'baseline32_original_kappa_margins':baseline_margins,'per_tree_modality_shape':shape,'saved_baseline_admission':admission,'source_identity':{'bytes':len(source),'sha256':sha(source),'git_blob':git(source)},'input_identity':{'bytes':len(inp),'sha256':sha(inp),'git_blob':git(inp)},'old64_UNKNOWN_HOLD_preserved':True,'atomic_multi_file_snapshot_claimed':False})
print(json.dumps({'passed':True,'checks':checks,'artifacts':[a,n,c]},sort_keys=True))
