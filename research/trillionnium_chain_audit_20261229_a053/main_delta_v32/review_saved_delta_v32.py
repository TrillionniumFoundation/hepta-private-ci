from pathlib import Path
from fractions import Fraction as F
import hashlib,json,struct,time,resource,os,xml.etree.ElementTree as ET
P=Path(__file__).resolve().parent; start=time.monotonic(); checks=[]; files=[]; bodies={}
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456)); resource.setrlimit(resource.RLIMIT_CPU,(20,25))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
def ck(n,v):
 checks.append({'name':n,'passed':bool(v)})
 if not v:raise AssertionError(n)
def sha(b):return hashlib.sha256(b).hexdigest()
def raw(s):
 a=[v for k,v in bodies.items() if k.endswith(s)];ck('unique '+s,len(a)==1);return a[0]
def obj(s):return json.loads(raw(s))
try:
 expected={x['path']:x['after'] for x in json.loads((P/'COMPLETE_FILE_DIFF.json').read_text())}
 for f in sorted((P/'file-responses').glob('*.json')):
  a=json.loads(f.read_text());n=a['path'];r=a['response']['structuredContent'];b=r['content'].encode()
  g=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
  ck('Git bytes '+n,g==r['sha']==expected[n]['sha'] and len(b)==expected[n]['size'])
  d=P/'selected'/n;d.parent.mkdir(parents=True,exist_ok=True);d.write_bytes(b);bodies[n]=b
  files.append({'path':n,'bytes':len(b),'sha256':sha(b),'git_blob':g})
 r8=obj('stationary_rate_edit_20261230_r8/run_v1/RESULTS.json');scalar={}
 ck('R8 eight reported gates',r8['accepted'] is True and len(r8['checks'])==8 and all(r8['checks'].values()))
 ck('R8 original costs',(r8['normal_solve_attempts'],r8['normal_query_attempts'])==(7,10))
 for fmt,cod,gate in [('f64','<d',F(1,10**10)),('f32','<f',F(1,10**7))]:
  x=r8[fmt+'_field'];b=bytes.fromhex(x['bytes_hex']);scalar[fmt.upper()]=b
  ck('R8 '+fmt+' stored field',sha(b)==x['sha256'] and F.from_float(struct.unpack(cod,b)[0])==F(x['c']))
  v=x['ideal_rate_interval'] if 'ideal_rate_interval' in x else x['query']['ideal_rate_interval'];lo,hi=map(F,v);e=max(abs(lo-F(1,2)),abs(hi-F(1,2)))
  ck('R8 '+fmt+' exact gate',lo<=hi and e==F(x['ideal_target_error']) and e<=gate)
 r8hash=sha(raw('stationary_rate_edit_20261230_r8/run_v1/RESULTS.json'));ck('R8 original identity',r8hash=='e91ef9af57a940bf6dad078c09d6ec3729c198306b12b855fa16c480491d053d')
 for tag,suffix in [('R9','coupled_stationary_field_20261230_r9/run_v1/output/RESULTS.json'),('R10','physical_clock_edit_20261230_r10/run_v1/output/RESULTS.json')]:
  a=obj(suffix);ck(tag+' input and scope',a['r8_results_sha256']==r8hash and a['accepted'] is True and a['adopted_by_runtime'] is False)
  ck(tag+' no new scientific calls',all(v==0 for k,v in a.items() if k.startswith('new_')));ck(tag+' two formats',len(a['formats'])==2)
  for x in a['formats']:
   fmt=x['format'];b=bytes.fromhex(x['bytes_hex']);w=8 if fmt=='F64' else 4
   dec=[F.from_float(v) for v in struct.unpack('<'+('d' if w==8 else 'f')*(len(b)//w),b)]
   ck(tag+fmt+' byte identities',len(b)==x['bytes']==x['readback_bytes'] and sha(b)==x['sha256']==x['readback_sha256'] and dec==list(map(F,x['exact_decoded_fields'])))
   if tag=='R9':
    q,e,d=map(F,(x['contraction_q'],x['true_unique_fixed_point_component_error_upper'],x['target_residual_upper']))
    ck(tag+fmt+' conditional contraction bound',0<=q<1 and e==d/(1-q) and e<=F(x['gate']))
    ck(tag+fmt+' declared domain guards',all(y['rate_box_preserved'] is True and y['target_drive_in_box'] is True for y in x['rows']))
   else:
    c,s=dec;h=F(x['physical_h']);lo,hi=map(F,x['original_ideal_mean_interval']);ck(tag+fmt+' positive fixed clock',raw is not None and b[:w]==scalar[fmt] and F(1)<=s<=F(3,2) and h==F(1,5) and lo<=hi and s*lo+h>0)
    rates=[1/(s*hi+h),1/(s*lo+h)];e=max(abs(v-F(x['target_rate'])) for v in rates)
    ck(tag+fmt+' exact rate gate',rates==list(map(F,x['ideal_physical_rate_interval'])) and e==F(x['ideal_target_error_upper']) and e<=F(x['gate']))
 a=obj('financial_shooting_consumer_20261230_r5/run_v1/science/SUMMARY.json');ck('R5 ten reported gates',a['accepted'] is True and len(a['checks'])==10 and all(x['passed'] is True for x in a['checks']))
 ck('R5 original counts',[a[k] for k in ['solves_completed','queries_completed','main_resets_completed','exp_completed']]==[1,2,1,1])
 a=obj('time_uniform_confidence_actual_v1/original_actual/TERMINAL_V1.json');ck('NDU collection failure retained',a['passed'] is False and a['scientific_tests'] is None and a['primary_error']['type']=='FileNotFoundError')
 b=raw('/recovered_existing/JUNIT.xml');x=ET.fromstring(b);ck('NDU original eight-test XML',sha(b)=='dd76ba703b65e1b76bbedd15993b916165862b3c31303ba4bd2f928cca6fe1ac' and x.attrib['uuid']=='3c88ccc4-c3d0-499b-90fa-961bc647093b' and len(x.findall('.//testcase'))==8 and x.attrib['failures']==x.attrib['errors']=='0' and not x.findall('.//failure') and not x.findall('.//error'))
 a=obj('f64_residual32_failed_actual_v1/originals/actual/RUN_RECEIPT.json');ck('NDU residual failure retained',a['passed_before_final_exit'] is False and a['scientific_passed'] is None and a['primary'] is not None)
 result={'accepted':True}
except BaseException as e:result={'accepted':False,'error':{'type':type(e).__name__,'message':str(e)}}
result.update(schema='a053-published-saved-byte-scalar-review-v32',checks=checks,selected_files=files,elapsed_seconds=time.monotonic()-start,scope='Published bytes and stored scalar rational arithmetic/JUnit only. Zero ODE/model reruns. Does not validate underlying ODE residual proof, task quality, deployment, or production adoption.')
(P/'SAVED_BYTES_AND_SCALAR_REVIEW_V32.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:result[k] for k in ['accepted','elapsed_seconds']}|{'checks':len(checks),'files':len(files),'error':result.get('error')}))
raise SystemExit(0 if result['accepted'] else 1)
