from pathlib import Path
import hashlib
import json

ROOT = Path('/home/agent/ndu-r399-root-v14')
DATA = ROOT / 'connectors20_review'
checks = []
def check(value, label):
    checks.append({'name':label,'passed':bool(value)})
    if not value:
        raise AssertionError(label)
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def git(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def read(name):
    return json.loads((DATA/name).read_text())
before_raw = (ROOT/'canonical_routing23_review/AFTER_REMAINING.compact.json').read_bytes()
check(git(before_raw)=='67031dc38d2f4658d8eca46f57cd9c8f92b885fe','accepted parent Git OID')
check(before_raw==(DATA/'PREVIOUS_REMAINING_1688.compact.json').read_bytes(),'exact complete parent bytes')
after_raw=(DATA/'PROPOSED_REMAINING_1668.compact.json').read_bytes()
check(git(after_raw)=='b9fda70f1e3a1641e4962fbb4e08c011e92ffec7','remaining Git OID')
check(len(after_raw)==288863 and sha(after_raw)=='efd625d04e90f4de08800420c1b934f147e7d07aa8741746ada2966674679532','remaining full pin')
before,after=json.loads(before_raw),json.loads(after_raw)
manifest=read('CANONICAL_SOURCE_MANIFEST.json')
ledger={r['path']:r for r in read('READ_LEDGER.json')}
paths={r['path'] for r in manifest}
check(len(manifest)==len(paths)==20 and paths==set(ledger),'20 distinct same populations')
check(len(before)==1688 and len(after)==1668,'exact counts')
check(after==[r for r in before if r['path'] not in paths],'ordered subtraction with all original fields')
total_bytes=total_lines=total_ranges=0
for row in manifest:
    name=row['path'];raw=(DATA/row['source_member']).read_bytes();lines=len(raw.splitlines())
    check(row['source_member']=='canonical/'+name,name+' exact source member')
    check(len(raw)==row['size'] and git(raw)==row['sha'] and sha(raw)==row['sha256'],name+' full original source identity')
    check(next(r for r in before if r['path']==name)=={k:row[k] for k in ('path','sha','size','cargo_package_root')},name+' original remaining membership')
    entry=ledger[name]
    check(entry['canonical_blob']==row['sha'] and entry['lines']==lines==row['lines'] and entry['status']=='FULL_EOF_SOURCE_ONLY',name+' semantic ledger')
    cursor=1
    for start,end in entry['ranges']:
        check(start==cursor and start<=end<=lines,name+' contiguous source range')
        cursor=end+1;total_ranges+=1
    check(cursor==lines+1,name+' complete EOF')
    note=(DATA/entry['semantic_note_member']).read_text()
    check(note.startswith('# '+name) and len(note)>50,name+' named semantic note')
    for kind in ('canonical','current'):
        response=read('receipts/'+kind+'/'+name+'.json')
        value=response['structuredContent']
        check(not response.get('isError') and value['content'].encode()==raw and value['sha']==git(raw),name+' '+kind+' complete original response')
    check(row['current_ref']=='1dcf16b1e5c05787ab189c563d4bf74d0392bbef' and row['current_same'] is True and row['current_oid']==git(raw) and row['current_bytes']==len(raw) and row['current_sha256']==sha(raw),name+' fixed current join')
    total_bytes+=len(raw);total_lines+=lines
for row in read('SUPPORT_SCOPE.json'):
    name=row['path'];raw=(DATA/'support'/name).read_bytes();response=read('receipts/support/'+name+'.json')
    check(len(raw)==row['bytes'] and sha(raw)==row['sha256'] and git(raw)==row['sha'],name+' support source pin')
    check(not response.get('isError') and response['structuredContent']['content'].encode()==raw and response['structuredContent']['sha']==git(raw),name+' complete support retrieval')
    check(row['credit']==0,name+' support adds zero credit')
check((total_bytes,total_lines,total_ranges)==(154962,4446,26),'aggregate source population')
result={'schema':'hepta.canonical-connectors20-root-acceptance.v1','status':'ACCEPTED_SOURCE_AUDIT','baseline':'85f378d4738b655294ff3b31647a2817ba87232c','peer_packet':'886f2c0a5094a17c77dee740a1e332d6cda0bc87','accepted_before':2210,'accepted_delta':20,'accepted_after':2230,'total':3898,'remaining_after':1668,'remaining_blob':git(after_raw),'source_bytes':total_bytes,'source_lines':total_lines,'current_ref':'1dcf16b1e5c05787ab189c563d4bf74d0392bbef','current_same':20,'runtime_tests':0,'root_semantic_scope':'All 20 peer notes and actual pagination/auth/cache/cancellation caller sections. Source-only counterexamples, no observed live credential leak or running-resource incident.','open_findings':['Repeated directory cursors','Detached app-list child loads','Captured cache scope differs from fresh per-page auth','Directory cache concurrent replacement/invalid reader deletion'],'checks':checks}
(ROOT/'R399_CONNECTORS20_ROOT_ACCEPTANCE.json').write_text(json.dumps(result,sort_keys=True)+'\n')
print(json.dumps({k:v for k,v in result.items() if k!='checks'}))
print(json.dumps({'checks':len(checks),'passed':True}))
