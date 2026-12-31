import hashlib,json,pathlib,subprocess,time,sys
base=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/durable_state_transport_v1')
out=base/'routing/owned_manager_release_v1';out.mkdir(exist_ok=False)
record=json.loads((base/'routing/collect_reconcile_v2/stdout.json').read_bytes())['result']
assert record['request_id']=='ndu-ca8ebade3ce1-durable-20261229-v1' and record['account']=='sunfo' and record['provider']=='colab'
key=record['provision_key'];assert key=='hc-3c792510a85d14879ac8a7aa7625e61c0eecd3e9'
assert record['outcome']['compute_succeeded'] is True
assert record['receipts']['run']['cloud_execution_stopped'] is True
for stage in ['allocate','bind','release']:
 r=record['receipts'][stage]
 assert r['key']==key and r['owned_runtime'] is True
assert record['receipts']['release']['owned_kernel'] is True
assert record['receipts']['release']['kernel_id']==record['receipts']['bind']['kernel_id']
for item in record['outputs']['files']:
 raw=pathlib.Path(item['path']).read_bytes();assert len(raw)==item['bytes'] and hashlib.sha256(raw).hexdigest()==item['sha256']
entry=pathlib.Path('/home/qian-qi/.local/bin/hepta-colab-account')
assert hashlib.sha256(entry.read_bytes()).hexdigest()=='0046bc9967c8ffa320f22e46bf5627fb139393827dbcfb2b19ffc87285d3175e'
argv=[str(entry),'sunfo','manage','release','--key',key]
(out/'INVOCATION.json').write_text(json.dumps({'argv':argv,'scope':'Official original-key manager release; no new allocate, bind, execution, auth change, or router-state edit.','ownership_evidence':'../collect_reconcile_v2/stdout.json'},indent=2)+'\n')
(out/'RUNNER.py').write_text(sys.orig_argv[sys.orig_argv.index('-c')+1])
start=time.monotonic();timed=False
with (out/'stdout.json').open('xb') as so,(out/'stderr.log').open('xb') as se:
 try:p=subprocess.run(argv,stdout=so,stderr=se,timeout=150);status=p.returncode
 except subprocess.TimeoutExpired:timed=True;status=124
receipt={'exit_code':status,'elapsed_seconds':time.monotonic()-start,'timed_out':timed,'request_id':record['request_id'],'provision_key':key,'entry_sha256':hashlib.sha256(entry.read_bytes()).hexdigest()}
for n in ['stdout.json','stderr.log']:
 b=(out/n).read_bytes();receipt[n]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
(out/'RECEIPT.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt))
raise SystemExit(status)
