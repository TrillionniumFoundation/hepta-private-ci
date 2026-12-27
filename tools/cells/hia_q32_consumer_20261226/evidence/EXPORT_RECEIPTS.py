import hashlib,json,pathlib,sqlite3,sys
root=pathlib.Path('/home/qq/hepta-q32-consumer-3aaa-20261226')
out=root/'qualification-v2'
sys.path.insert(0,str(root/'hepta'))
from hepta.hia_agent_contract import installation_manifest
from hepta.hia_agent_service import HIAAgentService
report=json.loads((out/'RESULT.json').read_text())
assert report['passed'] and installation_manifest()==report['installation']
refs={}
for event in map(json.loads,(out/'SERVICE_EVENTS.jsonl').read_text().splitlines()):
    if event['phase']=='response' and event['tool'] in ('hia_context','hia_verify','hia_emit','hia_evaluate','hia_adopt'):
        for key,value in event['response']['result'].items():
            if (key.endswith('_receipt') or key in ('full_cost_ledger','measurements')) and isinstance(value,dict) and set(value)=={'id','sha256','uri'}:
                refs[key+'/'+value['id']]=value
service=HIAAgentService(out/'state')
receipt={'schema':'hepta.q32.private-consumer-receipt-export.v1','installation':installation_manifest(),'export_native_invocations':0,'artifacts':[]}
try:
    for label,ref in sorted(refs.items()):
        reply=service.call('hia_read',{'catalog_sha256':report['installation']['catalog_sha256'],'artifact':ref,'max_bytes':65536})
        assert reply['status']=='completed'
        page=reply['result'];assert page['artifact']==ref and page['encoding']=='utf8' and page['next_cursor'] is None
        raw=page['content'].encode();assert hashlib.sha256(raw).hexdigest()==ref['sha256']
        receipt['artifacts'].append({'label':label,'artifact':ref,'raw_utf8':page['content']})
finally:
    service.close()
receipt['journals']=[]
for folder in ('journal','budget-journal'):
    db=sqlite3.connect('file:'+str(out/folder/'operations.sqlite')+'?mode=ro',uri=True)
    try:
        receipt['journals'].append({'name':folder,'config':db.execute('SELECT * FROM config').fetchall(),'operations':db.execute('SELECT * FROM operations ORDER BY id').fetchall()})
    finally:db.close()
raw=(json.dumps(receipt,sort_keys=True,separators=(',',':'))+'\n').encode()
(out/'ARTIFACT_RECEIPTS.json').write_bytes(raw)
print(json.dumps({'path':str(out/'ARTIFACT_RECEIPTS.json'),'artifacts':len(receipt['artifacts']),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'journals':[{ 'name':r['name'],'phases':[v[2] for v in r['operations']]} for r in receipt['journals']]}))
