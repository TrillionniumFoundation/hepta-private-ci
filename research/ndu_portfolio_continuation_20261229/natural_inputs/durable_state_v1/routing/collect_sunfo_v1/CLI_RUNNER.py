import hashlib,json,pathlib,subprocess,sys,time
p=json.load(sys.stdin)
root=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/durable_state_transport_v1')
out=root/'routing'/p['phase'];out.mkdir(parents=True,exist_ok=False)
for name,digest in {'source.py':'3952df304d489cd852eb740f81b868628a3cdd3137d232c6709d7182e52c8d69','SOURCE_FREEZE.json':'a296b2e8c36f0a40bdad20008d17e82e1f8c7a11f8a41ee4bcfda7555a17f95a'}.items():assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest
argv=p['argv'];assert argv[0]=='/home/qian-qi/.local/bin/hepta-compute'
(out/'INVOCATION.json').write_text(json.dumps({'argv':argv},indent=2)+'\n')
(out/'CLI_RUNNER.py').write_text(sys.orig_argv[sys.orig_argv.index('-c')+1])
start=time.monotonic();timed=False
with (out/'stdout.json').open('xb') as so,(out/'stderr.log').open('xb') as se:
 try:q=subprocess.run(argv,stdout=so,stderr=se,timeout=p['timeout']);code=q.returncode
 except subprocess.TimeoutExpired:code=124;timed=True
rec={'phase':p['phase'],'argv':argv,'exit_code':code,'timed_out':timed,'elapsed_seconds':time.monotonic()-start}
for name in ('stdout.json','stderr.log'):
 b=(out/name).read_bytes();rec[name]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
(out/'RECEIPT.json').write_text(json.dumps(rec,indent=2)+'\n')
print(json.dumps(rec),flush=True)
raise SystemExit(code)
