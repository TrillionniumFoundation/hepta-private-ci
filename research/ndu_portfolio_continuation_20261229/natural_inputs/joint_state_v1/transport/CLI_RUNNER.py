import hashlib,json,pathlib,subprocess,sys,time
p=json.load(sys.stdin)
root=pathlib.Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/joint_state_public_transport_v2")
out=root/'routing'/p['phase'];out.mkdir(parents=True,exist_ok=False)
for name,digest in {'source.py':'09f88dd186ea33ee20fde9cc7e346536efed6423c24bf7b6f54ebd92594552ed','TRANSPORT_FREEZE.json':'5239317f131156d2c912d006bc087c927d87c33d2670a895346877be3ead01b6'}.items():
 assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest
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
