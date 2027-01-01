#!/usr/bin/env python3
"""Compile the real old/new source with HOST-only external signature fixtures.

Only anonymous class/constructor identity is checked. No numerical, Android,
native, app, owner or phone behavior is claimed by these compile-only fixtures.
"""
import hashlib, json, subprocess, sys, time, types
from pathlib import Path

root=Path(__file__).resolve().parent
out=root/'method-order-host-r1';out.mkdir()
rel='java/source/org/trillionnium/hepta/hcsn/renewal/'
unit='LeasedStemPhoneGlesMixed.java';pkg='org.trillionnium.hepta.hcsn.renewal'
sources={'before':(root.parent/'android-owner-r4'/rel/unit).read_bytes(),'after':(root/rel/unit).read_bytes()}
assert hashlib.sha256(sources['before']).hexdigest()=='292a3e79756bd1a104ddd9215c76d6fbe0155878294c25abfd042df75bdfea74'
assert hashlib.sha256(sources['after']).hexdigest()=='4d4509d401c9785c5f3bc62f48079ada4d66a36cd3e3c52b17d28953dc87e154'
stubs={
'LeasedStemDenseKernel.java': 'public interface LeasedStemDenseKernel extends AutoCloseable { interface Factory { LeasedStemDenseKernel create(double[][] v,long d); } String runtimeProfile(); String diagnostics(); double[] dense(int w,double[] x,long d); void close(); }',
'LeasedStemPhoneAdrenoDense.java': 'final class LeasedStemPhoneAdrenoDense { static LeasedStemDenseKernel shared(double[][] v,double[] p,long d,Class<?> c){throw new UnsupportedOperationException("HOST_SIGNATURE_ONLY");} static LeasedStemDenseKernel standalone(double[][] v,double[] p,long d){throw new UnsupportedOperationException("HOST_SIGNATURE_ONLY");} }',
'LeasedStemHtpDense.java': 'final class LeasedStemHtpDense implements LeasedStemScopedDenseKernel { LeasedStemDenseKernel open(double[][] v,double[] p,long d,long e){throw new UnsupportedOperationException("HOST_SIGNATURE_ONLY");} public String runtimeProfile(){throw new UnsupportedOperationException("HOST_SIGNATURE_ONLY");} public String diagnostics(){throw new UnsupportedOperationException("HOST_SIGNATURE_ONLY");} public double[] dense(int w,double[] x,long d){throw new UnsupportedOperationException("HOST_SIGNATURE_ONLY");} public void close(){throw new UnsupportedOperationException("HOST_SIGNATURE_ONLY");} public void beginEvent(long a,long b){throw new UnsupportedOperationException("HOST_SIGNATURE_ONLY");} public void requestRetirement(){throw new UnsupportedOperationException("HOST_SIGNATURE_ONLY");} }'}
reader_path=root.parent/'root-inputs/support/build_candidate016-r2.py';reader_raw=reader_path.read_bytes()
assert hashlib.sha256(reader_raw).hexdigest()=='faa86d378c96b0f22c1235051262528118a455721829e5e5920b1f63361b4969'
reader=types.ModuleType('original_reader');reader.__file__=str(reader_path);exec(compile(reader_raw,str(reader_path),'exec'),reader.__dict__)
commands=[];infos={};texts={}
def command(name,argv):
 began=time.monotonic_ns();p=subprocess.run(argv,capture_output=True,timeout=60)
 for kind in ('stdout','stderr'):(out/(name+'.'+kind)).write_bytes(getattr(p,kind))
 commands.append({'name':name,'argv':argv,'returncode':p.returncode,'duration_ns':time.monotonic_ns()-began,'stdout_sha256':hashlib.sha256(p.stdout).hexdigest(),'stderr_sha256':hashlib.sha256(p.stderr).hexdigest()})
 if p.returncode:raise RuntimeError('actual HOST command failed: '+name)
 return p.stdout.decode()
for label,raw in sources.items():
 folder=out/label/'src'/pkg.replace('.','/');folder.mkdir(parents=True)
 (folder/unit).write_bytes(raw)
 (folder/'LeasedStemScopedDenseKernel.java').write_bytes((root/rel/'LeasedStemScopedDenseKernel.java').read_bytes())
 for name,body in stubs.items():(folder/name).write_text('package '+pkg+';\n'+body+'\n')
 classes=out/label/'classes';classes.mkdir()
 argv=['/usr/bin/java','-Xmx128m','--module','jdk.compiler/com.sun.tools.javac.Main','-source','8','-target','8','-encoding','UTF-8','-d',str(classes)]+[str(p) for p in sorted(folder.glob('*.java'))]
 command(label+'-compile',argv)
 infos[label]={p.stem:reader.class_info(p.read_bytes()) for p in classes.rglob('LeasedStemPhoneGlesMixed*.class')}
 texts[label]=command(label+'-javap',['/usr/bin/java','--module','jdk.jdeps/com.sun.tools.javap.Main','-p','-c','-classpath',str(classes),pkg+'.LeasedStemPhoneGlesMixed$2',pkg+'.LeasedStemPhoneGlesMixed$3'])
def members(value):return {k:value[k] for k in ('major','fields','methods')}
assert members(infos['before']['LeasedStemPhoneGlesMixed$1'])==members(infos['after']['LeasedStemPhoneGlesMixed$1'])
assert members(infos['before']['LeasedStemPhoneGlesMixed$3'])==members(infos['after']['LeasedStemPhoneGlesMixed$2'])
assert members(infos['before']['LeasedStemPhoneGlesMixed$2'])==members(infos['after']['LeasedStemPhoneGlesMixed$3'])
ctor=[m for m in infos['after']['LeasedStemPhoneGlesMixed$2']['methods'] if m['name']=='<init>']
assert ctor==[{'access':2048,'name':'<init>','descriptor':'([D)V'}]
assert 'LeasedStemPhoneAdrenoDense.standalone:' in texts['after'].split('LeasedStemPhoneGlesMixed$3',1)[0]
result={'schema':'hepta.method-order-anonymous-abi-host.v1','scope':'HOST_SIGNATURE_FIXTURE_ONLY','passed':True,'source_hashes':{k:hashlib.sha256(v).hexdigest() for k,v in sources.items()},'original_standalone_constructor_restored':ctor,'original_shared_abi_unchanged':True,'htp_factory_capture_abi_unchanged':True,'commands':commands,'class_readback':infos,'actual026_jar_checked':False,'numerical_execution':False,'android_qualification':False,'phone_operations':0}
(out/'RESULT.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
print(json.dumps({'passed':True,'output':str(out),'compile_count':2,'phone_operations':0}))
