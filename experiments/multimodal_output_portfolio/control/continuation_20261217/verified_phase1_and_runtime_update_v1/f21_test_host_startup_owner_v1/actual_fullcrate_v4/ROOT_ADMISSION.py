import pathlib,subprocess,hashlib,json,os
root=pathlib.Path('/home/qian-qi/HeptaRuntimeTasks/ndu-supervisor-gates-722d2987-v1/agentd-startup')
pins=[{"bytes":16727,"git_blob":"e99254f4f62a9adf2bacd85736240f3687fcfd6c","path":"codex-rs/hepta-agentd/src/test_support.rs","sha256":"5d7f0ee8bf8e5e1ce6090e404fd567e732e79e71d66e898af93f1d496dcbc0a8"},{"bytes":10753,"git_blob":"0086f8bc93e26f1cbb54156a117cdc4abab55a8b","path":"codex-rs/hepta-agentd/src/test_support_startup_tests.rs","sha256":"23dc9153bb37770ab92ea43ae77a3596b47c171b5ec47fd5e79d831b7b835c8a"},{"bytes":13425,"git_blob":"515dfec7c198890178e1f4c65ed1effe0dfe77fe","path":"codex-rs/hepta-agentd/src/compaction_checkpoint_host.rs","sha256":"d7d236334629b59b0cb26746fee8ec8aafe933cc0e5383982f5038304b0842df"},{"path":"codex-rs/.config/nextest.toml","bytes":6039,"sha256":"532d5c245f737a6562c87e4393b9ae9e71b8534966bb2e06003d7b9f4361a31f","git_blob":"5ed8019bb491db9a4522d7168ee975620cb43285"}]
def git(*a):
 p=subprocess.run(['git',*a],cwd=root,env=dict(os.environ,GIT_NO_LAZY_FETCH='1'),stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=10)
 assert p.returncode==0;return p.stdout.decode()
assert git('rev-parse','HEAD').strip()=='bccc7c778b4a8625b5634ccf80d7df28e77b1ab8'
# The exact additional path is reserved runtime coordination metadata, confirmed by the file API.
# Its contents are neither accessed nor modified; it is not a tracked build input.
assert git('status','--porcelain=v1','--untracked-files=all')==' M codex-rs/.config/nextest.toml\n M codex-rs/hepta-agentd/src/compaction_checkpoint_host.rs\n M codex-rs/hepta-agentd/src/test_support.rs\n M codex-rs/hepta-agentd/src/test_support_startup_tests.rs\n?? codex-rs/.config/.hepta-lock-fc1d1b87c64cac8ec8b64d5a\n'
for row in pins:
 raw=(root/row['path']).read_bytes()
 assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256']
cli=pathlib.Path('/home/qian-qi/HeptaRuntimeTasks/ndu-supervisor-gates-722d2987-v1/repo/codex-rs/target/debug/codex')
assert cli.stat().st_size==1457120488
digest=hashlib.sha256()
with cli.open('rb') as stream:
 for block in iter(lambda:stream.read(1048576),b''):digest.update(block)
assert digest.hexdigest()=='8ea27ae489c17af8941e2345fe98a5af1171611d5020a9609edeee945210b0ec'
print(json.dumps({'normal_source_admission':True,'published_source_commit':'63f9244ba11143fa54192c003119209b1c6dd8b0','checkout_base':'bccc7c778b4a8625b5634ccf80d7df28e77b1ab8','exact_published_four_file_delta':True,'original_nextest_contract':True}),flush=True)
os.chdir(root/'codex-rs')
os.execv('/home/qian-qi/.cargo/bin/just',['just','test','-p','codex-hepta-agentd','--test-threads','4'])
