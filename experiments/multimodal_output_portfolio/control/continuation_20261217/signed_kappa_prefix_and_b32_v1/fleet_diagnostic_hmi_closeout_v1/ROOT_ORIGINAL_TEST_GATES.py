import hashlib,json,os,pathlib,subprocess,sys
root=pathlib.Path('/home/qian-qi/HeptaRuntimeTasks/ndu-supervisor-gates-722d2987-v1/agentd-f30-current-main')
pins=[{"path":"codex-rs/.config/nextest.toml","bytes":6039,"sha256":"532d5c245f737a6562c87e4393b9ae9e71b8534966bb2e06003d7b9f4361a31f","git_blob":"5ed8019bb491db9a4522d7168ee975620cb43285"},{"path":"codex-rs/hepta-agentd/src/compaction_checkpoint_host.rs","bytes":13425,"sha256":"d7d236334629b59b0cb26746fee8ec8aafe933cc0e5383982f5038304b0842df","git_blob":"515dfec7c198890178e1f4c65ed1effe0dfe77fe"},{"path":"codex-rs/hepta-agentd/src/test_support.rs","bytes":16727,"sha256":"5d7f0ee8bf8e5e1ce6090e404fd567e732e79e71d66e898af93f1d496dcbc0a8","git_blob":"e99254f4f62a9adf2bacd85736240f3687fcfd6c"},{"path":"codex-rs/hepta-agentd/src/test_support_startup_tests.rs","bytes":10753,"sha256":"23dc9153bb37770ab92ea43ae77a3596b47c171b5ec47fd5e79d831b7b835c8a","git_blob":"0086f8bc93e26f1cbb54156a117cdc4abab55a8b"},{"path":"codex-rs/hepta-agentd/tests/bounded_health_diagnostic_tests.rs","bytes":1693,"sha256":"f5321c03cba164b8a6c5f24a8a854587886611bde50e7fa0777b2429e3a953be","git_blob":"917e66099cbf3d03bd93465e62516097de2159fa"},{"path":"codex-rs/hepta-agentd/tests/five_agent_rolling_upgrade.rs","bytes":32839,"sha256":"33b8a4d77bea533a578777662d8a7ed95198bd23f47148be0e195b00bb14d821","git_blob":"681d51d98676afb8a27903507f8686479f89ef6b"},{"path":"codex-rs/hepta-agentd/tests/support/bounded_health_diagnostic.rs","bytes":454,"sha256":"140ce5f44cc03f6ff1a33073726a16a964bf15cabb79ba1b610474daea43f332","git_blob":"e8313b7bca4e46454de6f3943f476ae12587e964"},{"path":"codex-rs/hepta-codex-adapter/BUILD.bazel","bytes":484,"sha256":"1696f63f6b94c13a739fb5d385c44a3368e5a113b2d21a6f4782427be61d4453","git_blob":"5fb001993dd1d918edfdbbf54318c9bc589f7050"},{"path":"codex-rs/hepta-codex-adapter/examples/hmi_jsonl.rs","bytes":9354,"sha256":"daf8fd38d2dbfa6281a9c6da9cc82fd480bcbd39127ee8a9a3599b52f3862c93","git_blob":"1b70729b4b3b8c8a63080ba74f367ab1fe1bcc7b"},{"path":"codex-rs/hepta-codex-adapter/examples/hmi_jsonl_support/closeout.rs","bytes":833,"sha256":"77f91d9ef6fc5b218ebebb87661d5a15aa26468708ad90646e92c888a41a17b2","git_blob":"6eb2555b5cf95f4a449d6f9bd67e5fad98fc78f5"},{"path":"codex-rs/hepta-codex-adapter/tests/hmi_jsonl_closeout.rs","bytes":2248,"sha256":"755c8b54d40fa157d1c81255a9b4c8a0e3440174a53507bf12ec2f23a7f494d6","git_blob":"76851b60b33cdc8296f0c43319f3b13bd1bc3936"}]
cli_pin={"path":"/home/qian-qi/HeptaRuntimeTasks/ndu-supervisor-gates-722d2987-v1/repo/codex-rs/target/debug/codex","bytes":1457120584,"sha256":"a2e55bea4d48aa507a24954a3180e5c6b736fe8539a4471aaeb1c215ee4d45a5"}
env=dict(os.environ,CARGO_BUILD_JOBS='4',CARGO_TARGET_DIR='/home/qian-qi/HeptaRuntimeTasks/ndu-supervisor-gates-722d2987-v1/repo/codex-rs/target',GIT_NO_LAZY_FETCH='1')
def git(*args):
 r=subprocess.run(['/usr/bin/git','-C',str(root),*args],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,timeout=20)
 return r.stdout.decode()
def admit():
 assert git('rev-parse','HEAD').strip()=='dd25ea192c1be82044066706d38d894f74865ee6'
 assert sorted(x[3:] for x in git('status','--porcelain=v1','--untracked-files=all').splitlines())==sorted(x['path'] for x in pins)
 for row in pins:
  data=(root/row['path']).read_bytes()
  assert len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256']
 cli=pathlib.Path(cli_pin['path']);assert cli.stat().st_size==cli_pin['bytes'];digest=hashlib.sha256()
 with cli.open('rb') as stream:
  for block in iter(lambda:stream.read(1048576),b''):digest.update(block)
 assert digest.hexdigest()==cli_pin['sha256']
admit()
print(json.dumps({'normal_admission':True,'composition':'DD25 + exact F21 four files + F30 seven formatted files','source_pins':pins,'source_built_cli':cli_pin,'existing_nextest_retries_deadlines_and_groups_unchanged':True}),flush=True)
results=[]
for package in ['codex-hepta-agentd','codex-hepta-codex-adapter']:
 cmd=['/home/qian-qi/.cargo/bin/just','test','-p',package,'--test-threads','4']
 print(json.dumps({'command':cmd,'state':'starting'}),flush=True)
 result=subprocess.run(cmd,cwd=root/'codex-rs',env=env)
 results.append({'command':cmd,'exit_code':result.returncode})
 print(json.dumps(results[-1]),flush=True)
admit()
print(json.dumps({'normal_completion':True,'results':results,'source_and_cli_postimages_equal':True,'all_requested_crate_tests_passed':all(r['exit_code']==0 for r in results)}),flush=True)
sys.exit(0 if all(r['exit_code']==0 for r in results) else 1)
