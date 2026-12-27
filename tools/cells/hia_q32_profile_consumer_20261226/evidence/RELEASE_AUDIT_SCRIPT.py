import hashlib,json,pathlib,sqlite3,sys,time
root=pathlib.Path('/home/qq/hepta-q32-profile-consumer-3aaa-20261226');out=root/'qualification-v1';previous=pathlib.Path('/home/qq/hepta-q32-consumer-3aaa-20261226');cfg=json.loads((previous/'qualification-v2/OPERATOR_CONFIG.json').read_text());report=json.loads((out/'RESULT.json').read_text());assert report['passed']
events=[json.loads(s) for s in (out/'TRANSPORT_EVENTS.jsonl').read_text().splitlines()]
responses=[e for e in events if e['phase']=='response' and e['label'].startswith('native/')]
assert len(responses)==9
sys.path.insert(0,str(previous/'hepta'))
from hepta.hia_agent_contract import installation_manifest
from hepta.hia_agent_service import HIAAgentService
from hepta.hia_agent_store import AgentRejected
assert installation_manifest()==cfg['installation'];service=HIAAgentService(cfg['state_root']);checks=[];start=time.monotonic_ns()
try:
 for event in responses:
  observation=json.loads(event['stdout_utf8']);lease=observation['lease']
  try:service.invoke_lease(lease,'plasticity_delta',[4294967296]*4+[-9223372036854775808,9223372036854775807])
  except AgentRejected as error:
   assert error.code=='E_HIA_LEASE';checks.append({'case':event['label'],'lease':lease,'actual_error':error.code,'native_invocation_observed':False})
  else:raise AssertionError('released lease remained executable')
 snapshot=service.inspect_slot(cfg['slot'])
finally:service.close()
db=sqlite3.connect('file:'+str(pathlib.Path(cfg['journal_root'])/'operations.sqlite')+'?mode=ro',uri=True)
try:
 journal=[]
 for event in responses:
  observation=json.loads(event['stdout_utf8']);row=db.execute('SELECT request,phase,detail FROM operations WHERE id=?',(observation['request_id'],)).fetchone();assert row and row[1]=='complete';assert json.loads(row[2])==observation;journal.append({'request_id':observation['request_id'],'raw_columns':row})
finally:db.close()
result={'schema':'hepta.q32.profile-consumer-release-audit.v1','passed':True,'checks':checks,'slot_snapshot':snapshot,'consumer_journal_rows':journal,'wall_ns':str(time.monotonic_ns()-start),'native_execution_during_release_checks':0}
raw=(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n').encode();(out/'RELEASE_AUDIT.json').write_bytes(raw)
print(json.dumps({'passed':True,'leases_checked':len(checks),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'wall_ns':result['wall_ns']}))
for p in sorted(out.iterdir()):
 if p.is_file():print(json.dumps({'file':p.name,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}))
