from pathlib import Path
import base64,datetime,hashlib,json,os,re,shutil,subprocess,sys,time
root=Path('/home/qian-qi/work/chain-checkpoint-c28-final-ed6d')
ev=root.parent/'chain-checkpoint-c28-final-ed6d-evidence'
old_ev=root.parent/'chain-checkpoint-c27-ed6d-evidence'
diag_ev=root.parent/'chain-journal-diagnostic-ed6d-evidence'
source=json.loads((ev/'source-commit.json').read_text())
base=source['parents'][0]; checkpoint=source['sha']
assert base=='789696240ca79e80c703f76a939fa8a83385c29a'
sys.dont_write_bytecode=True
sys.path.insert(0,str(root/'scripts/ci'))
import check_pq_current_source_successor_v28 as s
def git(*args,env=None,input=None): return subprocess.check_output(['git',*args],cwd=root,env=env,input=input)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def save(name,value):(ev/name).write_text(json.dumps(value,indent=2,sort_keys=True)+'\n')
assert git('rev-parse','HEAD').decode().strip()==checkpoint
assert not git('status','--porcelain')
assert not (ev/'metadata-commit.json').exists()
validated=json.loads((ev/'source-validation.json').read_text())
assert len(validated)==10 and all(x['returncode']==0 and x['tested_source_commit']==checkpoint and x['tested_source_tree']==source['tree'] for x in validated)
for x in validated: assert sha(Path(x['log_path']).read_bytes())==x['log_sha256']
v={x['name']:x for x in validated}
assert v['source-crate-tests']['rust_harness_counts']=={'passed':90,'failed':0,'ignored':0}
assert v['source-crate-tests']['standalone_fork_pass_markers']==1
assert v['source-v28-negative-controls']['python_unittest_counts']==['44']
assert v['source-boundary-negative-controls']['python_unittest_counts']==['191']
assert 'test result: ok. 15 passed' in (ev/'source-crate-tests.log').read_text()
subprocess.run(['bash','scripts/project-preflight.sh','--dev'],cwd=root,check=True)
historical=[
 (old_ev/'baseline-cold-recovery.log','history/c27/baseline-cold-recovery.log','4a8f2334745716e49c4b69fe83512df2f1f7aabb21ed0cd151b9cd1e39063bd2'),
 (old_ev/'source-crate-tests.log','history/prior-c28/source-crate-tests.log','19282c86c661102fef470c82b2425bad2efedcafb0d8b9b2c75ae445824d3f5d'),
 (old_ev/'source-journal-failure-isolated.log','history/prior-c28/source-journal-failure-isolated.log','ed5879592228403dca5601fe189d9ef791abf6fe13e7ac2e2f91fb12f4271f55'),
 (old_ev/'source-crate-repeat-after-failure.log','history/prior-c28/source-crate-repeat-after-failure.log','f0feb0b86f952d7ef93494a843087f94042c56bdc1e29c108b917d0d5659e6c5'),
 (diag_ev/'library-01.log','history/diagnostic/library-01.log','f5182d3e1c6acff7ec8c03ffad909c7e07033f3e80a9cd054c38e04760e4de8c'),
 (diag_ev/'diagnostic.patch','history/diagnostic/diagnostic.patch','3df733d65aea31aaffbb93a04101667c2f74598df42427a9fe9d22dca24b0b86'),
 (diag_ev/'candidate_fix/targeted-before.log','history/owner-drop/targeted-before.log','5732c102cb747a8f79920e822bc41a689a271e090d637bae82aaede226607e60'),
 (diag_ev/'candidate_fix/fork-unguarded-negative.log','history/owner-drop/fork-unguarded-negative.log','ae363b04e053e71e1066c81747c1905c8ad89e32e7affcb3ad99fdefdc02680f'),
 (diag_ev/'raii_fix/early-error-without-drop-negative.log','history/raii/early-error-without-drop-negative.log','83d36696788c969928fc701d5977d65ffe839d57957e62f5ed18b7445fd1b400')
]
historical_rows=[]
for src,dest,want in historical:
 raw=src.read_bytes();assert sha(raw)==want,str(src)
 target=ev/dest;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
 historical_rows.append({'source_path':str(src),'bundled_path':dest,'sha256':want,'bytes':len(raw)})
save('HISTORICAL_LOG_IDENTITIES.json',historical_rows)
prior_raw=[]
for _,module in s.PRIOR_VERSIONS: prior_raw.extend(((root/module.MANIFEST).read_bytes(),(root/module.REVIEW_LEDGER).read_bytes()))
assert len(prior_raw)==52
prior=s.strict_json(prior_raw[-2]);prior_review=s.strict_json(prior_raw[-1])
predecessor=s.strict_json((root/s.original.REL_MANIFEST).read_bytes())
manifest=json.loads(json.dumps(prior));review=json.loads(json.dumps(prior_review))
manifest['schema']=s.SCHEMA;manifest['previous_v27']=s.PREVIOUS_V27
review['schema']=s.REVIEW_SCHEMA
for obj in (manifest,review):
 obj['reviewed_source_commit']=checkpoint;obj['reviewed_source_tree']=source['tree']
receipts={}
common_limit=('Local Linux defensive functional/source-identity evidence only. No original private-corpus execution, '
              'independent production approval, model benefit, cryptographic qualification, rollout or activation is claimed.')
def add(key,scope,commit,log,observation,source_state='committed',limits=common_limit):
 raw=(ev/log).read_bytes() if log else None
 rec={'kind':'actual-test-log-digest' if log else 'manual-static-delta-review','scope':scope,
      'tested_source_commit':commit if source_state=='committed' else None,
      'log_sha256':sha(raw) if raw is not None else None,'observation':(('Base source '+str(commit)+'; '+source_state+'. ') if source_state!='committed' else '')+observation,'limitations':limits}
 identity=s.sha(s.canonical(rec));review['receipt_index'][identity]=rec
 receipts[key]={'scope':scope,'sha256':identity}
old_source='b0e4002dcdc7274b67ccb2c98a410d47d1390f75'
add('baseline','C27 original cold recovery baseline on exact published source',base,'history/c27/baseline-cold-recovery.log',
 'Original cold_recovery exits 101: 14 passed, one impossible_external_count error-classification expectation failed. '
 'This baseline is retained under its original source identity.')
add('prior_failure','Prior unpublished C28 source first crate attempt',old_source,'history/prior-c28/source-crate-tests.log',
 'The first crate attempt exits 101: 45 unit tests passed and journal_truncation_and_byte_edit_fail_closed failed. '
 'The original assertion did not print the actual error; later targets did not run.')
add('prior_isolated','Prior unpublished C28 isolated unit observation',old_source,'history/prior-c28/source-journal-failure-isolated.log',
 'The unchanged journal truncation/byte-edit unit passes 1/1 when run alone. This does not identify the descriptor holder.')
add('prior_rerun','Prior unpublished C28 unchanged-source whole-crate rerun',old_source,'history/prior-c28/source-crate-repeat-after-failure.log',
 'The original whole-crate command passes 88 tests on the prior source. This historical rerun did not repair the subsequently reproduced lock-lifetime failure.')
add('diagnostic','Independent original parallel-library failure with actual error preserved',old_source,'history/diagnostic/library-01.log',
 'The first bounded diagnostic run reproduces 45 passed and one failed, with Io at lock authority namespace, errno 11 / WouldBlock. '
 'Only diagnostic printing changed; original InvalidLog acceptance condition remained intact.',
 source_state='uncommitted diagnostic-only overlay; patch SHA256 3df733d65aea31aaffbb93a04101667c2f74598df42427a9fe9d22dca24b0b86',
 limits=common_limit+' The exact descriptor-holding process was not identified; a specific subprocess inheritance path is not claimed as fully traced.')
add('alias_red','Deterministic retained-descriptor lifetime regression before production fix',old_source,'history/owner-drop/targeted-before.log',
 'The retained-alias regression fails against the original production lock lifetime, preserving the actual WouldBlock failure.',
 source_state='uncommitted regression-only overlay; exact source and patch retained in journal lifecycle evidence')
add('fork_red','PID-guard removal negative control',old_source,'history/owner-drop/fork-unguarded-negative.log',
 'A real isolated single-threaded fork control fails after temporarily removing the acquisition-PID condition: child destruction permits opening the live parent namespace. The guarded source was restored.',
 source_state='temporary negative-control overlay, not final committed source')
add('early_red','RAII destructor removal negative control',old_source,'history/raii/early-error-without-drop-negative.log',
 'The constructor-validation early-return control deterministically fails with WouldBlock after temporarily removing the private guard destructor. Final guard bytes were restored.',
 source_state='temporary negative-control overlay, not final committed source')
add('crate','Final C28 checkpoint crate on its exact committed RAII source',checkpoint,'source-crate-tests.log',
 'One original cargo test --locked -p trnm-checkpoint-store invocation passes 90 Rust harness tests with zero failures or ignored tests, including cold_recovery 15/15. '
 'The separate harness-free Unix fork_drop_owner executable also prints its PASS marker and exits successfully. '
 'This run includes deterministic retained-alias, constructor validation-error and original truncation/byte-edit controls.',
 limits=common_limit+' Solaris alias controls are cfg-excluded and the non-Unix fork entry is NOT_RUN; no cross-platform pass is inferred.')
add('fmt','Final C28 checkpoint crate rustfmt check',checkpoint,'source-fmt.log',
 'cargo fmt --check -p trnm-checkpoint-store exits zero.')
add('clippy','Final C28 checkpoint crate strict Clippy',checkpoint,'source-clippy.log',
 'cargo clippy --locked -p trnm-checkpoint-store --all-targets --all-features -- -D warnings exits zero.')
add('cargo_graph','Final C28 locked Cargo graph identity',checkpoint,'source-cargo-metadata.log',
 'cargo metadata --locked --format-version 1 --no-deps exits zero; complete graph JSON is retained. Cargo.lock is unchanged.')
add('successor','Final C28 finite source and historical metadata negative controls',checkpoint,'source-v28-negative-controls.log',
 'All 44 named V28 tests pass, including immutable prior envelopes, fixed donors, row integrity and preserved refusal flags.')
add('boundary','Final C28 original project publication boundary negative controls',checkpoint,'source-boundary-negative-controls.log',
 'All 191 project-boundary tests pass, including V28 partial markers, unsupported future versions, current source-parent identity, exact two-file metadata child and inventory omissions.')
add('review','Bounded independent integration review of final RAII source and finite C28 continuation',checkpoint,None,
 'The integrating agent reviewed the frozen complete patch and RAII delta. A successful namespace lock is immediately held by a private PID-aware guard covering all later construction returns and normal destruction. '
 'Existing serialization and acceptance checks are unchanged. The C28 continuation preserves 52 historical envelopes, covers nine changed source paths, adds three newly reviewed paths, binds five fixed donors and reaches 835 cumulative entries.',
 source_state='manual review of exact matching source blobs before source construction',
 limits=common_limit+' This is a bounded functional review, not authenticated external approval. The source inventory names the future metadata file; no complete pon-node/native build at the source-only checkpoint is claimed.')
lib='trillionnium/crates/trnm-checkpoint-store/src/lib.rs'
cold='trillionnium/crates/trnm-checkpoint-store/tests/cold_recovery.rs'
cargo='trillionnium/crates/trnm-checkpoint-store/Cargo.toml'
fork='trillionnium/crates/trnm-checkpoint-store/tests/fork_drop_owner.rs'
notes={
lib:'Reject impossible external pinned lengths with checked multiplication and the extra bounded-read byte before path or lock access. Preserve internal replay/adoption classifications. Immediately own each successful namespace lock with a private PID-aware RAII guard through constructor errors and normal destruction. Retain live-owner exclusion and original InvalidLog acceptance; add alias and early-error controls plus diagnostic output. No fork serving/ownership-transfer API is introduced.',
cold:'Keep the original impossible-count classification and byte-preservation assertions. Add the absent-parent control requiring InvalidConfig before filesystem creation; do not weaken expectations.',
cargo:'Register only the isolated harness=false fork_drop_owner integration executable, keeping the existing dependency graph and lockfile.',
fork:'Use a separate single-threaded Unix executable for a real fork. Inherited child destruction must preserve a live parent lock; parent destruction must permit reopen. Bound waiting to five seconds and retain explicit non-Unix NOT_RUN behavior.',
s.INVENTORY_PATH:'Regenerate the exact existing native source renderer to add the future V28 manifest and new fork regression pathname. No placeholder metadata or full native build at the incomplete source-only checkpoint is claimed.',
'scripts/ci/check_pq_current_source_successor_v28.py':'Add a finite explicit C27 successor with nine current delta paths, three new coverage paths, five fixed donors and 835 cumulative reviewed entries. Preserve prior raw envelopes, refusal flags, unique source parent and exact metadata child.',
'scripts/ci/test_pq_current_source_successor_v28.py':'Retain all earlier raw envelopes and exercise V28 row/donor integrity, fixed cardinalities, unchanged historical receipts, qualification refusals and isolated Git ancestry fixtures. Synthetic tests do not establish production acceptance.',
'scripts/ci/project_boundary.py':'Select explicit V28 only when all markers exist. Preserve older contracts and reject V29+, stale source/index, wrong current ancestry, extra metadata-child paths, missing inventory bytes and qualification promotion.',
'scripts/ci/test_project_boundary.py':'Add V28 controls for every nonempty partial marker subset, immutable V27 metadata, exact source/child ancestry, missing new fork inventory and read-only behavior. Keep the unknown-future control at unsupported V29.'
}
assert set(notes)==set(s.CURRENT_DELTA_PATHS) and len(notes)==9
for path in sorted(s.CURRENT_DELTA_PATHS):
 old_blob=predecessor['pinned_blobs'].get(path)
 new_blob=git('rev-parse',checkpoint+':'+path).decode().strip()
 keys=['review','successor','boundary']
 if path in (lib,cold,cargo,fork):keys+=['crate','fmt','clippy','cargo_graph']
 if path in (lib,cold):keys+=['baseline','prior_failure','prior_isolated','prior_rerun','diagnostic']
 if path==lib:keys+=['alias_red','fork_red','early_red']
 if path==fork:keys+=['fork_red']
 row={'path':path,'old_blob':old_blob,'new_blob':new_blob,'origin_commit':checkpoint,
      'source_diff_sha256':s.sha(s.source_diff_bytes(root,path,checkpoint)),
      'review_scope':'current-source-identity-and-bounded-review','review_notes':notes[path],
      'validation_receipts':[receipts[k] for k in keys]}
 category='source_advancements' if path in predecessor['pinned_blobs'] else 'new_coverage_paths'
 other='new_coverage_paths' if category=='source_advancements' else 'source_advancements'
 assert path not in manifest[other]
 review['rows'][path]=row
 manifest[category][path]={'old_blob':old_blob,'new_blob':new_blob,'review_row_sha256':s.sha(s.canonical(row))}
used={r['sha256'] for row in review['rows'].values() for r in row['validation_receipts']}
review['receipt_index']={k:v for k,v in review['receipt_index'].items() if k in used}
manifest['review_ledger_sha256']=s.sha(s.canonical(review))
manifest['current_delta_sha256']=s.sha(s.canonical(s.delta_map(prior,manifest)))
s.validate_successor(predecessor,*prior_raw,manifest,review,manifest['current_delta_sha256'])
assert len(s.path_blob_roster(manifest))==835
assert all(v is False for v in manifest['qualification'].values())
for path in (s.MANIFEST,s.REVIEW_LEDGER):assert not (root/path).exists()
(root/s.MANIFEST).write_bytes(s.canonical(manifest))
(root/s.REVIEW_LEDGER).write_bytes(s.canonical(review))
subprocess.run(['git','add','--',s.MANIFEST,s.REVIEW_LEDGER],cwd=root,check=True)
assert set(git('diff','--cached','--name-only','-z').decode().split('\0'))-{''}=={s.MANIFEST,s.REVIEW_LEDGER}
gate_rows=[]
def gate(name,argv,input=None,expected=0):
 t=time.monotonic();started=datetime.datetime.now(datetime.timezone.utc).isoformat()
 print(json.dumps({'started':name,'utc':started}),flush=True)
 with (ev/(name+'.log')).open('wb') as out:p=subprocess.run(argv,cwd=root,input=input,stdout=out,stderr=subprocess.STDOUT)
 raw=(ev/(name+'.log')).read_bytes()
 row={'name':name,'argv':argv,'cwd':str(root),'returncode':p.returncode,'duration_seconds':time.monotonic()-t,
      'started_utc':started,'log_sha256':sha(raw),'log_bytes':len(raw),'head':git('rev-parse','HEAD').decode().strip(),
      'log_format':'combined stdout/stderr in actual pipe order'}
 gate_rows.append(row);save('metadata-validation.json',gate_rows)
 print(json.dumps({**row,'tail':raw[-2000:].decode(errors='replace')}),flush=True)
 assert p.returncode==expected,(name,raw[-4000:])
 return raw
gate('metadata-index-original-precommit',['bash','.githooks/pre-commit'])
tree=git('write-tree').decode().strip()
ident=source['author'];epoch=ident['epoch']
env=os.environ.copy()
for who in ('AUTHOR','COMMITTER'):
 env['GIT_'+who+'_NAME']=ident['name'];env['GIT_'+who+'_EMAIL']=ident['email'];env['GIT_'+who+'_DATE']='@'+str(epoch)+' +0000'
message=('Bind C28 checkpoint lifetime fixes to exact source evidence\n\n'
 'Preserve all 52 historical manifest and review envelopes byte for byte.\n'
 'Bind nine changed source paths and 835 cumulative reviewed entries to\n'
 'the exact C27 child containing checkpoint bounds and PID-aware RAII locks.\n'
 'Record the exact committed-source 90-test run and isolated fork result,\n'
 'while retaining original failures and intermediate candidate identities.\n'
 'Keep every production and migration qualification flag false.\n')
tip=git('commit-tree',tree,'-p',checkpoint,env=env,input=message.encode()).decode().strip()
raw=git('cat-file','commit',tip)
headers,body=raw.split(b'\n\n',1)
assert len(headers.splitlines())==4 and body==message.encode()
assert headers.splitlines()[0]==('tree '+tree).encode()
assert headers.splitlines()[1]==('parent '+checkpoint).encode()
assert all(line.endswith((str(epoch)+' +0000').encode()) for line in headers.splitlines()[2:])
subprocess.run(['git','update-ref','refs/heads/fix/chain-checkpoint-c28-final-ed6d',tip,checkpoint],cwd=root,check=True)
(ev/'metadata-commit.raw').write_bytes(raw)
meta={'sha':tip,'tree':tree,'parents':[checkpoint],'author':ident,'committer':ident,'message':message,
      'raw_commit_sha256':sha(raw),'paths':[s.MANIFEST,s.REVIEW_LEDGER]}
save('metadata-commit.json',meta)
assert not git('status','--porcelain')
gate('metadata-child-original-precommit',['bash','.githooks/pre-commit'])
update=('refs/heads/fix/chain-checkpoint-c28-final-ed6d '+tip+' refs/heads/feature/chain-native-cluster-review-20261227-f83 '+base+'\n').encode()
gate('metadata-child-original-prepush',['bash','.githooks/pre-push','origin','https://github.com/TrillionniumFoundation/Trillionnium-Chain.git'],update)
check_raw=gate('metadata-child-v28-structure',['/usr/bin/python3','-B',str(root/'scripts/ci/check_pq_current_source_successor_v28.py'),
 '--root',str(root),'--expected-head',tip,'--expected-tree',tree,
 '--expected-manifest-sha256',sha((root/s.MANIFEST).read_bytes()),
 '--expected-review-sha256',sha((root/s.REVIEW_LEDGER).read_bytes()),
 '--expected-current-delta-sha256',manifest['current_delta_sha256'],'--structure-only'])
checked=json.loads(check_raw)
assert checked['status']=='PASS_STRUCTURAL_CURRENT_SOURCE_HOLD_NO_GO'
gate('metadata-child-dev-preflight',['bash','scripts/project-preflight.sh','--dev'])
gate('metadata-child-diff-check',['git','diff','--check',base,tip])
assert git('rev-list','--parents','-n','1',checkpoint).decode().split()==[checkpoint,base]
assert git('rev-list','--parents','-n','1',tip).decode().split()==[tip,checkpoint]
assert set(git('diff','--name-only','-z',base,checkpoint).decode().split('\0'))-{''}==set(s.CURRENT_DELTA_PATHS)
assert set(git('diff','--name-only','-z',checkpoint,tip).decode().split('\0'))-{''}=={s.MANIFEST,s.REVIEW_LEDGER}
for _,module in s.PRIOR_VERSIONS:
 for path in (module.MANIFEST,module.REVIEW_LEDGER):assert git('show',base+':'+path)==(root/path).read_bytes()
assert not git('status','--porcelain')
identity={'base_head':base,'source_commit':checkpoint,'source_tree':source['tree'],'metadata_commit':tip,'metadata_tree':tree,
 'source_delta_paths':sorted(s.CURRENT_DELTA_PATHS),'metadata_paths':[s.MANIFEST,s.REVIEW_LEDGER],
 'manifest_sha256':sha((root/s.MANIFEST).read_bytes()),'review_sha256':sha((root/s.REVIEW_LEDGER).read_bytes()),
 'current_delta_sha256':manifest['current_delta_sha256'],'prior_metadata_files_unchanged':52,
 'cumulative_reviewed_entries':835,'new_coverage_paths':3,'fixed_donors':5,'source_controls_passed':44,
 'project_boundary_tests_passed':191,'checkpoint_crate_tests_passed':90,'checkpoint_crate_tests_ignored':0,
 'standalone_unix_fork_probe_passed':True,'cold_recovery_tests_passed':15,'whole_crate_invocations_on_final_source':1,
 'source_and_metadata_identity_utc':ident['date'],'source_and_metadata_identity_epoch':epoch,
 'source_only_was_not_published':True,'production_activation':False,'whole_chain_pq_qualified':False,
 'full_original_private_validator_executed':False,'remote_pushed':False,'status':checked['status']}
save('C28_FINAL_IDENTITY.json',identity)
for record in (source,meta):
 for path in record['paths']:
  target=ev/('final-source-files' if record is source else 'final-metadata-files')/path
  target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(git('show',record['sha']+':'+path))
(ev/'C28-combined.patch').write_bytes(git('diff','--binary','--full-index','--no-ext-diff','--no-renames',base,tip))
subprocess.run(['git','bundle','create',str(ev/'C28-publication.bundle'),base+'..HEAD'],cwd=root,check=True)
print(json.dumps({'complete':True,'identity':identity,'bundle_sha256':sha((ev/'C28-publication.bundle').read_bytes())}),flush=True)
