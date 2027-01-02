#!/usr/bin/env python3
"""Check actual import admission bytecode and invoke only its pure static rejection."""
import hashlib, io, json, struct, subprocess, time, types, zipfile
from pathlib import Path

ROOT=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
OUT=ROOT/'continuation028-import-admission-r7-a2'
JAVA=Path('/home/qq/hepta-razr-final-e20-20261229/app-candidate013/toolchain/jdk/bin/java')
SDK=Path('/home/qq/hepta-razr-final-e20-20261229/app-candidate013/deps/compiler/android.jar')
READER=Path('/home/qq/hepta-razr-final-e20-20261229/app-candidate016/checks/scan_json_abi.py')
JAR=ROOT/'continuation028-java-build-r7/hepta-027-classes.jar'
PINS={JAR:(8339946,'13bc27f0b2a7c7ea55ef6a6989515477974ddf2b4bdd280af1bbdf25697ed178'),
 JAVA:(16320,'c561f8faf179d99738edff775993c5363f9d5166778831fef7d362c7936dd70f'),
 SDK:(27768026,'d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a'),
 READER:(14404,'6d2ea48a0bb14da32e5336040aec53a90a16035a72edefe07db0a1db059a23b6')}
OWNER='org/trillionnium/hepta/local/LocalModelImport'

def need(ok,why):
 if not ok:raise RuntimeError(why)

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def read(p):
 need(p==p.resolve(strict=True),'canonical input required')
 before=p.stat();raw=p.read_bytes();after=p.stat()
 fields=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
 need(fields(before)==fields(after) and (len(raw),hashlib.sha256(raw).hexdigest())==PINS[p],'input changed: '+str(p))
 return raw

def write(name,raw):
 p=OUT/name;p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(raw)
 need(p.read_bytes()==raw,'writeback differs')
 return p

def main():
 need(not OUT.exists() and OUT==OUT.resolve(strict=False),'fresh output required')
 for p in PINS:need(OUT!=p and OUT not in p.parents and p.parent not in OUT.parents,'input/output overlap')
 inputs={p:read(p) for p in PINS};OUT.mkdir(mode=0o700)
 report={'schema':'hepta.027-import-admission-actual-host.v1','passed':False,
  'scope':'ACTUAL_CLASSFILE_AND_PURE_STATIC_GATE','phone_operations':0,
  'android_application_constructed':False,'cleanup_executed':False,'commands':[],
  'inputs':[{'path':str(p),**pin(raw)} for p,raw in inputs.items()]}
 try:
  scanner=types.ModuleType('pinned_class_reader');scanner.__file__=str(READER)
  exec(compile(inputs[READER],str(READER),'exec'),scanner.__dict__)
  with zipfile.ZipFile(io.BytesIO(inputs[JAR])) as z:
   need(len(z.namelist())==len(set(z.namelist())),'unique JAR members')
   raw=z.read(OWNER+'.class')
  c=scanner.parse_class(raw);write('LocalModelImport.actual.class',raw)
  need(c['name']==OWNER and c['major']==52,'actual import Java8 class')
  need(not any(m['name']=='<clinit>' for m in c['methods']),'pure probe requires no class initializer')
  methods={(m['name'],m['descriptor']):m for m in c['methods']}
  def code(m):
   attrs=[v for n,v in m['attrs'] if n=='Code'];need(len(attrs)==1,'one Code')
   r=scanner.R(attrs[0]);r.take(4);b=r.take(r.u4())
   handlers=[(r.u2(),r.u2(),r.u2(),r.u2()) for _ in range(r.u2())]
   need(not any(start<=pc<end for start,end,handler,kind in handlers for pc in (0,4)),
        'rejection instruction covered by exception handler')
   return b
  def call(b,offset):
   need(b[offset]==0xb8,'static invocation')
   return c['refs'][struct.unpack_from('>H',b,offset+1)[0]]
  rejection={'tag':10,'owner':OWNER,'name':'rejectLegacyModelImport','descriptor':'()V'}
  for key in [('start','(Ljava/lang/String;Landroid/net/Uri;)V'),('startStaged','(Ljava/lang/String;)V')]:
   need(call(code(methods[key]),0)==rejection,'new import must reject at bci0: '+key[0])
  key=('startSelected','(Lorg/trillionnium/hepta/local/LocalModelImportAsset;L'+OWNER+'$SelectedSource;Z)V')
  body=code(methods[key]);need(body[:2]==b'\x1d\x9a','cleanup flag first')
  need(1+struct.unpack_from('>h',body,2)[0]==7 and call(body,4)==rejection,'false branch rejects before reservation')
  ref=call(body,7);need(ref['name']=='connected' and ref['owner']=='org/trillionnium/hepta/local/HeptaAccessibilityService','cleanup true continuation')
  helper=methods[('rejectLegacyModelImport','()V')]
  need(helper['access']==10 and code(helper)[-1]==0xbf,'private static throwing helper')
  uses=scanner.sites(c)
  refs=[ref for idx,ref in c['refs'].items() for site in uses.get(idx,[]) if site['caller_method']=='rejectLegacyModelImport']
  need(refs==[{'tag':10,'owner':'java/lang/IllegalStateException','name':'<init>','descriptor':'(Ljava/lang/String;)V'}],'pure exception constructor only')
  report['bytecode']={'start_rejection_bci':0,'startStaged_rejection_bci':0,'startSelected_false_rejection_bci':4,'cleanup_true_continuation_bci':7,'static_initializer_present':False}
  run_probe(report)
  for p,raw in inputs.items():need(read(p)==raw,'final input differs')
  report.update(passed=True,original_inputs_unchanged=True,actual_static_gate_rejected=True)
 except Exception as exc:report.update(error_type=type(exc).__name__,error=str(exc))
 raw=(json.dumps(report,indent=2,sort_keys=True)+'\n').encode();write('RESULT.json',raw)
 print(json.dumps({'passed':report['passed'],'result':{'path':str(OUT/'RESULT.json'),**pin(raw)},'error':report.get('error'),'phone_operations':0}))
 return 0 if report['passed'] else 1

def run_probe(report):
 source=write('probe/RetiredImportGateProbe.java',b'''import java.lang.reflect.*;
public final class RetiredImportGateProbe {
 public static void main(String[] args)throws Exception {
  Class<?> c=Class.forName("org.trillionnium.hepta.local.LocalModelImport",false,RetiredImportGateProbe.class.getClassLoader());
  Method m=c.getDeclaredMethod("rejectLegacyModelImport");m.setAccessible(true);
  try{m.invoke(null);throw new AssertionError("gate returned");}
  catch(InvocationTargetException failure){
   Throwable cause=failure.getCause();
   if(cause.getClass()!=IllegalStateException.class||!"LEGACY_MODEL_IMPORT_RETIRED_HCSN_ONLY".equals(cause.getMessage()))throw failure;
  }
  System.out.println("ACTUAL_IMPORT_RETIREMENT_GATE_OK");
 }
}
''')
 classes=OUT/'probe-classes';classes.mkdir()
 commands=[('compile-pure-host-probe',[JAVA,'-m','jdk.compiler/com.sun.tools.javac.Main','-encoding','UTF-8','--release','8','-Xlint:all','-Werror','-d',classes,source]),
  ('invoke-actual-static-rejection',[JAVA,'-Xverify:all','-cp',str(classes)+':'+str(JAR)+':'+str(SDK),'RetiredImportGateProbe'])]
 for name,argv in commands:
  start=time.monotonic_ns()
  p=subprocess.run([str(x) for x in argv],capture_output=True,timeout=30,check=False,cwd=OUT)
  write('commands/'+name+'.stdout',p.stdout);write('commands/'+name+'.stderr',p.stderr)
  report['commands'].append({'name':name,'argv':[str(x) for x in argv],'exit_code':p.returncode,'elapsed_ns':time.monotonic_ns()-start,'stdout':pin(p.stdout),'stderr':pin(p.stderr)})
  need(p.returncode==0,'actual command failed: '+name)
  if name=='invoke-actual-static-rejection':need(p.stdout==b'ACTUAL_IMPORT_RETIREMENT_GATE_OK\n','actual gate output differs')

if __name__=='__main__':raise SystemExit(main())
