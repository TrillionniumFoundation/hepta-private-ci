import sys
w=base/'step155/fixed154'

a=base/'step149-originals/restore'
s=w/'source'
review=base/'review-step11'
tmp=w/'tmp'
o=base/'isolated-ossl-02/trnm-pq-provider-3.5.9.11dTBdq5/install'
ossl=o/'bin/openssl'
h='025d702440db4b11d6a1b482bd50a43a8bc4cf018fc907b9d149f3aa64a2e58a'
assert pin(ossl.read_bytes())==h
os.environ.update(OPENSSL_DIR=str(o),OPENSSL_STATIC='1',TRNM_PQ_OPENSSL=str(ossl),TRNM_PQ_OPENSSL_SHA256=h,TRNM_PQ_OPENSSL_VERSION='3.5.9',OPENSSL_CONF='/dev/null',OPENSSL_MODULES=str(o/'lib/ossl-modules'))
print('provider',run(str(ossl),'version'),flush=True)
def room():
 free=shutil.disk_usage(base).free
 print('space',free,time.strftime('%FT%TZ',time.gmtime()),flush=True)
 assert free>22*2**30
room()
os.environ.update(PATH=str(Path.home()/'.cargo/bin')+':'+os.environ['PATH'],PYTHONDONTWRITEBYTECODE='1',RUSTUP_OFFLINE='1',CARGO_HOME=str(Path.home()/'.cargo'),CARGO_TARGET_DIR=str(w/'artifacts'),CARGO_NET_OFFLINE='true',GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='file',GIT_OPTIONAL_LOCKS='0',CARGO_TERM_COLOR='never',CARGO_INCREMENTAL='0',CARGO_PROFILE_DEV_DEBUG='0',CARGO_PROFILE_TEST_DEBUG='0',CARGO_BUILD_JOBS='1',TMPDIR=str(tmp),TMP=str(tmp),TEMP=str(tmp))
def git(*args):return run('git',*args,cwd=s).strip()
def check():
 tree=git('write-tree','--missing-ok')
 present=missing=0
 for line in run('git','ls-files','-s','-z',cwd=s).split('\0')[:-1]:
  idx,name=line.split('\t',1)
  mode,h,slot=idx.split()
  p=s/name
  assert slot=='0'
  if not p.exists() and not p.is_symlink():
   assert name.startswith('evidence/'),name
   missing+=1;continue
  b=os.fsencode(os.readlink(p))if p.is_symlink()else p.read_bytes()
  assert ('120000' if p.is_symlink() else '100755' if p.stat().st_mode&0o111 else '100644')==mode,name
  assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==h,name
  present+=1
 print('tree',tree,present,missing,flush=True)
 assert (present,missing)==(5694,36222)
 return tree
commit='5e401b0dd3417c2e7327b1ddb0ee524d76de1b24';candidate='c4f720be7cbc23de6bd12b678e5031e045597cc2'
import tempfile,re
rec=(w/'verified.json').read_bytes()
assert pin(rec)=='fdab6e1cba12b328b0c6b23c1052047a191c1fbaa6ec96c3083ad2053dec1ccb'
inv=json.loads(rec)
assert inv['elf_count']==389 and inv['commit']==commit and inv['tree']==candidate and inv['provider']==h
assert check()==candidate
assert pin((w/'ledger.jsonl').read_bytes())==inv['ledger']
assert pin((s/'trillionnium/Cargo.lock').read_bytes())=='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e'
vault=w/'verified_programs'
new=w/'conformance196'
assert new.resolve()==new and new.stat().st_mode&0o777==0o700 and sorted(f.name for f in new.iterdir())==['roster.json']
def exact(path,item):
 assert path.is_file() and os.access(path,os.X_OK) and not path.is_symlink() and path.stat().st_size==item['bytes']and pin(path.read_bytes())==item['sha256']
cli=w/'artifacts/debug/trnm-pon-node'
exact(cli,inv['cli'])
exact(vault/'trnm-pon-node',inv['cli'])


run_id='r1'
out=new/run_id
out.mkdir(mode=0o700)
raw=(new/'roster.json').read_bytes()
assert pin(raw)=='66a2c69b4fc68a080fc3c756ce452cd8f4fb501a59e61d7d8d92074b17111b2f'
roster=json.loads(raw)
selections=[["tpq1_evp_interop","artifact_publication",0],["tpq1_evp_interop","data_custody",0],["tpq1_evp_interop","evaluation_receipt",0],["tpq1_evp_interop","model_release",0],["tpq1_evp_interop","peer_identity",0],["tpq1_evp_interop","transaction",0],["pq_openssl_native","adapter_and_direct_evp_interoperate_on_the_same_native_frame",0],["pq_openssl_native","all_six_purposes_use_actual_native_sign_and_verify",0],["hepta_handoff_pq","real_pq_signature_and_bounded_canonical_wire_round_trip",0],["hepta_handoff_pq","pin_lifetime_generation_and_revocation_are_freshly_enforced",0],["hepta_handoff_pq","trusted_context_ingress_rechecks_clock_after_mldsa",0],["pcb1_release_interop","two_evaluation_receipts_and_model_release_read_back_as_one_pcb1",0],["pcr1_custody_interop","data_custody_signed_last_chunk_reads_back_after_journal_reopen",0],["pq3_quota_authority","actual_dual_pq_quota_conserves_escrow_fee_nonce_and_consumer_identity",0],["pq4_task_authority","actual_two_state_owners_charge_two_proofs_and_retain_four_bounded_witness_leaves",0],["pq5_task_renewal","actual_two_state_owners_charge_two_proofs_and_retain_five_bounded_witness_leaves",0],["pq5_task_renewal","requester_only_renewal_is_cold_valid_but_awaits_new_source_and_preserves_past_output",0],["pq_account_owner","pqg1_native_import_preserves_nonces_all_four_liabilities_and_original_m06_transfers",0],["pq_account_owner","rust_qtx1_matches_original_python_wire_signature_identity_and_exact_fee",0],["pq_application_migration_v6","npq6_anchored_claim_preserves_obligations_rotates_and_cold_reopens",0],["pq_application_migration_v6","anchored_npq6_history_replays_across_rotation_and_reward_maturity",1],["pq_migration_inventory","fixed_admitted_checkpoint_keeps_inventory_across_forks_reorg_and_cold_open",0],["pq_cell_cli","original_release_cli_pq_fetch_checks_auth_before_cache_or_marker",0],["pq_parent_cli","ordinary_create_recovers_real_parent_and_resume_keeps_original_campaign_and_pins",0],["pq_parent_cli","ordinary_paired_tls_and_history_observe_one_actual_node_without_plaintext_native_fallback",0],["pq_parent_npq6_cli","ordinary_npq6_create_recovers_signed_account_parent_and_cold_resume_retains_epoch",0],["pq_parent_npq6_cli","ordinary_npq6_witness_selection_dispatches_account_packet_without_owner_downgrade",0],["pq_tls_cli","ordinary_binary_pq_tls_serve_dispatches_original_node_and_preserves_replay_after_exit",0]]
assert len(selections)==28 and sum(x[2]for x in selections)==1
seen=set();logs={};records=[]
for i,(name,case,ignored)in enumerate(selections):
 item=roster[name];key=item['exe'];desc=inv['harness'][key]
 assert desc['target']==[item['crate'],'test',name] and desc['sha256']==item['sha256']
 assert (case+': test')in item['all'].splitlines()
 assert ((case+': test')in item['ignored'].splitlines())==bool(ignored)
 assert (name,case)not in seen;seen.add((name,case))
 path=vault/key;exact(path,desc);exact(cli,inv['cli'])
 args=['--exact',case,'--test-threads=1','--nocapture']+(['--ignored']if ignored else [])
 print('begin',i,name,time.strftime('%FT%TZ',time.gmtime()),flush=True)
 with tempfile.TemporaryDirectory(dir=tmp)as t:
  start=time.monotonic_ns()
  try:
   q=subprocess.run([str(path),*args],cwd=s/'trillionnium/crates'/item['crate'],env={**os.environ,'TMPDIR':t,'TMP':t,'TEMP':t},stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=740)
   code=q.returncode;b=q.stdout
  except subprocess.TimeoutExpired as err:code='timeout';b=err.stdout or b''
  elapsed=time.monotonic_ns()-start
 exact(path,desc);exact(cli,inv['cli'])
 with (out/(str(i)+'.log')).open('xb')as f:f.write(b)
 ok=code==0 and b.count(b'test result: ok. 1 passed;')==1 and case.encode()in b
 row=dict(index=i,name=name,case=case,ignored=ignored,exe_hash=desc['sha256'],code=code,sha256=pin(b),bytes=len(b),passed=ok,elapsed_ns=elapsed)
 with (out/'attempts.jsonl').open('a')as f:f.write(json.dumps(row,sort_keys=True)+'\n')
 records.append(row)
 print('status',i,code,ok,len(b),pin(b),time.strftime('%FT%TZ',time.gmtime()),flush=True)
assert check()==candidate
b=(out/'attempts.jsonl').read_bytes()
print('terminal',len(b),pin(b),sum(x['passed']for x in records),len(records),flush=True)
