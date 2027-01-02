import argparse,pathlib,hashlib,json,subprocess,os,traceback
R=pathlib.Path('/home/qq/hepta-razr-final-e20-20261229')
D=pathlib.Path('/tmp/hepta-leased-qnn-precision-r5-e20-20261231-r1')
P=pathlib.Path('/tmp/hepta-leased-qnn-20261231-r1')
INC=R/'npu-notes-r1/qairt-2.37-subset/include/QNN'
FIXTURE=R/'hcsn-renewal-phone-port-r1/reference-r1/sequences-f64.bin'
def pin(p,sha=None):
 b=pathlib.Path(p).read_bytes();h=hashlib.sha256(b).hexdigest()
 if sha is not None:assert sha==h,str(p)
 return dict(path=str(p),bytes=len(b),sha256=h)
def put(p,b):
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(p)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--build',required=True);ap.add_argument('--out',required=True);a=ap.parse_args()
 B=pathlib.Path(a.build);O=pathlib.Path(a.out);assert O.parent==D;O.mkdir(mode=0o700,exist_ok=False)
 report=dict(schema='hepta.leased-qnn.host-qualification.v2',passed=False,phone_operations=0,qnn_runtime_calls=0,
  real_htp_support_qualified=False,ordinary_app_admission_implemented=False,commands=[],inputs=[])
 def run(name,args):
  args=list(map(str,args));put(O/(name+'.ARGV.json'),(json.dumps(args,indent=2)+'\n').encode())
  q=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=180,env={**os.environ,'TMPDIR':str(O)})
  put(O/(name+'.stdout'),q.stdout);put(O/(name+'.stderr'),q.stderr)
  report['commands'].append(dict(name=name,returncode=q.returncode))
  if q.returncode:raise RuntimeError(name+' exit '+str(q.returncode)+' '+q.stderr.decode(errors='replace')[-5000:])
  return q
 try:
  build=json.loads((B/'RESULT.json').read_text());assert build['passed']
  report['build_result']=pin(B/'RESULT.json')
  report['inputs'].append(pin(build['host_library']['path'],build['host_library']['sha256']))
  report['inputs'].append(pin(build['android_library']['path'],build['android_library']['sha256']))
  report['inputs'].append(pin(FIXTURE,'2bba29ef17c67a2fba447ca0aed60e1fcb83743cafc0d4771af1b375cb49c3ac'))
  for item in build['inputs']:
   if item['path'].startswith(str(D)+'/'):report['inputs'].append(pin(item['path'],item['sha256']))
  for p in (D/'tests/host_numeric_r5.c',D/'tests/host_qnn_graph_r6.c'):report['inputs'].append(pin(p))
  common=['/usr/bin/cc','-std=c11','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',
    '-ffp-contract=off','-fno-fast-math','-fno-short-enums','-I'+str(D/'source-r5'),'-I'+str(INC)]
  numeric=O/'host-numeric'
  run('numeric-compile',common+[D/'tests/host_numeric_r5.c','-L'+str(B),'-lhepta_leased_qnn_host',
   '-Wl,-rpath,'+str(B),'-lm','-pthread','-o',numeric])
  q=run('numeric',[numeric,FIXTURE]);numeric_result=json.loads(q.stdout)
  assert numeric_result['passed'] and numeric_result['actual_htp_executed'] is False
  assert all(p['events']==1344 and p['scalars']==557760 and p['phone_scalars']==37632 for p in numeric_result['profiles'])
  assert [p['passes_unchanged_mixed_tolerance'] for p in numeric_result['profiles']]==[True,True,False,False]
  report['numeric']=numeric_result;report['actual_host_numeric_library']=build['host_library']
  graph=O/'host-qnn-graph'
  run('graph-compile',common+[D/'tests/host_qnn_graph_r6.c',P/'parameters-r1/lsq_parameters.c',D/'source-r5/lsq_precision.c',D/'source-r5/lsq_output_guard.c',
    '-lm','-pthread','-o',graph])
  q=run('graph',[graph]);graph_result=json.loads(q.stdout)
  assert graph_result['passed'] and graph_result['real_qnn_runtime_loaded'] is False
  report['graph']=graph_result
  report['fp32_math_unsupported']=True;report['f32_controls_are_host_only']=True
  report['passed']=True
  report['scope']='Actual compiled candidate C and immutable reference trajectories with explicit HOST arithmetic/API fixtures; no HTP device execution.'
  report['not_qualified']=['F16 numerical adoption under unchanged tolerance','Either explicit tensor-I/O profile on real FP16-math HTP',
    'ordinary App/HIA admission and JNI bridge','actual leased stem phone-head business workflow','NPU performance']
 except Exception as e:
  report['error']=type(e).__name__+': '+str(e);report['traceback']=traceback.format_exc()
 result=put(O/'RESULT.json',(json.dumps(report,indent=2)+'\n').encode())
 print(json.dumps(dict(result=result,passed=report['passed'],error=report.get('error'))))
 return 0 if report['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
