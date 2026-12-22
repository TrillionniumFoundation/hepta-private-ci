import pathlib,json,hashlib,re,xml.etree.ElementTree as ET
r=pathlib.Path('/private/tmp/hepta-g4-detached-fit-d01ae8c518bc-v1');g=r/'gate-attempt1'
log=(g/'gate.log').read_text();xml=(g/'NATIVE_JUNIT.xml').read_bytes();doc=ET.fromstring(xml)
passes=re.findall(r'^\s+PASS\s+\[\s*([0-9.]+)s\]\s+\(\s*([0-9]+)/([0-9]+)\)\s+(\S+)\s+(.+)$',log,re.M)
skips=re.findall(r'^\s+SKIP\s+(.+)$',log,re.M);summary=re.findall(r'^\s+Summary.+$',log,re.M)
cases=[]
for s in doc.iter('testsuite'):
 for c in s.findall('testcase'):
  children=[x.tag for x in c]
  status='failure' if 'failure' in children else 'error' if 'error' in children else 'skipped' if 'skipped' in children else 'passed'
  cases.append({'suite':s.attrib,'attributes':c.attrib,'children':children,'status':status})
j_names=[c['attributes']['name'] for c in cases if c['status']=='passed'];l_names=[x[4] for x in passes]
if len(passes)!=102 or len(set(l_names))!=102 or set(j_names)!=set(l_names):raise RuntimeError('log and native JUnit case sets differ')
if any(c['status']!='passed' for c in cases):raise RuntimeError('unexpected native JUnit non-pass')
expected='Summary [ 136.233s] 102 tests run: 102 passed, 4 skipped'
if not any(x.strip()==expected for x in summary):raise RuntimeError('summary differs')
record={'schema':'hepta.c7c.test-case-ledger.v1','native_junit_sha256':hashlib.sha256(xml).hexdigest(),'native_junit_bytes':len(xml),'native_root_attributes':doc.attrib,'log_sha256':hashlib.sha256((g/'gate.log').read_bytes()).hexdigest(),'summary':summary,'active_cases':len(cases),'default_skipped_helpers_reported_by_nextest':4,'native_xml_is_not_derived':True,'log_passes':[{'seconds':x[0],'ordinal':int(x[1]),'total':int(x[2]),'binary':x[3],'name':x[4]} for x in passes],'native_cases':cases,'skip_lines':skips,'new_c7c_names':[x for x in l_names if '::detached_fit::' in x and 'g4_target::source_admission' in x],'same_run_c7b_names':[x for x in l_names if 'g4_target::source_admission::' in x and '::detached_fit::' not in x],'new_training_or_model_experiment':False}
o=g/'TEST_CASES.json'
with o.open('x') as f:f.write(json.dumps(record,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'path':str(o),'bytes':o.stat().st_size,'sha256':hashlib.sha256(o.read_bytes()).hexdigest(),'summary':summary,'native_root_attributes':doc.attrib,'new_c7c_count':len(record['new_c7c_names']),'c7b_count':len(record['same_run_c7b_names']),'new_c7c_names':record['new_c7c_names'],'c7b_names':record['same_run_c7b_names'],'skip_lines':skips},ensure_ascii=False))
