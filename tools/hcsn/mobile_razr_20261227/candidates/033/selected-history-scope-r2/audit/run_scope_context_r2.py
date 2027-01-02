import pathlib,json,hashlib,subprocess,base64,struct,os
root=pathlib.Path('/home/qq/hepta-razr-d1b5e200-calculator032-recents-r1');out=root/'scope-context-probe-r2';out.mkdir(exist_ok=False)
jar=pathlib.Path('/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/build-r1/hepta-032-classes.jar')
jdk='/home/qq/hepta-razr-final-e20-20261229/app-candidate013/toolchain/jdk/bin/'
assert hashlib.sha256(jar.read_bytes()).hexdigest()=='185f8321ce35b252e9f5163237f61330c987753ce71f7c282b68a1efc0e97378'
prior=json.loads((root/'candidate-probe-r1/RESULT.json').read_text());android=prior['android_jar']['path']
def ref(p):b=p.read_bytes();return{'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(p,b):p.write_bytes(b);return ref(p)
def values(x):
 yield x
 if isinstance(x,dict):
  for v in x.values():yield from values(v)
 elif isinstance(x,list):
  for v in x:yield from values(v)
def canonical(x):
 def u(s):b=s.encode('utf-8');return struct.pack('>H',len(b))+b
 p=x['profile'];b=u(x['schema'])+struct.pack('>iqi',p['user_id'],p['serial_number'],p['parent_user_id'])+u(p['user_type'])
 b+=struct.pack('>i',x['full_uid'])+u(x['package'])+u(x['component'])+struct.pack('>q',x['version_code'])
 a=x['apk_hashes'];b+=struct.pack('>i',len(a))
 for k,v in sorted(a.items()):b+=u(k)+u(v)
 a=sorted(x['signer_sha256']);b+=struct.pack('>i',len(a))
 for v in a:b+=u(v)
 return b
entry=pathlib.Path('/home/qq/hepta-razr-d1b5e200-controller032-readonly-r1/source-r2/sessions/readonly032-calculator-r1/entry-1798858690369040363-capture')
expected='7e4186c71abbee9c0dbdb373c4a4196148cebecd1aa66eb423d476078b8337cd';matches=[];identified=[]
for p in sorted(entry.rglob('*.json')):
 if p.stat().st_size>1048576:continue
 try:data=json.loads(p.read_text())
 except Exception:continue
 for x in values(data):
  if isinstance(x,str) and 100<len(x)<16384:
   try:b=base64.urlsafe_b64decode(x+'='*((-len(x))%4))
   except Exception:continue
   if hashlib.sha256(b).hexdigest()==expected:matches.append((x,p))
  if isinstance(x,dict) and x.get('target_identity_sha256')==expected:
   identified.append(x)
   try:b=canonical(x)
   except Exception:continue
   if hashlib.sha256(b).hexdigest()==expected:matches.append((base64.urlsafe_b64encode(b).decode().rstrip('='),p))
if not matches:
 print(json.dumps({'target_evidence':identified,'error':'No exact target wire extracted'}));raise RuntimeError('Exact target fixture required')
assert len(set(x[0] for x in matches))==1
write(out/'target-wire.txt',(matches[0][0]+'\n').encode())
(out/'classes').mkdir()
write(out/'ScopeContextProbe.java',JAVA_SOURCE.encode())
result={'schema':'hepta.calculator032.actual-scope-context-probe.v1','phone_operations':0,'production_classes_modified':False,
 'binder_tasks_are_explicit_host_fixtures':True,'target_wire_from':ref(matches[0][1]),'target_identity_sha256':expected,'actual_jar':ref(jar),
 'source':ref(out/'ScopeContextProbe.java'),'commands':[]}
def run(n,argv):
 p=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=60)
 row={'argv':argv,'exit_code':p.returncode,'stdout':write(out/(n+'.stdout'),p.stdout),'stderr':write(out/(n+'.stderr'),p.stderr)}
 result['commands'].append(row)
 if p.returncode:raise RuntimeError(n+': '+p.stderr.decode())
 return p.stdout
run('compile',[jdk+'javac','-source','8','-target','8','-Xlint:-options','-cp',str(jar)+':'+android,'-d',str(out/'classes'),str(out/'ScopeContextProbe.java')])
fixtures=[x['path'] for x in prior['fixtures']][2:];result['fixtures']=[ref(pathlib.Path(p))for p in fixtures]
stdout=run('probe',[jdk+'java','-cp',str(out/'classes')+':'+str(jar)+':'+android,'org.trillionnium.hepta.background.ScopeContextProbe',str(out/'target-wire.txt'),*fixtures])
result['rows']=[json.loads(s)for s in stdout.decode().splitlines() if s];result['completed']=True
pin=write(out/'RESULT.json',(json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode());print(json.dumps({'result':pin,'rows':result['rows']},ensure_ascii=False))
