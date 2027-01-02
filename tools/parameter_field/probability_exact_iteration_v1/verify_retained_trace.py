from pathlib import Path
import base64,hashlib,json,zipfile
from collections import Counter
from fractions import Fraction
root=Path('/tmp/pft_exact_iteration_evidence_05110')
inp=json.loads((root/'DOWNLOAD_INPUT.json').read_text())
b=base64.b64decode(inp['archive']['data_base64'],validate=True)
raw=inp['receipt']['text'].encode()
assert len(b)==45076 and hashlib.sha256(b).hexdigest()=='3ed07502de7ded3fb5262bbcb6737dcf497f70bfbb9eda3ccb5ccce9e2c55a1e'
assert hashlib.sha256(b).hexdigest()==inp['archive']['chunk_sha256']
assert len(raw)==inp['receipt']['size'] and hashlib.sha256(raw).hexdigest()==inp['receipt']['sha256']
archive=root/'PFT_EXACT_ITERATION_EVIDENCE_V1.zip';archive.write_bytes(b)
receipt_file=root/'PFT_EXACT_ITERATION_TASK_RESULT_V1.json';receipt_file.write_bytes(raw)
receipt=json.loads(raw)
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None
 assert len(z.infolist())==12 and set(z.namelist())=={x['path'] for x in receipt['archive_members']}
 members={name:z.read(name) for name in z.namelist()}
 for item in receipt['archive_members']:
  data=members[item['path']]
  assert len(data)==item['bytes'] and hashlib.sha256(data).hexdigest()==item['sha256']
events=[json.loads(line) for line in members['results/CALLS.jsonl'].splitlines()]
begins,terminals={},{}
stack=[]
for event in events:
 kind=event['kind']
 if kind=='api_attempt':
  cid=event['call_id'];assert cid not in begins
  assert event['parent_id']==(stack[-1] if stack else None)
  begins[cid]=event;stack.append(cid)
 elif kind in ('api_returned','api_raised'):
  cid=event['call_id'];assert cid in begins and cid not in terminals
  assert stack.pop()==cid and begins[cid]['function']==event['function']
  terminals[cid]=event
assert not stack and set(begins)==set(terminals) and len(begins)==105
assert all(event['kind']=='api_returned' for event in terminals.values())
final=json.loads(members['results/FINAL.json']);state=json.loads(members['results/STATE.json'])
assert final==receipt['runner_final'] and state==final['worker']
assert final['status']=='gap_passed_both' and final['source_unchanged'] and final['worker_exit_code']==0
def q(x):
 if isinstance(x,dict) and set(x)=={'numerator','denominator'}:
  return Fraction(int(x['numerator']),int(x['denominator']))
 return Fraction(x)
def matrix(x):return tuple(tuple(q(y) for y in row) for row in x)
def cid(x):
 rows=[[str(v.numerator)+'/'+str(v.denominator) for v in row] for row in matrix(x)]
 return hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(',',':')).encode()).hexdigest()
cases=[]
for case in state['cases']:
 name=case['fixture']['name'];fresh={};updates=[]
 for call_id,attempt in begins.items():
  if attempt.get('fixture')!=name:continue
  k=attempt['updates_completed'];function=attempt['function'];returned=terminals[call_id]['result']
  if function=='gap.recompute_candidate_gap':
   assert returned['candidate_sha256']==cid(attempt['args'][0])
   fresh[k]=(matrix(attempt['args'][0]),matrix(returned['raw_candidate_counts']),returned)
  elif function=='waterfill.probability_step':
   assert matrix(attempt['args'][0])==fresh[k][0] and matrix(attempt['args'][1])==fresh[k][1]
  elif function=='verifier.verify_step':
   assert matrix(attempt['args'][0])==fresh[k][0] and matrix(attempt['args'][1])==fresh[k][1]
   assert returned['verified'] is True
   updates.append((k,matrix(attempt['args'][4]['probabilities'])))
 for k,b1 in updates:
  assert fresh[k+1][0]==b1
 assert len(updates)==case['updates_completed']
 assert len(fresh)==case['gap_checks_attempted']
 assert q(case['last_fresh_gap']['mean_gap'])<=q(case['fixture']['epsilon'])
 assert case['last_fresh_gap']['at_updates_completed']==case['updates_completed']
 assert case['last_fresh_gap']['candidate_sha256']==cid(case['current_candidate'])
 assert fresh[case['updates_completed']][0]==matrix(case['current_candidate'])
 cases.append({'name':name,'updates':len(updates),'fresh_gap_checks':len(fresh),
   'last_gap':case['last_fresh_gap']['mean_gap'],'epsilon':case['fixture']['epsilon'],
   'current_candidate':case['current_candidate'],'equals_reference_optimum':case['equals_reference_optimum'],
   'fresh_count_and_candidate_identity_chain_verified':True})
checks={'schema':'pft.exact-iteration.retained-trace-consistency.v1',
 'archive_sha256':hashlib.sha256(b).hexdigest(),'archive_bytes':len(b),'archive_files':12,
 'archive_crc':'passed','member_bytes_and_hashes_matched':12,'journal_events':len(events),
 'api_attempts':len(begins),'api_returns':len(terminals),'api_raises':0,
 'nested_call_order_verified':True,'counts_by_function':dict(Counter(x['function'] for x in begins.values())),
 'cases':cases,'source_before_after_equal':True,'scientific_target_imported':False,
 'scientific_or_fixture_reexecution':False,'native_payment_or_consensus_credit':False}
path=root/'PFT_EXACT_ITERATION_TRACE_CONSISTENCY_V1.json'
path.write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'consistency':checks,'files':[{'filename':p.name,'bytes':p.stat().st_size,
 'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'lines':len(p.read_text().splitlines()) if p.suffix=='.json' else None}
 for p in [archive,receipt_file,path]]},ensure_ascii=False))
