from pathlib import Path
import hashlib,json,subprocess,traceback,os,zipfile
R=Path("/home/qq/hepta-razr-final-e20-20261229");D=R/'hcsn-renewal-gles-phone-head-r1';G=R/'hcsn-renewal-gles-candidate-r1';T=Path(__file__).resolve().parent;P=R/'hcsn-renewal-phone-port-r1'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pin(p):p=Path(p);return dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))
def checked(p,h):
 p=Path(p);assert p.is_file() and not p.is_symlink() and sha(p)==h,(str(p),sha(p));return p
def save(p,v):
 with Path(p).open('x') as f:json.dump(v,f,indent=2);f.write('\n')
def main():
 O=T/'qualification-gl-lifecycle-r1';O.mkdir(mode=0o700);res=dict(schema='hepta.renewal-gles-phone.actual-producer-host-GL-mock-qualification.v1',phone_calls=0,gpu_calls=0,actual_hardware_executed=False)
 def run(label,args,executable=None):
  args=list(map(str,args));save(O/(label+'.ARGV.json'),dict(argv=args,executable=str(executable) if executable else None))
  p=subprocess.run(args,executable=executable,stdin=subprocess.DEVNULL,capture_output=True,timeout=120)
  (O/(label+'.stdout')).write_bytes(p.stdout);(O/(label+'.stderr')).write_bytes(p.stderr);print(label,p.returncode,flush=True)
  assert p.returncode==0,(label,p.stderr.decode(errors='replace')[-14000:]);return p.stdout
 try:
  jar=checked(D/'build-r1/leased-stem-gles-phone.jar','ea92a332c1f2405edbc35538231af3599e7e3fd0580b65b251a0704f77c381ff')
  parent=checked(R/'flight019-prepare-budget-candidate-r1/build-r1/combined-app.jar','1771d5f9fe7c3f283cd60e6f6a65ba602d837919aac095a111fa02ea6cb16d65')
  ref=checked(P/'build-r1/leased-stem-f64.jar','93e79c22db9be01ec600ff11e269f6691b931f37510246b5edd69db4f7ebd564')
  model=checked(P/'reference-r1/leased-stem-java-f64.bin','101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6')
  phone=checked(R/'hcsn-renewal-masked-readout-candidate-r2/experiment-r1/phone-readout-edited.f32le','936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929')
  manifest=checked(G/'tests/GL-MOCK-MANIFEST.json','0939a6652299071762990809172d7a3317c1f46fa8c7846d8565e7168f896f09')
  mocks=json.loads(manifest.read_text());assert mocks['no_real_gpu'] and mocks['production_jar_inclusion_prohibited']
  sources=[checked(p['path'],p['sha256']) for p in mocks['files']]
  tests=[checked(D/'tests/LeasedStemPhoneSharedGlQualification.java','e6d22bbeb04cd7e50be70045886308103073329399cc7bee8c06cdbdc55a47f5'),checked(T/'tests/LeasedStemPhoneIsolatedGlQualification.java','e8cf202baaf5a6ceb7d7ee82125b93e2aef19a684cb7ce4b254accbecf4be10e')]
  cfg=json.loads(checked(R/'app-candidate016/inputs-r2.json','ea745f874a4754af4a9061ea0dd67123a9a3e7bf94d52f37c41217c08eee3e78').read_text())
  def tool(v):
   p=checked(v['path'],v['sha256']);assert p.is_relative_to(R/'app-candidate013');return p
  java=tool(cfg['pins']['java']);javac=tool(cfg['pins']['javac']);android=tool(cfg['pins']['android_jar'])
  C=O/'classes';C.mkdir();empty=O/'empty';empty.mkdir()
  run('compile-mock-and-tests',[javac,'--release','17','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',empty,'-cp',os.pathsep.join(map(str,[jar,parent,ref,android])),'-d',C,*sources,*tests])
  with zipfile.ZipFile(jar) as z:
   for p in C.rglob('*.class'):assert p.relative_to(C).as_posix() not in z.namelist()
   assert not any(n.startswith('android/') or 'Qualification' in n or 'Mock' in n for n in z.namelist())
  named='hepta-renewal-gles-0123456789abcdef0123456789abcdef'
  prefix='org.trillionnium.hepta.hcsn.renewal.'
  code='file:'+str(C)+'/'
  r1=json.loads(run('shared-legacy-actual',[named,'-Xverify:all','-Xlog:class+load=info:file='+str(O/'shared-class-load.log'),'-cp',os.pathsep.join(map(str,[C,jar,parent,ref,android])),prefix+'LeasedStemPhoneSharedGlQualification',model,sha(model),jar,parent,code,phone,sha(phone)],java))
  r2=json.loads(run('standalone-explicit',[named,'-Xverify:all','-cp',os.pathsep.join(map(str,[C,jar,android])),prefix+'LeasedStemPhoneIsolatedGlQualification',model,sha(model),jar,code,'isolated',phone,sha(phone)],java))
  r3=json.loads(run('standalone-wrong-name',[java,'-Xverify:all','-cp',os.pathsep.join(map(str,[C,jar,android])),prefix+'LeasedStemPhoneIsolatedGlQualification',model,sha(model),jar,code,'wrong-name',phone,sha(phone)]))
  assert all(r['pass'] and r['phone_calls']==0 and r['gpu_calls']==0 for r in [r1,r2,r3])
  res.update({'pass':True,'actual_producer_jar':pin(jar),'actual_legacy_019_jar':pin(parent),'reports':{'shared':r1,'standalone':r2,'ordinary_process_rejected':r3},'check_count':sum(r['checks'] for r in [r1,r2,r3]),'mock_sources':pin(manifest),'test_sources':[pin(p) for p in tests],'mock_classes_excluded_from_production':True,'script':pin(__file__),'scope':'Actual new GL producer and actual unchanged 019 legacy lease class under HOST mock EGL/GLES; zero GPU hardware execution.'})
 except BaseException as e:res.update(pass_=False,error=repr(e),traceback=traceback.format_exc())
 res['pass']=res.get('pass',False);res.pop('pass_',None);save(O/'RESULT.json',res);print(json.dumps({'pass':res['pass'],'result':pin(O/'RESULT.json'),'error':res.get('error')}),flush=True);return 0 if res['pass'] else 1
if __name__=='__main__':raise SystemExit(main())
