from pathlib import Path
import argparse,hashlib,json,os,subprocess,zipfile,traceback
R=Path("/home/qq/hepta-razr-final-e20-20261229");D=Path(__file__).resolve().parent.parent
S=D/'source'
P=R/'hcsn-renewal-gles-candidate-r1/source-r2/org/trillionnium/hepta/hcsn/renewal'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pin(p):p=Path(p);return dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))
def checked(p,h):
 p=Path(p);assert p.is_file() and not p.is_symlink() and sha(p)==h,(str(p),sha(p));return p
def save(p,v):
 with Path(p).open('x') as f:json.dump(v,f,indent=2);f.write('\n')
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,required=True);a=ap.parse_args();O=a.out
 assert O.parent==D;O.mkdir(mode=0o700);result=dict(schema='hepta.renewal-gles-phone.production-host-build.v1',pass_=False,phone_calls=0,gpu_calls=0,apk_modified=False)
 def run(label,args):
  args=list(map(str,args));save(O/(label+'.ARGV.json'),args);p=subprocess.run(args,stdin=subprocess.DEVNULL,capture_output=True,timeout=120)
  (O/(label+'.stdout')).write_bytes(p.stdout);(O/(label+'.stderr')).write_bytes(p.stderr);print(label,p.returncode,flush=True)
  assert p.returncode==0,(label,p.stderr.decode(errors='replace'));return p
 try:
  expected={'LeasedStemDenseKernel.java':'6f79bf2d676fe0a3d1c13c4552ccbeb65d9d4664998726248d3f26b557270241',
   'LeasedStemPhoneGlesMixed.java':'a0548d5f3421558a1cad811623251cb4a96c392e6ba242dbec4e42bd05f6f5ac',
   'LeasedStemEglLease.java':'3e905c00d7a4a7ce66e13483585e62444ecad3e0e6db1561061a0eff7ddb5392',
   'LeasedStemPhoneAdrenoDense.java':'ac3fcd4d798528de8d5b67518f43c4edc73489fdbbc2f0e8b6c78096014090cd'}
  sources=[checked((P if n in ('LeasedStemDenseKernel.java','LeasedStemEglLease.java') else S)/n,h) for n,h in expected.items()]
  cfg=json.loads(checked(R/'app-candidate016/inputs-r2.json','ea745f874a4754af4a9061ea0dd67123a9a3e7bf94d52f37c41217c08eee3e78').read_text())
  def tool(v):
   p=checked(v['path'],v['sha256']);assert p.is_relative_to(R/'app-candidate013');return p
  javac=tool(cfg['pins']['javac']);android=tool(cfg['pins']['android_jar'])
  snapshot=O/'source-snapshot';snapshot.mkdir()
  for p in sources:(snapshot/p.name).write_bytes(p.read_bytes())
  C=O/'classes';C.mkdir();A=O/'android-api-classes';A.mkdir();empty=O/'empty-sourcepath';empty.mkdir()
  run('javac',[javac,'--release','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',empty,'-cp',android,'-d',C,*sources])
  run('android-api-javac',[javac,'-source','8','-target','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',empty,'-bootclasspath',android,'-d',A,*sources])
  names={p.relative_to(C).as_posix() for p in C.rglob('*.class')};assert names and all(n.startswith('org/trillionnium/hepta/hcsn/renewal/') for n in names)
  assert not any('Test' in n or 'Qualification' in n or 'F64' in n or n.endswith('/HcsnGpuForward.class') for n in names)
  jar=O/'leased-stem-gles-phone.jar'
  with zipfile.ZipFile(jar,'x') as z:
   for p in sorted(C.rglob('*.class')):
    q=zipfile.ZipInfo(p.relative_to(C).as_posix(),(2026,12,30,0,0,0));q.compress_type=zipfile.ZIP_DEFLATED;q.external_attr=0o100644<<16;z.writestr(q,p.read_bytes())
  result.update({'pass':True,'sources':[pin(p) for p in sources],'jar':pin(jar),'class_pins':{n:pin(C/n) for n in sorted(names)},'android_bootclasspath_compile_pass':True,'java8_compile_pass':True,'toolchain':[pin(javac),pin(android)],'script':pin(__file__),'no_gpu_execution_claim':True})
 except BaseException as e:result.update({'pass':False,'error':repr(e),'traceback':traceback.format_exc()})
 result.pop('pass_',None);save(O/'BUILD-RESULT.json',result);print(json.dumps({'pass':result['pass'],'result':pin(O/'BUILD-RESULT.json'),'jar':result.get('jar'),'error':result.get('error')}),flush=True);return 0 if result['pass'] else 1
if __name__=='__main__':raise SystemExit(main())
