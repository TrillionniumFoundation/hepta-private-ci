from pathlib import Path
import hashlib,json,subprocess,os,time,sys
root=Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261207-rust')
out=Path('/home/qian-qi/hepta-cell-closure-ca1a-memory-observation-gate-20261208-v1')
out.mkdir(mode=0o700)
expected=json.loads("{\"codex-rs/hepta-agentd/src/cognitive_current_cut_host.rs\":\"cf1eedd05bdab6535d71c3fed6e278fbf590aa1ad46a6470e6dbe0f96e1e1185\",\"codex-rs/hepta-agentd/src/cognitive_current_cut_host_tests.rs\":\"70785a7383eb59908cd0678e6bd898415726b270f7e88ac5d9ad886a3af96fe6\",\"codex-rs/hepta-agentd/src/cognitive_current_cut_policy_source.rs\":\"889bbabceb92c5463db90a4a98332eb7e938b4b418f9d2c95de6ba04ce48e1f6\",\"codex-rs/hepta-agentd/src/cognitive_current_cut_policy_source_tests.rs\":\"4c96411bb2bbcebade034bda77a5d7d2bc412726c5e9d08d81c14c7d6b2679b9\",\"codex-rs/hepta-agentd/src/lib.rs\":\"a651fa3fa42086ef04bcf9f586836d5e53606440bb5c86786c195fbed6d92326\",\"codex-rs/hepta-agentd/src/source_memory_observation.rs\":\"ecdc41d15db6944df072744542b00a95abbf8456242be68cbaea06b1b271bfd7\",\"codex-rs/hepta-agentd/src/source_memory_observation_tests.rs\":\"f5de10e7cd3118b8bd795a0c5999f62324936e5cdd150bb0f2ed8d3a5ec437e4\",\"codex-rs/hepta-agentd/src/source_memory_raw.rs\":\"4d195b4e111696498e03c0301fb527205c5ec19328c0fd1c1601d8f41cc07ae8\",\"codex-rs/hepta-agentd/tests/prospective_archival_ips.rs\":\"e33c36752725b56490c81250e5a2dca63a5627466ed36e6d30fc206d42245676\",\"codex-rs/hepta-agentd/tests/support/prospective_archive.rs\":\"58f9456fb9c28e91069bc38dbd0f5750a3147afa311f84ab47ce06de0aebb8a1\",\"codex-rs/hepta-neuron/src/lib.rs\":\"44ab4993665fed2937705949fa5ea37484fa6a2a98d0ef92da73a220dd7e329d\",\"codex-rs/hepta-neuron/src/cell_capsule_container.rs\":\"70c59485fc35df049e50e6d0810d026cf96d5001136994884b3a78a614554755\",\"codex-rs/hepta-neuron/tests/cell_capsule_container.rs\":\"f8e5d6afde920d6372eeb8ed8c3505df2c8a0c083b96d22aee383ac5813ed037\"}")
for name,sha in expected.items(): assert hashlib.sha256((root/name).read_bytes()).hexdigest()==sha,name
def snapshot():
 result={}
 for crate in sorted((root/'codex-rs').glob('hepta-*')):
  if not crate.is_dir(): continue
  for p in sorted(crate.rglob('*')):
   if not p.is_file() or p.is_symlink() or any(v in ('target','__pycache__','.git') for v in p.parts): continue
   result[p.relative_to(root).as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
 for name in ['justfile','scripts/run-nextest.py','scripts/format.py','scripts/just-shell.py','codex-rs/Cargo.toml','codex-rs/Cargo.lock','codex-rs/.config/nextest.toml','codex-rs/rust-toolchain.toml']:
  result[name]=hashlib.sha256((root/name).read_bytes()).hexdigest()
 return result
pre=snapshot()
(out/'SOURCE-BEFORE.json').write_text(json.dumps(pre,sort_keys=True,indent=2)+'\n')
for name in expected:
 dest=out/'as-tested'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((root/name).read_bytes())
env=os.environ.copy()
env.update(PATH='/home/qian-qi/.cargo/bin:/usr/local/bin:/usr/bin:/bin',CARGO_BUILD_JOBS='2',CARGO_NET_OFFLINE='true',HEPTA_MEMORY_ARTIFACT_ORIGINALS='/home/qian-qi/hepta-cell-closure-ca1a-memory-artifact-originals-20261208-v1',HEPTA_MEMORY_QUERY_ORIGINALS='/home/qian-qi/hepta-cell-closure-ca1a-memory-query-originals-20261208-v1',HEPTA_B73_ORIGINALS='/home/qian-qi/hgp-ca1a-native-v1')
base=['/home/qian-qi/.cargo/bin/just','test','-p','codex-hepta-agentd','--retries','0']
commands=[base,base+['--run-ignored','only','--success-output','immediate','-E','test(source_memory_observation::tests::original_queries_keep_unknown_risk_and_actual_policy_distribution)'],base+['--test','prospective_archival_ips','--run-ignored','only','--success-output','immediate']]
records=[]
for index,argv in enumerate(commands):
 began=time.perf_counter_ns()
 with (out/f'TEST-{index}.stdout').open('wb') as stdout,(out/f'TEST-{index}.stderr').open('wb') as stderr:
  p=subprocess.run(argv,cwd=root/'codex-rs',env=env,stdout=stdout,stderr=stderr)
 record={'argv':argv,'returncode':p.returncode,'wall_ns':time.perf_counter_ns()-began}
 records.append(record);(out/f'TEST-{index}.json').write_text(json.dumps(record,sort_keys=True)+'\n')
 print(json.dumps(record,sort_keys=True),flush=True)
 if p.returncode: break
post=snapshot();(out/'SOURCE-AFTER.json').write_text(json.dumps(post,sort_keys=True,indent=2)+'\n')
result={'schema':'hepta.native-memory-observation-joint-gate.v1','commands':records,'source_files':len(pre),'source_unchanged':pre==post,'counter_scope':{'whole_package_model_forwards':None,'whole_package_program_executions':None,'whole_package_training':None,'new_scientific_independent_cases':0,'new_memory_observation_test':{'new_memory_forecasts':0,'new_candidate_programs':0,'new_fits':0,'original_queries':8,'original_forecasts':32},'archival_test':'Reads original signed events and replays numerical IPS; no new environment execution.'},'result':'PASS' if len(records)==3 and all(r['returncode']==0 for r in records) and pre==post else 'FAILED'}
(out/'RESULT.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps(result,sort_keys=True),flush=True)
sys.exit(0 if result['result']=='PASS' else 1)

