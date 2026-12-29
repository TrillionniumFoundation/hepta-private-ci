from pathlib import Path
import ast,hashlib,json,difflib,zipfile
ROOT=Path('/workspace/scratch/29c21622cfa1')
OLD=ROOT/'runtime_hia_numeric_dispatch_profile_v2';NEW=Path(__file__).resolve().parent
REMOTE='/home/qian-qi/work/ndu-numeric-dispatch-profile-29c21622-20261226-v3'
OLDREMOTE='/home/qian-qi/work/ndu-numeric-dispatch-profile-29c21622-20261226-v2'
W=NEW/'worker_v6';H=NEW/'host_profile_v3';OH=OLD/'r2/host_profile_v2r2'
def ref(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def canonical(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)+'\n').encode()
def put(p,b):p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b);assert p.read_bytes()==b;return ref(b)
oldwmf=json.loads((OLD/'worker_v5/SOURCE_MANIFEST.json').read_bytes())
wmf={'schema':oldwmf['schema'],'members':[]};changed=[]
for r in oldwmf['members']:
 n=r['path'];b=(W/n).read_bytes();new={'path':n,**ref(b)};wmf['members'].append(new)
 if new!=r:changed.append({'path':n,'old':r,'new':new})
assert len(wmf['members'])==225 and [x['path'] for x in changed]==['python/worker_ndu.py']
wmfref=put(W/'SOURCE_MANIFEST.json',canonical(wmf))
contract=json.loads((OH/'SCIENTIFIC_CONTRACT.json').read_bytes())
contract.update(actual_entry='V6 exact constructor-hook declarations; all original numerical implementations unchanged',
 execution_worker_source_manifest=wmfref,q_pullback_calls=20,
 constructor_hook_repair={'newly_declared':{'input_owner':1,'head_owner':1,'walsh_initial_owner':1},
 'already_declared':{'readout_owner':1,'learned_core_owner':1},'outer_worker_owner':1,
 'unchanged_numerical_sources':136,'unchanged_main_sources':57,
 'qualifier_owner_restoration_preceded_patch_but_worker_restoration_is_inside_patch':True},
 successful_named_calls_source_derivation=json.loads((NEW/'EXPECTED_CALLS.source_analysis.json').read_bytes()),
 successful_named_call_count_source_derivation=610,
 successful_snapshot_count_source_derivation=211,
 successful_capture_count_source_derivation=1111,
 successful_event_count_source_derivation=322,
 successful_frame_count_source_derivation=1433,
 scientific_price_or_calibrated_tariff_changed=False,
 fixed_initial_branch_scope=json.loads((NEW/'INITIAL_MODE_SCOPE.json').read_bytes()),
 repeated_paid_prefix='V3 repeats the original eight visible input decodes and eight admits; V2 paid20 returns remain separately recorded')
contractref=put(H/'SCIENTIFIC_CONTRACT.json',canonical(contract))
profile=json.loads((OH/'HOST_PROFILE.template.json').read_bytes())
profile['scientific_source_root']=REMOTE+'/source/worker_v6/vendor_science'
profile['accepted_evidence']['group_storage_qualification']['path']=REMOTE+'/source/worker_v6/vendor_science/bindings/PURE8_RESULT.json'
profile['worker_files']['worker_ndu.py']=ref((W/'python/worker_ndu.py').read_bytes())
profile['expected']['numerical_profile']=contractref['sha256']
profileref=put(H/'HOST_PROFILE.template.json',canonical(profile))
plan=json.loads((OH/'HOST_PLAN.json').read_bytes());oldprior=plan['prior_failure']
plan.update(output_parent=REMOTE,execution_output='first_numeric_dispatch_v3',validation_output='artifact_validation_v3',
 worker_source_root=REMOTE+'/source/worker_v6',worker_manifest=wmfref,scientific_contract=contractref,host_profile_template=profileref)
plan['entry']={'path':REMOTE+'/source/worker_v6/python/worker_driver.py','artifact':profile['worker_files']['worker_driver.py']}
plan['stable_ids']['generation']=3;plan['stable_ids']['idempotency_key']='ndu-numeric-worker-N2-first-29c21622-20261226-v3'
plan['runtime_identity_source_inheritance']={'worker_manifest':ref((OLD/'worker_v5/SOURCE_MANIFEST.json').read_bytes()),
 'host_manifest':ref((OH/'SOURCE_MANIFEST.json').read_bytes()),
 'changed_worker_member_only':'python/worker_ndu.py',
 'scientific_host_gate_calls_identity_inheritance_before_dispatch':True,
 'qualification_not_replayed':True,'old_actual_qualification_job':'1a2b5f87867-d253-3a27b'}
f=NEW/'failure_v2/originals';run='runs/475c6e52baa296499514cd4c7d8971faab8994039577dc1f5eb61f33dbc9d3c2/science/'
mapping={'outer':'OUTER_RESULT.json','science_process':run+'PROCESS.json','science_result':run+'RESULT.json','runtime_receipt':'dispatch/RUNTIME_RECEIPT_FIELDS.json','failed_counts':'ACTUAL_COUNTS_FINALLY.json'}
controls={}
for key,name in mapping.items():
 path=run+name if key=='failed_counts' else name
 controls[key]={'path':OLDREMOTE+'/first_numeric_dispatch_v2/'+path,'artifact':ref((f/name).read_bytes())}
plan['prior_failure']={'normal_job_id':'1a2b60c35d3-d253-3a66f','source_commit':'399de25d32f0a66d6cfc26c571f4feb060150fdc','preserved_failed_generation':2,'controls':controls,
 'whole_archive':{'path':OLDREMOTE+'/first_numeric_dispatch_v2/COMPLETE_DISPATCH_EVIDENCE.zip','bytes':29041236,'sha256':'6aec07b2c7d3c6aec95d02c7c38410c7acf21413fd90d24d3475cbd0184bcb44'},
 'ancestor_prior_failure':oldprior,
 'scope':'V2 complete failed prefix and V1 lineage preserved. Generation3 requires new root publication and explicit one-shot authorization; not automatic retry.'}
put(H/'HOST_PLAN.json',canonical(plan))
oldprotocol=(OH/'PROTOCOL.md').read_text()
put(H/'PROTOCOL.md',('''# V3 explicit constructor-hook closure

V2 remains FAILED. Its 20 completed calls (8 observed admits, 8 input decodes,
2 packet admits, 2 missing reads) were recorded and durably acknowledged. The
outer worker_owner failed because input_owner was refused before attempt.
Two further constructors on that same factory path, head_owner and
walsh_initial_owner, were also absent from the original nine-tree qualifier's
operation set. That qualifier restored these owners before installing Patch.

V6 adds exactly those three names and requires all five nested constructor
returns plus the outer worker_owner to occur once on success. The genuine
Meter, original constructors, fee input, one fresh21-node tree,320ticks,20edge
pullbacks and one full22-block VJP are unchanged. No hook or DENY_ALL is bypassed.
All224 other worker members, all136 numerical files and57 main files are exact.
The original initial_mix64-byte CAS member is d5afd26688f980cff80a3e6f5f5ec44f5f0dd70b92d1264c9272d83b634884db.
All eight retained words are strictly in(0,1), and the original mode is
trainable_mixture. This excludes this owner's zero-cell q_initial branch;
it does not qualify legacy_exact or arbitrary mixture endpoints.

The successful normal-parent4+1 qualification is inherited under its original
V5 and hostV2r2 identities. A new source-bound admission checks the full225
member domain,224 unchanged members, exact two worker_ndu replacements and
byte-identical parent environment/production limit functions. This is not a
new qualification run and is not claimed to have used the V6 manifest.

The 600/780/900 wall and425+25 numerical CPU budgets, supervisor60/450,
3GiB worker /4GiB normal memory,6GiB retained,13GiB free and12GiB archive remain
unchanged. Source-derived successful totals610calls/211snapshots/1111captures/
322events/1433frames describe this one-tree caller, not the old9-tree matrix.
Every actual return and failure prefix remains charged and recoverable.
No new science or build is authorized by source preparation.

## Preserved predecessor protocols

'''+oldprotocol).encode())
hmf={'schema':'ndu.numeric-dispatch.host-source.v3','files':{p.relative_to(H).as_posix():ref(p.read_bytes()) for p in sorted(H.rglob('*')) if p.is_file() and p.name!='SOURCE_MANIFEST.json'}}
hmfref=put(H/'SOURCE_MANIFEST.json',canonical(hmf))
pub=json.loads((OLD/'metadata_v2r2/ROOT_PUBLICATION.template.json').read_bytes());pub.update(schema='ndu.numeric-dispatch.root-publication.v3',published_commit='ROOT_ACTUAL_COMMIT',worker_source_commit='ROOT_ACTUAL_COMMIT',source_manifest_sha256=hmfref['sha256'],source_root=REMOTE+'/source/host_profile_v3',worker_source_manifest=wmfref,files={**hmf['files'],'SOURCE_MANIFEST.json':hmfref},actual_artifact_validation_normal='1a2b5f87867-d253-3a27b')
put(NEW/'metadata/ROOT_PUBLICATION.template.json',canonical(pub))
auth=json.loads((OLD/'metadata_v2r2/ROOT_AUTHORIZATION.template.json').read_bytes());auth.update(schema='ndu.numeric-dispatch.root-one-shot-authorization.v3',idempotency_key=plan['stable_ids']['idempotency_key'],generation=3,reconciles_failed_normal_job=plan['prior_failure']['normal_job_id'],source_manifest_sha256=hmfref['sha256'])
qresult=OLD/'actual_v2r2/originals/runtime_identity_qualification_v2r2/RESULT.json'
assert ref(qresult.read_bytes())=={'bytes':2134,'sha256':'597056ae5e70d571200586126d68364ae15dfc45be3d45cdf935bed47fc7d014'}
q=json.loads(qresult.read_bytes());assert q.get('result',{}).get('pure_cases')==4
auth['runtime_identity_qualification']={'normal_job_id':'1a2b5f87867-d253-3a27b','result':ref(qresult.read_bytes())}
put(NEW/'metadata/ROOT_AUTHORIZATION.template.json',canonical(auth))
request=json.loads((OLD/'metadata_v2r2/NORMAL_SCIENTIFIC_REQUEST.template.json').read_bytes());request['args'][1]=REMOTE+'/source/host_profile_v3/run_dispatch.py';request['args'][request['args'].index('--source-manifest-sha256')+1]=hmfref['sha256'];request['args'][request['args'].index('--publication')+1]=REMOTE+'/ROOT_DISPATCH_PUBLICATION.json';request['args'][request['args'].index('--authorization')+1]=REMOTE+'/ROOT_DISPATCH_AUTHORIZATION.json';request['idempotency_key']=plan['stable_ids']['idempotency_key']
put(NEW/'metadata/NORMAL_SCIENTIFIC_REQUEST.template.json',canonical(request))
files={p.relative_to(NEW).as_posix():ref(p.read_bytes()) for folder in (W,H) for p in sorted(folder.rglob('*')) if p.is_file()}
put(NEW/'PREPARATION_MANIFEST.json',canonical({'schema':'ndu.numeric-hook.source-preparation.v3','files':files}))
compiled=[]
for n in files:
 if n.endswith('.py'):compile(ast.parse((NEW/n).read_bytes(),filename=n),n,'exec');compiled.append(n)
patch=[];deltas=[]
for prefix,a,b in [('worker',OLD/'worker_v5',W),('host',OH,H)]:
 for pth in sorted(b.rglob('*')):
  if not pth.is_file():continue
  n=pth.relative_to(b).as_posix();before=(a/n).read_bytes() if (a/n).exists() else b'';after=pth.read_bytes()
  if before!=after:
   deltas.append({'scope':prefix,'name':n,'old':None if not before else ref(before),'new':ref(after)})
   if n.endswith(('.py','.json','.md')):patch.extend(difflib.unified_diff(before.decode().splitlines(True),after.decode().splitlines(True),fromfile=prefix+'_v2/'+n,tofile=prefix+'_v3/'+n))
put(NEW/'MINIMAL_REVISION.patch',''.join(patch).encode())
static={'passed':True,'AST_only_files':compiled,'candidate_imports':0,'scientific_calls':0,'worker_delta':changed,'deltas':deltas,'worker_manifest':wmfref,'host_manifest':hmfref,'original_science_manifest':ref((W/'vendor_science/SOURCE_MANIFEST.json').read_bytes())}
put(NEW/'STATIC_SOURCE_REVIEW.json',canonical(static))
zpath=NEW/'SOURCE_PREPARATION.zip'
with zipfile.ZipFile(zpath,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
 for n in files:z.write(NEW/n,n)
 z.write(NEW/'PREPARATION_MANIFEST.json','PREPARATION_MANIFEST.json')
with zipfile.ZipFile(zpath) as z:
 assert z.testzip() is None
 for n,v in files.items():assert ref(z.read(n))==v
put(NEW/'SOURCE_PACKAGE_IDENTITY.json',canonical({'zip':ref(zpath.read_bytes()),'source_members':len(files),'host_manifest':hmfref,'worker_manifest':wmfref,'AST_only_files':len(compiled),'scientific_calls':0}))
print(json.dumps({'zip':ref(zpath.read_bytes()),'source_members':len(files),'host_manifest':hmfref,'worker_manifest':wmfref,'AST':len(compiled)}))
