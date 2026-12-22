import pathlib,json,hashlib,struct,time
root=pathlib.Path('/home/qian-qi/hepta-online-schur-qualification-d01ae8c518bc-v1/execution-bundle-v1')
out=root/'execution-v1'
destination=root.parent/'readback-v1'
destination.mkdir(exist_ok=False)
checks=[]
started=time.process_time()
def check(name,ok,detail=None):
 checks.append({'name':name,'passed':bool(ok),'detail':detail})
 if not ok:raise AssertionError(name)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def decode_exact(raw):
 magic=b'HEPTA-SCHUR-Q1\0'
 if not raw.startswith(magic):raise ValueError('exact magic')
 pos=len(magic);count=0;bits=0
 while pos<len(raw):
  if pos+9>len(raw):raise ValueError('exact header')
  sign=raw[pos];a,b=struct.unpack_from('<II',raw,pos+1);pos+=9
  if sign not in (0,1) or not 1<=a<=2048 or not 1<=b<=2048 or pos+a+b>len(raw):raise ValueError('exact bounds')
  n=int.from_bytes(raw[pos:pos+a],'big');d=int.from_bytes(raw[pos+a:pos+a+b],'big');pos+=a+b
  if not d or (sign and not n):raise ValueError('denominator/negative zero')
  if a!=max(1,(n.bit_length()+7)//8) or b!=max(1,(d.bit_length()+7)//8):raise ValueError('nonminimal encoding')
  bits=max(bits,n.bit_length(),d.bit_length());count+=1
 if pos!=len(raw) or count!=511:raise ValueError('exact count')
 return {'rationals':count,'max_integer_bits':bits}
status='failed';failure=None;summary={}
try:
 freeze=root/'EXECUTION_FREEZE.json'
 check('freeze',sha(freeze)=='c0d1466da44048d9ecc62ba2bd84552b8a20e09d5aec83216611b2a21537f010')
 for row in json.loads(freeze.read_bytes())['files']:
  p=root/row['path'];check('source.'+row['path'],p.stat().st_size==row['bytes'] and sha(p)==row['sha256'])
 manifest=json.loads((out/'OUTPUT_MANIFEST.json').read_bytes())
 expected={r['path']:r for r in manifest['files']}
 actual={str(p.relative_to(out)) for p in out.rglob('*') if p.is_file()}
 check('output_roster',actual==set(expected)|{'OUTPUT_MANIFEST.json'})
 for rel,r in expected.items():
  p=out/rel;check('output.'+rel,p.stat().st_size==r['bytes'] and sha(p)==r['sha256'])
 launch=json.loads((out/'LAUNCH_RESULT.json').read_bytes())
 counts=json.loads((out/'COUNTS.json').read_bytes())
 stages=json.loads((out/'STAGES.json').read_bytes())
 result=json.loads((out/'RESULT.json').read_bytes()) if (out/'RESULT.json').exists() else None
 summary={'launch':launch,'counts':counts,'stage_count':len(stages),
  'stage_statuses':{s:sum(x['status']==s for x in stages) for s in sorted({x['status'] for x in stages})},
  'result':result,'output_files':len(actual),'output_bytes':sum(p.stat().st_size for p in out.rglob('*') if p.is_file())}

 if launch['status']=='succeeded':
  check('passed_core',result is not None and result['status']=='passed')
  check('completed_all_counts',counts['count_gate_entered'] and counts['count_gate_completed'])
  check('all_stages',len(stages)==171)
  plan=json.loads((root/'OUTPUT_SHAPES_AND_COUNTS_V1.json').read_bytes())
  for name,n in plan['expected_kernel_counts'].items():
   check('count.'+name,counts['kernel_counts'].get(name)==n)
  exact=[]
  for c in (4,5,6,7):
   decoded=decode_exact((out/('cell_%d/BASELINE_REDUCED.exactbin'%c)).read_bytes())
   check('baseline_encoding.%d'%c,decoded['rationals']==511,decoded)
   exact.append({'cell':c,**decoded})
   for mode in ('full','rebased'):
    for mask in range(4):
     a=out/('cell_%d/cell%d_%s_mask_%d.f64le'%(c,c,mode,mask))
     b=root/('reference/cell_%d/mask_%d/COEFFICIENTS.f64le'%(c,mask))
     check('face_original_bytes.%d.%s.%d'%(c,mode,mask),a.read_bytes()==b.read_bytes())
  summary['baseline_serialization']=exact
 status='passed_readback'
except BaseException as e:failure=type(e).__name__+': '+str(e)
record={'status':status,'failure':failure,'checks':checks,'summary':summary,
 'cpu_seconds':time.process_time()-started,'solver_calls':0,'model_calls':0,
 'role':'stored bytes/serialization/counters only; no mathematical refit'}
data=(json.dumps(record,sort_keys=True,indent=2)+'\n').encode()
(destination/'READBACK.json').open('xb').write(data)
print(json.dumps({'status':status,'failure':failure,'checks':len(checks),'readback_sha256':hashlib.sha256(data).hexdigest(),'launch_status':summary.get('launch',{}).get('status')}))
raise SystemExit(0 if status=='passed_readback' else 1)
