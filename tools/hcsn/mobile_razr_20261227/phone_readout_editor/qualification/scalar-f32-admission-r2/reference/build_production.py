#!/usr/bin/env python3
"""Compile separate grouped Java/JNI with existing SDKs. No device or App adoption.

The Java jar is additions only. The native library contains both JNI families and
one shared process lease. All source and tool paths are supplied, not guessed.
"""
from pathlib import Path
import argparse, hashlib, json, os, re, shutil, struct, subprocess, time, zipfile
p=argparse.ArgumentParser(description=__doc__)
for name in ['root','baseline-native','baseline-java-native','baseline-java-result','baseline-jar','android-jar','java','out']:
 p.add_argument('--'+name,type=Path,required=True)
a=p.parse_args();root=a.root.resolve(strict=True);prod=Path(__file__).resolve().parent;out=a.out.resolve();out.mkdir(exist_ok=False)
r={'schema':'hepta.grouped-production-build.v1','passed':False,'device_operations':0,'android_executed':False,'htp_executed':False,'hmx_executed':False,'app_owner_wired':False,'apk_built':False,'apk_installed':False,'commands':[],'inputs':[],'outputs':[],'error':None}
def pin(path):
 b=Path(path).read_bytes();return {'path':str(path),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def same(x,y):return x['bytes']==y['bytes'] and x['sha256']==y['sha256']
def retain(path,expected=None):
 value=pin(path)
 if expected is not None and not same(value,expected):raise RuntimeError('Input identity changed: '+str(path))
 r['inputs'].append(value);return value
def flush():(out/'RESULT.json').write_text(json.dumps(r,indent=2,sort_keys=True)+'\n')
def run(label,argv):
 argv=[str(x)for x in argv];started=time.monotonic_ns()
 try:
  z=subprocess.run(argv,capture_output=True,timeout=60,env={**os.environ,'LC_ALL':'C','TMPDIR':str(out)});stdout,stderr,rc=z.stdout,z.stderr,z.returncode
 except subprocess.TimeoutExpired as e:stdout,stderr,rc=e.stdout or b'',e.stderr or b'',124
 item={'label':label,'argv':argv,'exit_code':rc,'elapsed_ns':time.monotonic_ns()-started}
 for name,data in [('stdout',stdout),('stderr',stderr)]:
  f=out/(label+'.'+name);f.write_bytes(data);item[name]=pin(f)
 r['commands'].append(item);flush()
 if rc:raise RuntimeError(label+' failed; see '+str(out/(label+'.stderr')))
 return stdout.decode()
try:
 native=a.baseline_native.resolve(strict=True);expected=json.loads((prod/'BASELINE-INPUTS.json').read_text())
 for item in expected['native']:retain(native/item['name'],item)
 retain(a.baseline_java_native,expected['java_native'])
 first=json.loads((root/'actual-r1/RESULT.json').read_text());linked=json.loads((root/'actual-r2/RESULT.json').read_text());qualified=json.loads((root/'actual-r3/RESULT.json').read_text())
 if not qualified['passed']:raise RuntimeError('Actual grouped native build/ISA gate required')
 retain(root/'actual-r3/RESULT.json')
 for item in first['tool_inputs']+qualified['outputs']:retain(item['path'],item)
 previous=json.loads(a.baseline_java_result.read_text())
 if not previous['passed'] or not previous['complete_java_overlay_compiled']:raise RuntimeError('Actual current Java overlay gate required')
 retain(a.baseline_java_result);retain(a.baseline_jar,previous['output_jar']);retain(a.android_jar,previous['android_classpath_first'])
 for path,item in previous['inputs']['java_toolchain'].items():retain(path,item)
 java=a.java.resolve(strict=True)
 if not any(Path(x).resolve()==java for x in previous['inputs']['java_toolchain']):raise RuntimeError('Exact previously used Java toolchain required')
 for f in sorted(prod.rglob('*')):
  if f.is_file() and '__pycache__' not in f.parts:retain(f)
 for name in ['hgq_bank.c','hgq_bank.h','hgq_output_guard.c','hgq_output_guard.h','grouped_dense.c','grouped_dense.h']:retain(root/'source'/name)
 headers=out/'headers';headers.mkdir();classes=out/'classes';classes.mkdir();old_classes=out/'old-header-classes';old_classes.mkdir();empty=out/'empty-sourcepath';empty.mkdir()
 javac=[java,'-m','jdk.compiler/com.sun.tools.javac.Main','-encoding','UTF-8','--release','8','-Xlint:all,-strictfp','-Werror','-implicit:none','-proc:none','-sourcepath',empty]
 new_java=sorted((prod/'java').rglob('*.java'))
 if len(new_java)!=6:raise RuntimeError('Expected six independent grouped Java sources')
 cp=os.pathsep.join(map(str,[a.android_jar.resolve(),a.baseline_jar.resolve()]))
 run('compile-grouped-java',javac+['-classpath',cp,'-h',headers,'-d',classes]+new_java)
 run('compile-old-jni-header',javac+['-h',headers,'-d',old_classes,a.baseline_java_native])
 host_classes=out/'host-classes';host_classes.mkdir()
 run('compile-typed-ledger-test',javac+['-classpath',classes,'-d',host_classes,prod/'tests/GroupedLedgerHostTests.java'])
 host=run('run-typed-ledger-test',[java,'-cp',os.pathsep.join(map(str,[classes,host_classes])),'org.trillionnium.hepta.hcsn.renewal.GroupedLedgerHostTests'])
 r['typed_ledger_host']=json.loads(host)
 if not r['typed_ledger_host']['passed']:raise RuntimeError('Typed ledger HOST gate failed')
 template=next(c['argv']for c in linked['commands']if c['label']=='arm-hgq_bank.c');flags=template[:template.index('-c')]
 flags=[x for x in flags if x!='-fPIE']+['-fPIC','-fvisibility=hidden']
 includes=['-I',str(prod/'native'),'-I',str(prod),'-I',str(headers),'-I',str(native)];flags=flags[:1]+includes+flags[1:]
 ld=[x for c in linked['commands']if c['label']=='arm-bank-link' for x in c['argv']if x.startswith('--ld-path=')]
 sources=[native/n for n in ['htpa_bridge.c','htpa_jni.c','htpa_scope.c','probe_runtime.c','probe_integrity.c','lsq_qnn_bank.c','lsq_output_guard.c','lsq_precision.c','lsq_parameters.c']]
 sources += [prod/'native'/n for n in ['htpa_backend_qnn.c','htpg_backend_qnn.c','htpg_bridge.c','htpg_jni.c','grouped_runtime.c']]
 sources += [prod/'htp_process_lease.c']+[root/'source'/n for n in ['hgq_bank.c','hgq_output_guard.c','grouped_dense.c']]
 objects=[]
 for i,source in enumerate(sources):
  label='native-%02d-%s'%(i,source.name);obj=out/(label+'.o');run(label,flags+['-c',source,'-o',obj]);objects.append(obj)
 symbols=[]
 for header in sorted(headers.glob('*.h')):symbols += re.findall(r'\b(Java_[A-Za-z0-9_]+)\s*\(',header.read_text())
 if len(symbols)!=13 or len(set(symbols))!=13:raise RuntimeError('Expected old six plus grouped seven actual JNI symbols')
 exports=out/'jni-exports.map';exports.write_text('{\n global:\n'+''.join('  '+s+';\n'for s in sorted(symbols))+' local: *;\n};\n');library=out/'libhepta_htp_grouped_candidate.so'
 run('link-combined-jni',flags+ld+objects+['-shared','-Wl,--no-undefined','-Wl,--version-script='+str(exports),'-Wl,-soname,libhepta_htp_grouped_candidate.so','-Wl,-z,relro,-z,now,-z,noexecstack','-Wl,-z,max-page-size=16384,-z,common-page-size=16384','-ldl','-lm','-pthread','-o',library])
 raw=library.read_bytes()
 if raw[:5]!=b'\x7fELF\x02'or struct.unpack_from('<HH',raw,16)!=(3,183):raise RuntimeError('Not ARM64 shared ELF')
 phoff=struct.unpack_from('<Q',raw,32)[0];phsize,phcount=struct.unpack_from('<HH',raw,54)
 align=[struct.unpack_from('<Q',raw,phoff+i*phsize+48)[0]for i in range(phcount)if struct.unpack_from('<I',raw,phoff+i*phsize)[0]==1]
 if not align or min(align)<16384:raise RuntimeError('Missing 16KiB segment alignment')
 nm=shutil.which('llvm-nm')
 if not nm:raise RuntimeError('Existing llvm-nm required for symbol qualification')
 retain(nm);text=run('export-symbol-audit',[nm,'--defined-only','--extern-only','--dynamic',library]);actual={line.split()[-1].split('@')[0]for line in text.splitlines()if line.split()}
 if actual!=set(symbols):raise RuntimeError('Combined JNI exports differ from real javac headers')
 jar=out/'hepta-grouped6-production-additions.jar'
 with zipfile.ZipFile(jar,'x',compression=zipfile.ZIP_DEFLATED)as z:
  for f in sorted(classes.rglob('*.class')):
   data=f.read_bytes();name=f.relative_to(classes).as_posix()
   if not name.startswith('org/trillionnium/hepta/hcsn/renewal/GroupedStem') or data[:4]!=b'\xca\xfe\xba\xbe' or struct.unpack_from('>H',data,6)[0]!=52:raise RuntimeError('Non-additive or non-Java8 class in output')
   info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16;z.writestr(info,data)
 r['outputs']=[{**pin(library),'load_segment_alignment':align,'jni_exports':sorted(symbols)},pin(jar)]
 for item in r['inputs']:
  if not same(pin(item['path']),item):raise RuntimeError('Input changed during compilation: '+item['path'])
 r.update(passed=True,old11_jni_contract_preserved=True,grouped6_jni_separate=True,one_shared_process_lease=True,java_target_major=52,production_sources_compiled=True)
except Exception as e:r['error']=str(e)
finally:flush();print(json.dumps({'passed':r['passed'],'error':r['error'],'result':pin(out/'RESULT.json'),'outputs':r['outputs']}))
raise SystemExit(0 if r['passed']else 1)
