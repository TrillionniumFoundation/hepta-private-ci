from pathlib import Path
import hashlib,json,os,subprocess,struct,traceback,zipfile
R=Path("/home/qq/hepta-razr-final-e20-20261229");D=R/'hcsn-renewal-gles-phone-head-r1';G=R/'hcsn-renewal-gles-candidate-r1';T=Path(__file__).resolve().parent;P=R/'hcsn-renewal-phone-port-r1'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pin(p):p=Path(p);return dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))
def checked(p,h):
 p=Path(p);assert p.is_file() and not p.is_symlink() and sha(p)==h,(p,sha(p));return p
def save(p,v):
 with Path(p).open('x') as f:json.dump(v,f,indent=2);f.write('\n')
def dex_classes(raw):
 assert raw[:4]==b'dex\n' and len(raw)>=112 and struct.unpack_from('<I',raw,32)[0]==len(raw)
 def u32(o):return struct.unpack_from('<I',raw,o)[0]
 def string(o):
  for _ in range(5):
   v=raw[o];o+=1
   if v<128:break
  else:raise AssertionError('uleb')
  end=raw.index(b'\0',o);return raw[o:end].decode('utf8')
 count,off=u32(56),u32(60);strings=[string(u32(off+4*i)) for i in range(count)]
 count,off=u32(64),u32(68);types=[strings[u32(off+4*i)] for i in range(count)]
 count,off=u32(96),u32(100);return [types[u32(off+32*i)] for i in range(count)]
def checked_cas_backport(raw):
 def i(o):return struct.unpack_from('<I',raw,o)[0]
 def h(o):return struct.unpack_from('<H',raw,o)[0]
 def u(o):
  r=0
  for n in range(5):
   v=raw[o];o+=1;r|=(v&127)<<(n*7)
   if v<128:return r,o
  raise AssertionError('bounded DEX uleb')
 def string(o):
  _,o=u(o);return raw[o:raw.index(0,o)].decode('utf8')
 strings=[string(i(i(60)+4*j)) for j in range(i(56))]
 types=[strings[i(i(68)+4*j)] for j in range(i(64))]
 def proto(j):
  o=i(76)+12*j;params=i(o+8);v=[]
  if params:v=[types[h(params+4+2*n)] for n in range(i(params))]
  return '('+''.join(v)+')'+types[i(o+4)]
 methods=[]
 for j in range(i(88)):
  o=i(92)+8*j;methods.append(types[h(o)]+'->'+strings[i(o+4)]+proto(h(o+2)))
 name='Lorg/trillionnium/hepta/hcsn/renewal/LeasedStemPhoneGlesMixed$$ExternalSyntheticBackportWithForwarding0;'
 found=[]
 for j in range(i(96)):
  o=i(100)+32*j
  if types[i(o)]==name:found.append(o)
 assert len(found)==1
 co=found[0];assert i(co+4)==4113 and types[i(co+8)]=='Ljava/lang/Object;' and i(co+12)==0
 data=i(co+24);count_positions=[];counts=[]
 for n in range(4):
  count_positions.append(data);v,data=u(data);counts.append(v)
 assert counts==[0,0,1,0]
 method,data=u(data);flag_offset=data;flags,data=u(data);code,data=u(data)
 assert flags==4105 and methods[method]==name+'->m(Ljava/util/concurrent/atomic/AtomicReference;Ljava/lang/Object;Ljava/lang/Object;)Z'
 assert h(code)==4 and h(code+2)==3 and h(code+4)==3 and h(code+6)==0 and i(code+12)==16
 compare=methods.index('Ljava/util/concurrent/atomic/AtomicReference;->compareAndSet(Ljava/lang/Object;Ljava/lang/Object;)Z')
 get=methods.index('Ljava/util/concurrent/atomic/AtomicReference;->get()Ljava/lang/Object;')
 words=list(struct.unpack_from('<16H',raw,code+16))
 expected=[0x306e,compare,0x321,0xa,0x38,0x4,0x1112,0x10f,0x106e,get,0x1,0xc,0x2032,0xfff4,0x112,0x10f]
 assert words==expected
 return dict(class_name=name,method=methods[method],flags=flags,class_flags=i(co+4),normalized_instructions=['invoke compareAndSet(reference, expected, update)','if success return true','invoke get(reference)','if identity equals expected retry original CAS','return false'],code_offset=code,code_words=words,class_def_offset=co,count_positions=count_positions,method_flags_offset=flag_offset,no_matrix_or_GPU_behavior=True)

def main():
 O=T/'probe-build-r2';O.mkdir(mode=0o700);result={'schema':'hepta.renewal-gles-phone.historical-standalone-probe-host-build.v1','pass':False,'phone_calls':0,'signing_calls':0,'device_install_calls':0}
 def run(label,args,executable=None):
  args=list(map(str,args));save(O/(label+'.ARGV.json'),dict(argv=args,executable=str(executable) if executable else None))
  p=subprocess.run(args,executable=executable,stdin=subprocess.DEVNULL,capture_output=True,timeout=150)
  (O/(label+'.stdout')).write_bytes(p.stdout);(O/(label+'.stderr')).write_bytes(p.stderr);print(label,p.returncode,flush=True)
  assert p.returncode==0,(label,p.stderr.decode(errors='replace')[-12000:]);return p.stdout
 try:
  core=checked(D/'build-r1/leased-stem-gles-phone.jar','ea92a332c1f2405edbc35538231af3599e7e3fd0580b65b251a0704f77c381ff')
  src=checked(T/'LeasedStemPhoneTrajectoryProbe.java','7a5f82afa6bd28e3ea11aad27039f388a39cc9e9d06dc3b1309e140b217a5f85')
  cfg=json.loads(checked(R/'app-candidate016/inputs-r2.json','ea745f874a4754af4a9061ea0dd67123a9a3e7bf94d52f37c41217c08eee3e78').read_text())
  def tool(v):
   p=checked(v['path'],v['sha256']);assert p.is_relative_to(R/'app-candidate013');return p
  java=tool(cfg['pins']['java']);javac=tool(cfg['pins']['javac']);android=tool(cfg['pins']['android_jar']);d8=tool(cfg['pins']['d8_jar'])
  C=O/'classes';C.mkdir();A=O/'android-api-classes';A.mkdir();empty=O/'empty';empty.mkdir()
  run('probe-javac',[javac,'--release','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',empty,'-cp',os.pathsep.join(map(str,[core,android])),'-d',C,src])
  run('probe-android-api-javac',[javac,'-source','8','-target','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',empty,'-bootclasspath',android,'-cp',core,'-d',A,src])
  mainclass='org/trillionnium/hepta/hcsn/renewal/LeasedStemPhoneTrajectoryProbe.class'
  probeclasses=sorted(p.relative_to(C).as_posix() for p in C.rglob('*.class'))
  expected_probe={mainclass}|{mainclass[:-6]+'$'+n+'.class' for n in ('Episode','Row','Pair','Fixture')}
  assert set(probeclasses)==expected_probe
  combined=O/'numeric-probe-classes.jar'
  with zipfile.ZipFile(core) as old,zipfile.ZipFile(combined,'x') as new:
   for entry in old.infolist():new.writestr(entry,old.read(entry.filename))
   for member in probeclasses:
    q=zipfile.ZipInfo(member,(2026,12,30,0,0,0));q.compress_type=zipfile.ZIP_DEFLATED;q.external_attr=0o100644<<16;new.writestr(q,(C/member).read_bytes())
  with zipfile.ZipFile(core) as old,zipfile.ZipFile(combined) as new:
   assert len(new.namelist())==len(set(new.namelist())) and set(new.namelist())==set(old.namelist())|expected_probe
   for n in old.namelist():assert old.read(n)==new.read(n)
   expected={'L'+n[:-6]+';' for n in new.namelist() if n.endswith('.class')}
   assert all(s.startswith('Lorg/trillionnium/hepta/hcsn/renewal/') for s in expected)
  dex=O/'dex';dex.mkdir()
  run('d8',[java,'-cp',d8,'com.android.tools.r8.D8','--release','--min-api','28','--lib',android,'--output',dex,combined])
  assert {p.name for p in dex.iterdir()}=={'classes.dex'}
  dexraw=(dex/'classes.dex').read_bytes();dexnames=dex_classes(dexraw)
  backport=checked_cas_backport(dexraw)
  assert len(dexnames)==len(set(dexnames)) and set(dexnames)==expected|{backport['class_name']}
  damaged=[]
  for label,offset,value in [
    ('changed CAS invoke',backport['code_offset']+16+2,0),
    ('changed equality branch',backport['code_offset']+16+26,0),
    ('changed expected receiver',backport['code_offset']+16+4,0),
    ('changed success return',backport['code_offset']+16+12,0),
    ('changed method flags',backport['method_flags_offset'],0),
    ('unexpected static field',backport['count_positions'][0],1)]:
   mutant=bytearray(dexraw);mutant[offset]=value
   try:checked_cas_backport(mutant)
   except (AssertionError,IndexError,ValueError,struct.error):damaged.append(label)
   else:raise AssertionError('backport corruption accepted: '+label)
  save(O/'DEX-CAS-BACKPORT-QUALIFICATION.json',{'pass':True,'exact_backport':backport,'damaged_controls':damaged,'original_inventory_gate_failure_preserved':str(G/'probe-build-r1/RESULT.json'),'missing_original_classes':[]})
  executable=O/'leased-stem-gles-phone-trajectory-probe-dex.jar'
  with zipfile.ZipFile(executable,'x') as z:
   q=zipfile.ZipInfo('classes.dex',(2026,12,30,0,0,0));q.compress_type=zipfile.ZIP_DEFLATED;q.external_attr=0o100644<<16;z.writestr(q,(dex/'classes.dex').read_bytes())
  model=checked(P/'reference-r1/leased-stem-java-f64.bin','101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6')
  fixture=checked(T/'historical-phone-gpu-fixture.bin','c13b14c786d495ced1808c9652dc63203e2681174a973c0c6e751f6e0434c1fc')
  phone=checked(R/'hcsn-renewal-masked-readout-candidate-r2/experiment-r1/phone-readout-edited.f32le','936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929')
  mock_result=checked(T/'qualification-gl-lifecycle-r1/RESULT.json','059dd28a71e674f18d76a653110f25c9d23b0bfbf41c4b50acdc26b2ea20d437')
  assert json.loads(mock_result.read_text())['pass']
  mock=T/'qualification-gl-lifecycle-r1/classes'
  aosp=checked(R/'app-candidate013/qualification-final-r3/runtime/aosp-android16-json.jar','1a17f2ecbdae2f8107367d687e123f5e02abad2d5e3a6ad59519c71e03160d2b')
  raw=run('probe-entry-HOST-MOCK-ONLY',['hepta-renewal-gles-0123456789abcdef0123456789abcdef','-Xverify:all','-cp',os.pathsep.join(map(str,[mock,aosp,combined,android])),'org.trillionnium.hepta.hcsn.renewal.LeasedStemPhoneTrajectoryProbe',model,sha(model),phone,sha(phone),fixture,sha(fixture),'120000'],java)
  probe=json.loads(raw);assert probe['pass'] and probe['numeric_pass'] and probe['cleanup_known'] and probe['rows_completed']==41 and probe['numeric_scalars_compared']==18163 and 'HOST MOCK' in probe['runtime_profile'] and not probe['selected_for_business']
  save(O/'HOST-MOCK-PROBE-ENTRY-RESULT.json',{'pass':True,'scope':'entry logic under previously qualified HOST mock EGL/GLES only','actual_device_or_GPU_execution':False,'raw_probe_report':probe})
  test=checked(T/'tests/PhoneTrajectoryParserQualification.java','c3a52a1f1cd9209b40b1f1f8d2241af3ebd4b50b31fa99f0cbe91a506b2965c3')
  offsets=checked(T/'FIXTURE-OFFSETS.private.json','5f5de7dae1c55a74e54c8cef8144930b4f8534c5ed6d8fc8723c5521c4b6466d')
  tests=O/'test-classes-only';tests.mkdir()
  run('parser-test-javac',[javac,'--release','17','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',empty,
   '-cp',os.pathsep.join(map(str,[mock,aosp,combined,android])),'-d',tests,test])
  parser=json.loads(run('parser-boundaries',[java,'-Xverify:all','-cp',os.pathsep.join(map(str,[tests,mock,aosp,combined,android])),
   'org.trillionnium.hepta.hcsn.renewal.PhoneTrajectoryParserQualification',fixture,sha(fixture),offsets,sha(offsets),combined]))
  assert parser['pass'] and parser['rejections']==24 and parser['phone_calls']==parser['gpu_calls']==0
  save(O/'PARSER-QUALIFICATION.json',{'pass':True,'test_source':pin(test),'offsets':pin(offsets),'report':parser})
  result.update({'pass':True,'parser_qualification':pin(O/'PARSER-QUALIFICATION.json'),'source':pin(src),'core_jar':pin(core),'numeric_classes_jar':pin(combined),'standalone_dex_jar':pin(executable),'dex':pin(dex/'classes.dex'),'dex_class_inventory':dexnames,'exact_canonical_D8_CAS_backport':pin(O/'DEX-CAS-BACKPORT-QUALIFICATION.json'),'core_class_bytes_preserved':True,'no_legacy_or_mock_classes_packaged':True,'android_min_api':28,'inputs':[pin(model),pin(phone),pin(fixture)],'host_mock_entry_report':pin(O/'HOST-MOCK-PROBE-ENTRY-RESULT.json'),'actual_device_probe_pending':True,'script':pin(__file__),'toolchain':[pin(java),pin(javac),pin(android),pin(d8)]})
 except BaseException as e:result.update(error=repr(e),traceback=traceback.format_exc())
 save(O/'RESULT.json',result);print(json.dumps({'pass':result['pass'],'result':pin(O/'RESULT.json'),'dex_jar':result.get('standalone_dex_jar'),'error':result.get('error')}),flush=True);return 0 if result['pass'] else 1
if __name__=='__main__':raise SystemExit(main())
