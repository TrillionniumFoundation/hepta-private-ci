import argparse,hashlib,json,os,pathlib,subprocess,struct,traceback
R=pathlib.Path('/home/qq/hepta-razr-final-e20-20261229')
D=pathlib.Path('/tmp/hepta-leased-qnn-precision-r5-e20-20261231-r1')
P=pathlib.Path('/tmp/hepta-leased-qnn-20261231-r1')
T=R/'npu-toolchain-r2/android-toolchain/android-ndk-r26c/toolchains/llvm/prebuilt/linux-x86_64'
INC=R/'npu-notes-r1/qairt-2.37-subset/include/QNN'
CRT=R/'npu-app-jni-r1/toolchain-additions'
def pin(p,expected=None):
 b=pathlib.Path(p).read_bytes();h=hashlib.sha256(b).hexdigest()
 if expected is not None:assert h==expected,str(p)
 return dict(path=str(p),bytes=len(b),sha256=h)
def put(p,b):
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(p)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--out',required=True);a=ap.parse_args()
 O=pathlib.Path(a.out);assert O.parent==D;O.mkdir(mode=0o700,exist_ok=False)
 report=dict(schema='hepta.leased-qnn.host-build.v1',passed=False,phone_operations=0,qnn_runtime_calls=0,
  actual_backend_validation_executed=False,actual_graph_finalize_executed=False,weights_modified=False,
  fallback_implemented=False,ordinary_app_admission_implemented=False,commands=[],inputs=[])
 def run(name,args,env=None):
  args=list(map(str,args));put(O/(name+'.ARGV.json'),(json.dumps(args,indent=2)+'\n').encode())
  q=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,timeout=180)
  put(O/(name+'.stdout'),q.stdout);put(O/(name+'.stderr'),q.stderr)
  report['commands'].append(dict(name=name,returncode=q.returncode))
  if q.returncode:raise RuntimeError(name+' exit '+str(q.returncode)+' '+q.stderr.decode(errors='replace')[-6000:])
  return q
 try:
  report['inputs'] += [pin(T/'bin/clang','f3efa06beda3d4c46863f1bb37e6e563a5c39760f9ea5a311be7eeed05a6d095'),
   pin(T/'bin/lld','1c46a84a1c7144c12942997daf51d9ef5843cbd11898fd546f1e9d60600813fc'),
   pin(CRT/'crtbegin_so.o','17ff905ff94f31c0e51c6975b6111064e2655bba5c29a514a0734e757141ee81'),
   pin(CRT/'crtend_so.o','60ac71634f21a7b2ba70e0c60deaaeee2058f4aa06b7000dc63677771a87c3b6')]
  for p in sorted((D/'source-r5').glob('*')):report['inputs'].append(pin(p))
  for p in sorted(INC.rglob('*.h')):report['inputs'].append(pin(p))
  params=P/'parameters-r1'
  assert params.exists(), 'Pinned original parameter export is required'
  export=json.loads((params/'PARAMETER-EXPORT.json').read_text())
  assert export['passed'] and export['source_weights_modified'] is False
  for item in export['source_inputs']:report['inputs'].append(pin(item['path'],item['sha256']))
  report['parameter_export']=pin(params/'PARAMETER-EXPORT.json');report['inputs'].append(pin(params/'lsq_parameters.c',export['generated']['sha256']))
  sources=[D/'source-r5/lsq_model.c',D/'source-r5/lsq_qnn_bank.c',D/'source-r5/lsq_precision.c',D/'source-r5/lsq_output_guard.c',params/'lsq_parameters.c']
  common=['-std=c11','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',
   '-ffp-contract=off','-fno-fast-math','-fPIC','-shared','-fno-short-enums',
   '-I'+str(INC),'-I'+str(D/'source-r5')]
  host=O/'libhepta_leased_qnn_host.so'
  run('host-compile',['/usr/bin/cc']+common+sources+['-pthread','-lm','-Wl,--no-undefined','-o',host])
  env=dict(os.environ);env['LD_LIBRARY_PATH']=str(T/'lib')+':'+str(T/'lib64');env['TMPDIR']=str(O)
  android=O/'libhepta_leased_qnn_fp16_math.so'
  args=[T/'bin/clang','--target=aarch64-linux-android31','--sysroot='+str(T/'sysroot'),
    '-B'+str(CRT)+'/']+common+['-Wl,-soname,libhepta_leased_qnn_fp16_math.so','-Wl,-z,max-page-size=16384',
    '-Wl,-z,relro,-z,now','-Wl,--no-undefined']+sources+['-lm','-o',android]
  run('android-compile',args,env)
  raw=android.read_bytes();assert raw[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<HH',raw,16)==(3,183)
  pos=struct.unpack_from('<Q',raw,32)[0];size,count=struct.unpack_from('<HH',raw,54)
  segments=[struct.unpack_from('<IIQQQQQQ',raw,pos+i*size) for i in range(count)]
  aligns=[s[7] for s in segments if s[0]==1];assert aligns and min(aligns)>=16384
  assert not any(s[0]==3 for s in segments)
  q=run('android-symbols',['/usr/bin/readelf','--dyn-syms','-W',android])
  for name in ['lsq_step','lsq_bank_open','lsq_bank_close','lsq_control_retire']:
   assert name in q.stdout.decode()
  report.update(passed=True,host_library=pin(host),android_library=pin(android),load_alignment=aligns,
   source_parameter_scalar_counts={'stem_f32':37380,'stem_f64':30,'separate_phone_head_f32':1988},
   precision_profiles=[{'profile':3216,'tensor_bits':32,'math_bits':16},{'profile':1616,'tensor_bits':16,'math_bits':16}],fp32_math_unsupported=True,hardware_precision_observed=False,graph_topology={'graphs':11,'nodes_per_graph':1,'tensors_per_graph':4,'operator':'FullyConnected'},
   ordinary_app_admission_implemented=False,scope='Cross-compiled FP16-math candidate and HOST ABI only; neither real HTP tensor-I/O profile has been executed.')
 except Exception as e:
  report['error']=type(e).__name__+': '+str(e);report['traceback']=traceback.format_exc()
 result=put(O/'RESULT.json',(json.dumps(report,indent=2)+'\n').encode())
 print(json.dumps(dict(result=result,passed=report['passed'],error=report.get('error'))))
 return 0 if report['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
