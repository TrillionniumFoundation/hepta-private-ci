"""ROOT byte/JSON reception only; no candidate or scientific execution."""
import base64,hashlib,json
from pathlib import Path
ROOT=Path('/tmp/hepta-ndu-root-20261218-recovered')
P=json.loads((ROOT/'phase13_partial_root_packet.json').read_text());D=json.loads(P['delivery']);F=P['files'];C=[]
def ck(n,b):C.append({'name':n,'pass':bool(b)})
def ident(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}
rb=F['receipt'].encode();r=json.loads(rb);s=json.loads(F['status']);cursor=0;joined=[]
for pin in D['raw_chunks']:
 raw=F['raw_chunk_'+str(pin['index'])].encode();ck('raw chunk git '+str(pin['index']),ident(raw)['git_blob']==pin['git_blob'])
 o=json.loads(raw);b=base64.b64decode(o['data_base64'],validate=True)
 ck('chunk hash '+str(pin['index']),hashlib.sha256(b).hexdigest()==o['chunk_sha256']==pin['chunk_sha256'])
 ck('chunk contiguous '+str(pin['index']),o['offset']==pin['offset']==cursor and o['next_offset']==pin['next_offset']==cursor+len(b))
 ck('chunk source '+str(pin['index']),o['path']==D['receipt']['path'] and o['version']==D['receipt']['version'] and o['size']==D['receipt']['bytes'] and o['eof']==(o['next_offset']==o['size']))
 cursor=o['next_offset'];joined.append(b)
ck('receipt exact raw reconstruction',b''.join(joined)==rb and cursor==205869)
ck('receipt pinned identity',ident(rb)=={k:D['receipt'][k] for k in ['bytes','sha256','git_blob']})
ck('status original git',ident(F['status'].encode())['git_blob']==D['status_git'])
ck('normal success terminal',s['job_id']==D['job_id']=='1a28b16762b-774e-6628' and s['state']=='succeeded' and s['exit_code']==0 and s['terminal_publication_confirmed'] is True and s['output_complete'] is True and s['output_durable'] is True and not s['timed_out'] and not s['cancelled'])
ck('normal logs complete',s['log_bytes']['stdout']['stored']==s['log_bytes']['stdout']['seen']==len(rb) and s['log_bytes']['stderr']['stored']==0 and s['log_truncated']=={'stderr':False,'stdout':False})
base=str(Path(D['receipt']['path']).parent)+'/';actual={}
for i,pin in enumerate(D['raw_multiple']):
 raw=F['raw_multiple_'+str(i)].encode();ck('raw multiple git '+str(i),ident(raw)['git_blob']==pin['git_blob']);o=json.loads(raw)
 ck('batch not truncated '+str(i),o['truncated'] is False and len(o['files'])==16)
 for f in o['files']:
  ck('unique original '+f['path'],f['path'].startswith(base) and f['path'][len(base):] not in actual and f['eof'] is True);actual[f['path'][len(base):]]=f
ev={e['path']:e for e in r['evidence']}
for p in D['received_originals']:
 path=p['path'];raw=F['original:'+path].encode();o=actual[path]
 ck(path+':independent original bytes',raw==o['text'].encode() and ident(raw)=={k:p[k] for k in ['bytes','sha256','git_blob']} and o['size']==len(raw) and o['sha256']==p['sha256'] and o['version']==p['version'])
 ck(path+':producer identity',ev[path]['bytes']==len(raw) and ev[path]['sha256']==p['sha256'])
 if path.startswith('part_records/') or path.startswith('extent_records/'):
  row=json.loads(raw);source=next(x for x in r['parts']+r['extents'] if x['id']==row['id'])
  ck(path+':receipt equal original',row=={k:v for k,v in source.items() if k!='record_original_identity'} and source['record_original_identity']==ident(raw))
ck('32 independent originals',len(actual)==len(D['received_originals'])==D['received_count']==32)
ck('53 explicitly unreceived',set(ev)-set(actual)=={p['path'] for p in D['remaining']} and len(D['remaining'])==53 and len(ev)==85)
ck('scope honest',D['all_originals_received'] is False and D['payload_received'] is False and D['receiver_rehashed_remote_payload'] is False and D['all_EPIC16_or_assembly_or_encoder_accepted'] is False)
ck('phase13 completed',r['phase_index']==13 and r['schema']=='hepta.fixed-inputs.fragmented-phase.v1' and r['complete'] is True and r['exit_code']==0 and len(r['parts'])==61 and len(r['extents'])==16)
source=json.loads((ROOT/'phase14_capacity_root_packet.json').read_text())['phase14']['base']
ck('producer source claim matches frozen source',ident(source.encode())==r['source'])
ck('source original explicitly unreceived','source.original.py' not in actual and 'source.original.py' in {p['path'] for p in D['remaining']})
planraw=json.loads((ROOT/'phase14_capacity_original_packet.json').read_text())['plan'];plan=json.loads(planraw);phase=plan['phases'][12]
ck('producer plan claim matches frozen plan',ident(planraw.encode())==r['plan'])
derived=[]
for key in phase['extent_ids']:
 e=next(x for x in plan['extents'] if x['id']==key)
 for i,first in enumerate(range(e['first'],e['last']+1,2097152)):
  size=min(2097152,e['last']+1-first);p={k:e[k] for k in ['url','etag','last_modified','object_id','object_index','total_bytes']}
  p.update(id=key+'_p'+str(i),parent_extent_id=key,part_index=i,first=first,last=first+size-1,bytes=size);derived.append(p)
ck('61 parts derived from fixed canonical plan',len(derived)==61)
ck('original canonical selection',phase['extent_ids']==r['requested_extent_ids']==['e%03d'%i for i in range(181,197)] and phase['body_bytes']==r['requested_body_bytes']==126308699)
for part in r['parts']:
 planned=next(x for x in derived if x['id']==part['id']);res=part['responses']
 ck(part['id']+':complete bytes and immutable spec',all(part[k]==v for k,v in planned.items()) and part['complete'] is True and part['response_admitted'] is True and part['request_attempts']==1 and part['written_bytes']==part['response_read_bytes']==part['bytes'] and part['partial_identity_verified'] is True)
 ck(part['id']+':strict206',len(res)==1 and res[0]['status']==206 and res[0]['headers']['Content-Length']==[str(part['bytes'])] and res[0]['headers']['Content-Range']==['bytes %d-%d/%d'%(part['first'],part['last'],part['total_bytes'])])
for e in r['extents']:
 expected=next(x for x in plan['extents'] if x['id']==e['id']);parts=[x for x in r['parts'] if x['parent_extent_id']==e['id']]
 ck(e['id']+':canonical assembled',e['canonical_spec']==expected and e['complete'] is True and e['partial_identity_verified'] is True and e['written_bytes']==expected['bytes']==sum(x['bytes'] for x in parts) and [x['part_id'] for x in e['ordered_parts']]==[x['id'] for x in parts])
ck('actual total',r['written_network_payload_bytes']==sum(p['written_bytes'] for p in r['parts'])==126308699)
ck('unexecuted science',all(r[k] is False for k in ['science_executed','encoder_accepted','all_epic16_verified','model_loaded','full_model_verified']))
report={'schema':'hepta.root.phase13.partial-original-reception.v1','checks':C,'check_count':len(C),'failures':[x for x in C if not x['pass']],'receipt_original_full':True,'receipt_binary_pages':4,'received_small_originals':32,'remaining_small_originals':53,'producer_evidence_count':85,'independently_rehashed_media_payload_bytes':0,'actual':D['actual'],'compiled_or_executed_candidate':False,'scientific_execution':False,'root_inspector_correction':'Initial inspector wrongly assumed source.original.py was among32 received originals and stopped with KeyError before report. Corrected to explicit unreceived source and frozen prior plan/source claims; originals and experiment unchanged.','scope':'Complete normal terminal and receipt;32 small originals bound to normal H files.53 remaining not independently received;126308699 media bytes not rehashed by ROOT.'}
(ROOT/'phase13_partial_ROOT_RECEPTION.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'checks':len(C),'failures':report['failures'],'actual':D['actual'],'received_small':32,'remaining_small':53}))
raise SystemExit(bool(report['failures']))
