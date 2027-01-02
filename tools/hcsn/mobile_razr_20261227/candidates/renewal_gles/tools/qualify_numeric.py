from pathlib import Path
import hashlib,json,subprocess,traceback,os,re
R=Path("/home/qq/hepta-razr-final-e20-20261229");D=Path(__file__).resolve().parent.parent;P=R/'hcsn-renewal-phone-port-r1'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pin(p):p=Path(p);return dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))
def checked(p,h):
 p=Path(p);assert p.is_file() and not p.is_symlink() and sha(p)==h,(p,sha(p));return p
def save(p,v):
 with Path(p).open('x') as f:json.dump(v,f,indent=2);f.write('\n')
def body(src,signature):
 start=src.index(signature);start=src.index('{',start);level=0;quote=None;escape=False;i=start
 while i<len(src):
  c=src[i]
  if quote:
   if escape:escape=False
   elif c=='\\':escape=True
   elif c==quote:quote=None
  elif c in ('"',"'"):quote=c
  elif c=='{':level+=1
  elif c=='}':
   level-=1
   if level==0:return src[start:i+1]
  i+=1
 raise AssertionError(signature)
def main():
 O=D/'qualification-numeric-r1';O.mkdir(mode=0o700);res={'schema':'hepta.renewal-gles.host-simulated-dense-qualification.v1','pass':False,'phone_calls':0,'gpu_calls':0,'actual_gl_executed':False}
 def run(label,args):
  args=list(map(str,args));save(O/(label+'.ARGV.json'),args);p=subprocess.run(args,stdin=subprocess.DEVNULL,capture_output=True,timeout=150)
  (O/(label+'.stdout')).write_bytes(p.stdout);(O/(label+'.stderr')).write_bytes(p.stderr);print(label,p.returncode,flush=True)
  assert p.returncode==0,(label,p.stderr.decode(errors='replace')[-15000:]);return p.stdout
 try:
  build=checked(D/'build-r2/BUILD-RESULT.json','880b2a91b37cd9ed07443ca2f76ccec5ad66c0c68ac00d1d5c9dda1b7ff3f712');b=json.loads(build.read_text());assert b['pass']
  jar=checked(b['jar']['path'],'759e0e809d1d799fb6cb863e6d24ae8d52c17a2dfc6eeb4c1a6f26235c91d48f')
  original=checked(P/'source/org/trillionnium/hepta/hcsn/renewal/LeasedStemF64.java','9be5bb2e433467ac9fac3b0a156e7feba8c02ae3ec47f5a41d85d8bb2fd5e5d7')
  mixed=checked(D/'source-r2/org/trillionnium/hepta/hcsn/renewal/LeasedStemGlesMixed.java','036279b34176bb4833024e6da142a433078e5cf572e9bd43670d4bcb0374e1e6')
  test=checked(D/'tests/org/trillionnium/hepta/hcsn/renewal/LeasedStemMixedQualification.java','b5c39b4256cd3ea5ca1534d9a9c8329d93992211ed670b3c8dce3fb7ff6abef5')
  refjar=checked(P/'build-r1/leased-stem-f64.jar','93e79c22db9be01ec600ff11e269f6691b931f37510246b5edd69db4f7ebd564')
  model=checked(P/'reference-r1/leased-stem-java-f64.bin','101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6')
  fixture=checked(P/'reference-r1/sequences-f64.bin','2bba29ef17c67a2fba447ca0aed60e1fcb83743cafc0d4771af1b375cb49c3ac')
  ro=checked(P/'reference-r1/fixture-readout-only.bin','c49f29693f34dc833b9363401239306b14d1a4ab69f342daa6e30b36d66a1cc8')
  co=checked(P/'reference-r1/fixture-changed-core.bin','260c951d0393f8b286aab4b052dd1bf16ac6c9c8992d1192bfd29d86cf9354c8')
  cfg=json.loads(checked(R/'app-candidate016/inputs-r2.json','ea745f874a4754af4a9061ea0dd67123a9a3e7bf94d52f37c41217c08eee3e78').read_text())
  def tool(v):
   p=checked(v['path'],v['sha256']);assert p.is_relative_to(R/'app-candidate013');return p
  java=tool(cfg['pins']['java']);javac=tool(cfg['pins']['javac']);android=tool(cfg['pins']['android_jar'])
  old=original.read_text();new=mixed.read_text();proof=[]
  def ok(condition,name):assert condition,name;proof.append(name)
  for signature in ['public State initial()','public State restoreState(','private void validate(','private static final class Reader','private static int[] shape(','private static String[] names()','public static final class State','public static final class Result']:
   ok(body(old,signature)==body(new,signature),'exact original F64 '+signature)
  inv=body(new,'private Result stepInternal(')
  replacements={'dense(0,x,originalDeadlineNanos)':'dense(arrays[0], x, arrays[1], WIDTH)','dense(k,u,originalDeadlineNanos)':'dense(arrays[k], u, arrays[k+1], WIDTH)','dense(k+2,u,originalDeadlineNanos)':'dense(arrays[k+2], u, arrays[k+3], WIDTH)','dense(k+4,u,originalDeadlineNanos)':'dense(arrays[k+4], u, arrays[k+5], WIDTH)','dense(k+6,mix,originalDeadlineNanos)':'dense(arrays[k+6], mix, arrays[k+7], WIDTH)','dense(18,features,originalDeadlineNanos)':'dense(arrays[18],features,null,OUTPUTS)'}
  for a,z in replacements.items():ok(inv.count(a)==1,'unique dense site '+a);inv=inv.replace(a,z)
  ok(inv==body(old,'public Result step('),'all F64 step arithmetic exact after six source call-site inversions (ten runtime dense calls)')
  ok('sum += w[i * x.length + j]' not in new,'CPU dense body removed')
  ok('public static LeasedStemGlesMixed loadShared(' in new and 'public static LeasedStemGlesMixed loadStandalone(' in new,'explicit public mode loaders')
  ok('private static LeasedStemGlesMixed load(' in new,'test injection factory not public API')
  for api in ['loadShared','loadStandalone']:
   s=body(new,'public static LeasedStemGlesMixed '+api+'(')
   ok('LeasedStemAdrenoDense.' in s and 'catch' not in s,'public '+api+' only Adreno route with no fallback')
  save(O/'F64-PRESERVATION.json',{'pass':True,'checks':proof,'reference':pin(original),'actual_mixed_source':pin(mixed)})
  C=O/'classes';C.mkdir();empty=O/'empty';empty.mkdir()
  run('compile-tests',[javac,'--release','17','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',empty,'-cp',os.pathsep.join(map(str,[jar,refjar,android])),'-d',C,test])
  raw=run('numeric-and-lifecycle',[java,'-Xverify:all','-Xlog:class+load=info:file='+str(O/'class-load.log'),'-cp',os.pathsep.join(map(str,[C,jar,refjar,android])),'org.trillionnium.hepta.hcsn.renewal.LeasedStemMixedQualification',model,sha(model),'58271c3b2e804d9e6724a97ed5aea2a0c21459144a26b5c234e58169ae4d8b09',fixture,ro,co,jar])
  report=json.loads(raw);assert report['pass'] and report['events']==2688 and report['numeric_scalars']==1115520 and report['gpu_calls']==0 and not report['actual_gl_driver_executed']
  save(O/'NUMERIC-RESULT.json',report)
  res.update({'pass':True,'actual_jar':pin(jar),'actual_numeric_report':report,'production_sources':b['sources'],'test_source':pin(test),'reference_preservation':pin(O/'F64-PRESERVATION.json'),'inputs':[pin(p) for p in [model,fixture,ro,co,refjar,original,build]],'script':pin(__file__),'scope':'HOST internal mock dense (separate/FMA) with actual mixed core; not GPU, driver or phone acceptance'})
 except BaseException as e:res.update(error=repr(e),traceback=traceback.format_exc())
 save(O/'RESULT.json',res);print(json.dumps({'pass':res['pass'],'result':pin(O/'RESULT.json'),'error':res.get('error')}),flush=True);return 0 if res['pass'] else 1
if __name__=='__main__':raise SystemExit(main())
