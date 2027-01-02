SCANNER="import java.util.*;import java.util.zip.*;import java.nio.file.*;import java.io.*;\nimport jdk.internal.org.objectweb.asm.*;\npublic final class ScanScopeCalls {\n static String q(String s){return\"\\\"\"+s.replace(\"\\\\\",\"\\\\\\\\\").replace(\"\\\"\",\"\\\\\\\"\")+\"\\\"\";}\n public static void main(String[]args)throws Exception{\n  List<String> rows=new ArrayList<>();\n  try(ZipFile z=new ZipFile(args[0])){\n   Enumeration<? extends ZipEntry> e=z.entries();\n   while(e.hasMoreElements()){ZipEntry entry=e.nextElement();if(!entry.getName().startsWith(\"org/trillionnium/hepta/background/\")||!entry.getName().endsWith(\".class\"))continue;\n    byte[]bytes;try(InputStream in=z.getInputStream(entry)){bytes=in.readAllBytes();}\n    ClassReader r=new ClassReader(bytes);\n    r.accept(new ClassVisitor(Opcodes.ASM8){\n     String owner;\n     public void visit(int v,int a,String n,String sig,String sup,String[]ifs){owner=n;}\n     public MethodVisitor visitMethod(int a,String n,String d,String sig,String[]ex){\n      return new MethodVisitor(Opcodes.ASM8){\n       public void visitMethodInsn(int op,String to,String name,String desc,boolean itf){\n        boolean match=to.equals(\"org/trillionnium/hepta/background/SelectedUnassignedRecents\")&&name.equals(\"detect\")\n          ||to.equals(\"org/trillionnium/hepta/background/PublicOwnGroupPhysicalFence\")&&name.equals(\"inspectHistoryCandidates\")\n          ||to.equals(\"org/trillionnium/hepta/background/PublicDormantRecentRead\")&&(name.equals(\"physicalScopeSelectedIfPresent\")||name.equals(\"taskLocationScopeSelectedIfPresent\")||name.equals(\"readSelectedIfPresent\")||name.equals(\"readPhysicalSelectedIfPresent\"));\n        if(match)rows.add(\"{\\\"caller\\\":\"+q(owner)+\" ,\\\"method\\\":\"+q(n)+\" ,\\\"descriptor\\\":\"+q(d)+\",\\\"callee\\\":\"+q(to)+\" ,\\\"called_method\\\":\"+q(name)+\",\\\"called_descriptor\\\":\"+q(desc)+\"}\");\n       }\n      };\n     }\n    },ClassReader.SKIP_DEBUG|ClassReader.SKIP_FRAMES);\n   }\n  }\n  System.out.println(\"[\"+String.join(\",\",rows)+\"]\");\n }\n}\n"
import pathlib,json,subprocess,hashlib,re,zipfile
root=pathlib.Path('/home/qq/hepta-razr-d1b5e200-calculator032-recents-r1');out=root/'retained-upstream-r1';out.mkdir(exist_ok=False);(out/'classes').mkdir()
jar=pathlib.Path('/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/build-r1/hepta-032-classes.jar')
assert hashlib.sha256(jar.read_bytes()).hexdigest()=='185f8321ce35b252e9f5163237f61330c987753ce71f7c282b68a1efc0e97378'
jdk='/home/qq/hepta-razr-final-e20-20261229/app-candidate013/toolchain/jdk/bin/'
def ref(p):b=p.read_bytes();return{'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(p,b):p.write_bytes(b);return ref(p)
write(out/'ScanScopeCalls.java',SCANNER.encode());commands=[]
def run(n,argv):
 p=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=90)
 commands.append({'argv':argv,'exit_code':p.returncode,'stdout':write(out/(n+'.stdout'),p.stdout),'stderr':write(out/(n+'.stderr'),p.stderr)})
 assert p.returncode==0,p.stderr.decode();return p.stdout
exp='--add-exports=java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED'
run('compile',[jdk+'javac',exp,'-d',str(out/'classes'),str(out/'ScanScopeCalls.java')])
calls=json.loads(run('scope-call-inventory',[jdk+'java',exp,'-cp',str(out/'classes'),'ScanScopeCalls',str(jar)]))
spec={
 'ProfileOwnedTask':['cleanupRetained(','retainedCleanupSample(','retainedCleanupSampleOnce('],
 'ProfileTaskPlatform':['snapshot(','recheck('],
 'PublicProfileRecentHistory':['beginRetainedCleanup('],
 'PublicProfileRecentHistory$Snapshot':['PublicProfileRecentHistory$Snapshot('],
 'RetainedProfileCleanupAttempt':['run(','execute(','claim(']
}
selected=[];classpins=[]
with zipfile.ZipFile(jar)as z:
 for cls,needles in spec.items():
  cls='org.trillionnium.hepta.background.'+cls
  data=run(cls.rsplit('.',1)[-1]+'-javap',[jdk+'javap','-classpath',str(jar),'-p','-c','-l',cls]).decode()
  write(out/(cls.rsplit('.',1)[-1]+'.javap.txt'),data.encode())
  raw=z.read(cls.replace('.','/')+'.class');classpins.append({'class':cls,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
  lines=data.splitlines(keepends=True);heads=[i for i,x in enumerate(lines)if re.match(r'^  \S',x)and'('in x and x.rstrip().endswith(';')]
  for n,i in enumerate(heads):
   if any(k in lines[i]for k in needles):selected.append({'class':cls,'method':lines[i].strip(),'code':''.join(lines[i:heads[n+1]if n+1<len(heads)else len(lines)])})
broker=(root/'caller-audit-r1/BackgroundDisplayBroker.javap.txt').read_text();lines=broker.splitlines(keepends=True);heads=[i for i,x in enumerate(lines)if re.match(r'^  \S',x)and'('in x and x.rstrip().endswith(';')]
for n,i in enumerate(heads):
 if 'cleanupRetainedProfile('in lines[i]:selected.append({'class':'org.trillionnium.hepta.background.BackgroundDisplayBroker','method':lines[i].strip(),'code':''.join(lines[i:heads[n+1]if n+1<len(heads)else len(lines)])})
failure=pathlib.Path('/home/qq/hepta-razr-d1b5e200-controller032-cleanup-d67-r1/source-r3/control/entry-1798862407681399259-capture/after-capture-explicit-recovery032/cleanup-attempt.json')
assert ref(failure)['sha256']=='7c2dc9e5bd8e072de81d29bb8a95265e1cde4f3c0f18ec112f080b7a332f6876'
result={'schema':'hepta.calculator032.actual-retained-upstream-audit.v1','phone_operations':0,'actual_jar':ref(jar),'actual_failure':ref(failure),'scope_calls':calls,'classpins':classpins,'methods':selected,'commands':commands}
pin=write(out/'RESULT.json',(json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode())
summaries=[]
for x in selected:
 statements=[line for line in x['code'].splitlines()if 'invoke'in line or '// String 'in line]
 summaries.append({'class':x['class'],'method':x['method'],'call_order':statements})
summary={'result':pin,'scope_calls':[{k:v for k,v in c.items()if k in('caller','method','callee','called_method')}for c in calls],'upstream':summaries}
sp=write(out/'SUMMARY.json',(json.dumps(summary,ensure_ascii=False,indent=2)+'\n').encode())
compact=[]
for x in summaries:
 lines=[s for s in x['call_order']if any(k in s for k in ['.snapshot:', 'targetSnapshot:', 'ownedPair:', 'beginRetainedCleanup:', 'retainedCleanupSample', '.cleanupRetained:', 'requireOnlyOwned:', 'PublicDormantRecentRead', 'SelectedUnassignedRecents', 'inspectHistoryCandidates'])]
 if lines:compact.append({'class':x['class'],'method':x['method'],'calls':lines})
print(json.dumps({'summary':sp,'result':pin,'calls':summary['scope_calls'],'upstream':compact},ensure_ascii=False))
