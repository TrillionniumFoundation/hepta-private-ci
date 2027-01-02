import pathlib,subprocess,hashlib,json,zipfile,re
base=pathlib.Path('/home/qq/hepta-razr-d1b5e200-calculator032-recents-r1')
out=base/'caller-audit-r1'
out.mkdir(exist_ok=False)
jar=pathlib.Path('/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/build-r1/hepta-032-classes.jar')
assert jar.stat().st_size==8368658 and hashlib.sha256(jar.read_bytes()).hexdigest()=='185f8321ce35b252e9f5163237f61330c987753ce71f7c282b68a1efc0e97378'
jdk='/home/qq/hepta-razr-final-e20-20261229/app-candidate013/toolchain/jdk/bin/javap'
spec={
'org.trillionnium.hepta.background.SelectedUnassignedRecents':['detect('],
'org.trillionnium.hepta.background.ProfileTaskPlatform':['targetSnapshot(', 'targetSnapshotRows('],
'org.trillionnium.hepta.background.PublicDormantRecentRead':['physicalScopeSelectedIfPresent(', 'taskLocationScopeSelectedIfPresent(', 'detectSelectedForRead(', 'requireScopeLiveRow(', 'requireOmittedRow(', 'provisionalExplicitOwnedRow('],
'org.trillionnium.hepta.background.PublicOwnGroupPhysicalFence':['inspectHistoryCandidates(', 'inspectCurrentDormantRecents('],
'org.trillionnium.hepta.background.BackgroundDisplayBroker':['requireUnlockedRead('],
'org.trillionnium.hepta.background.ExplicitProfileTarget':[],
'org.trillionnium.hepta.background.ProfileInstallation':[],
'org.trillionnium.hepta.background.ProfileIdentity':[],
'org.trillionnium.hepta.background.ProfileTaskPolicy$Snapshot':[],
'org.trillionnium.hepta.background.BackgroundOwnedSingleTask$Task':[],
'org.trillionnium.hepta.background.PublicOwnGroupPhysicalFence$OwnedPair':[]
}
result={'schema':'hepta.calculator032.caller-bytecode-audit.v1','jar':str(jar),'classes':[],'phone_operations':0}
with zipfile.ZipFile(jar) as z:
 for cls,methods in spec.items():
  p=subprocess.run([jdk,'-classpath',str(jar),'-p','-c','-l',cls],capture_output=True,text=True,timeout=60)
  assert p.returncode==0,(cls,p.stderr)
  fp=out/(cls.rsplit('.',1)[-1]+'.javap.txt');fp.write_text(p.stdout)
  lines=p.stdout.splitlines(keepends=True);heads=[i for i,s in enumerate(lines) if re.match(r'^  \S',s) and s.rstrip().endswith(';') and '(' in s]
  chosen=[]
  for k,i in enumerate(heads):
   if any(m in lines[i] for m in methods):
    stop=heads[k+1] if k+1<len(heads) else len(lines)
    chosen.append(''.join(lines[i:stop]))
  data=z.read(cls.replace('.','/')+'.class')
  result['classes'].append({'class':cls,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'javap':str(fp),'selected_methods':chosen,'declarations': [s.strip() for s in lines if re.match(r'^  \S',s) and s.rstrip().endswith(';')] if not methods else []})
p=out/'RESULT.json';p.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'result':str(p),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'selected':[{ 'class':x['class'], 'methods':x['selected_methods'] if 'BackgroundDisplayBroker' not in x['class'] else ['Full exact method retained in RESULT and javap.']} for x in result['classes'] if x['selected_methods']], 'declarations':[{ 'class':x['class'],'declarations':x['declarations']} for x in result['classes'] if x['declarations']]},ensure_ascii=False))
