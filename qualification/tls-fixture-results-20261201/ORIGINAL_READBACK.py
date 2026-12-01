import hashlib,json,pathlib,re,sys,time,urllib.request,zipfile
req=json.load(sys.stdin);root=pathlib.Path('/tmp/hepta-tls-original-artifacts-46550340697-d965');root.mkdir(exist_ok=False)
t=time.perf_counter();summary={}
for item in req['artifacts']:
 name=item['platform'];raw=urllib.request.urlopen(item['url'],timeout=90).read(100000)
 if len(raw)!=item['bytes'] or hashlib.sha256(raw).hexdigest()!=item['sha256']:raise RuntimeError('archive identity '+name)
 archive=root/(name+'.zip');archive.write_bytes(raw);(root/(name+'_WORKFLOW.log')).write_text(item['log'])
 with zipfile.ZipFile(archive) as z:
  names=z.namelist()
  if len(names)!=len(set(names)) or len(names)!=15 or sum(x.file_size for x in z.infolist())>2000000:raise RuntimeError('archive bounds')
  if any(pathlib.PurePosixPath(n).is_absolute() or '..' in pathlib.PurePosixPath(n).parts or n.endswith('/') for n in names):raise RuntimeError('archive paths')
  manifest=json.loads(z.read('MANIFEST.json'))
  if set(manifest)!=set(names)-{'MANIFEST.json'}:raise RuntimeError('manifest coverage')
  for n,pin in manifest.items():
   b=z.read(n)
   if len(b)!=pin['bytes'] or hashlib.sha256(b).hexdigest()!=pin['sha256']:raise RuntimeError('manifest entry '+n)
  source=json.loads(z.read('SOURCE.json'));execution=json.loads(z.read('EXECUTION.json'));tooling=json.loads(z.read('TOOLING_SOURCE.json'))
  if source['commit']!='5bb433bbd561d595d4543648a2862bd04360c6f2' or source['tree']!='8639f3b7b3cd51fc9c596728af38cf767d89b772':raise RuntimeError('source commit/tree')
  if source['machine']!=item['machine']:raise RuntimeError('platform architecture')
  if z.read('SOURCE_BEFORE.rs')!=req['fixed_source'].encode() or z.read('SOURCE_AFTER.rs')!=req['fixed_source'].encode():raise RuntimeError('source differs from published candidate')
  if z.read('FINAL_DIFF.patch') or not tooling['source_unchanged'] or tooling['changed_paths'] or tooling['tests_after_fix_or_format']:raise RuntimeError('tooling source gate')
  if execution['status']!='completed' or len(execution['commands'])!=4 or any(c['exit_code'] for c in execution['commands']):raise RuntimeError('execution')
  test=z.read('logs/http-client-tests.log').decode()
  count=re.search(r'Summary.*?(\d+) tests run: (\d+) passed, (\d+) skipped',test)
  if not count or tuple(map(int,count.groups()))!=(item['tests'],item['tests'],0):raise RuntimeError('test count')
  proxy=[line for line in test.splitlines() if 'posts_to_token_origin_through_tls_intercepting_proxy_with_custom_ca_bundle' in line]
  if len(proxy)!=1 or 'PASS' not in proxy[0]:raise RuntimeError('original proxy case')
  summary[name]=dict(archive_bytes=len(raw),archive_sha256=hashlib.sha256(raw).hexdigest(),members=len(names),manifest_entries=len(manifest),source=source,execution=execution,tooling=tooling,tests_passed=item['tests'],tests_skipped=0,proxy_test=proxy[0],workflow_log_bytes=len(item['log'].encode()),workflow_log_sha256=hashlib.sha256(item['log'].encode()).hexdigest())
result=dict(artifacts=summary,model_rerun=False,readback_wall_seconds=time.perf_counter()-t,whole_prior_arm_bazel_not_rerun=True)
(root/'READBACK.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps(result,indent=2),flush=True)
