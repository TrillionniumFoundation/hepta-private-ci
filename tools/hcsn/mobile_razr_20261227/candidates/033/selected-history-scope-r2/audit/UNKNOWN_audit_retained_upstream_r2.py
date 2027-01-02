import pathlib,json,subprocess,hashlib,re,zipfile
root=pathlib.Path('/home/qq/hepta-razr-d1b5e200-calculator032-recents-r1');out=root/'retained-upstream-r2';out.mkdir(exist_ok=False)
jar=pathlib.Path('/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/build-r1/hepta-032-classes.jar')
def ref(p):b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
assert ref(jar)['sha256']=='185f8321ce35b252e9f5163237f61330c987753ce71f7c282b68a1efc0e97378'
jdk='/home/qq/hepta-razr-final-e20-20261229/app-candidate013/toolchain/jdk/bin/'
methods=[];commands=[]
with zipfile.ZipFile(jar) as z:
 for short in ['PublicProfileRecentHistory$Baseline','PublicProfileRecentHistory$CleanupHistory']:
  cls='org.trillionnium.hepta.background.'+short;argv=[jdk+'javap','-classpath',str(jar),'-p','-c','-l',cls]
  p=subprocess.run(argv,capture_output=True,stdin=subprocess.DEVNULL,timeout=90)
  (out/(short+'.javap.txt')).write_bytes(p.stdout);(out/(short+'.stderr')).write_bytes(p.stderr);assert p.returncode==0
  commands.append({'argv':argv,'exit_code':p.returncode,'stdout':ref(out/(short+'.javap.txt')),'stderr':ref(out/(short+'.stderr'))})
  rows=p.stdout.decode().splitlines(keepends=True);heads=[i for i,s in enumerate(rows)if re.match(r'^  \S',s)and'('in s and s.rstrip().endswith(';')]
  for n,i in enumerate(heads):
   if 'beginRetainedCleanup('in rows[i] or (short.endswith('CleanupHistory') and 'CleanupHistory('in rows[i]):
    methods.append({'class':cls,'method':rows[i].strip(),'code':''.join(rows[i:heads[n+1]if n+1<len(heads)else len(rows)])})
result={'schema':'hepta.calculator032.actual-retained-owned-branch-audit.v1','actual_jar':ref(jar),'phone_operations':0,'methods':methods,'commands':commands}
p=out/'RESULT.json';p.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'result':ref(p),'methods':[{'class':x['class'],'method':x['method'],'code':x['code']}for x in methods if ('RetirementFirstClaim' in x['method'])or('CleanupHistory' in x['class'] and 'ProfileTaskPolicy$Snapshot' in x['method'])]}))
