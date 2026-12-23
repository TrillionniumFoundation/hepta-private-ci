"""Exact necessary boxed-head margin bounds on the original sign0 training inputs."""
import hashlib,json,os,struct,sys,traceback
from fractions import Fraction as F
from pathlib import Path
B=Path('/home/qian-qi/.local/state/hepta-output-portfolio-54bd/head_geometry_readonly_v1')
PINS={'sites/frozen_sites.json':(46644,'66b6a4a5bc6cc063fcd204c83af8796b50c0eb123380c9bb428efb4e29200387'),'sites/labels.json':(1320,'464c74ae183f4b6fe016cdae29161d26b27753135251889afc236bd1932cc15a')}
def canon(x): return (json.dumps(x,sort_keys=True,indent=2)+chr(10)).encode()
def write(p,x):
 data=canon(x)
 with p.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
 return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
def ratio(x):return [x.numerator,x.denominator]
def read_inputs():
 ans={};ids={}
 for name,(n,h) in PINS.items():
  raw=(B/'originals'/name).read_bytes();assert(len(raw),hashlib.sha256(raw).hexdigest())==(n,h)
  ans[name]=json.loads(raw);ids[name]={'bytes':n,'sha256':h}
 return ans,ids
out=B/'root_pairs_exact_v1';out.mkdir(mode=0o700)
passed=False
try:
 inp,before=read_inputs()
 write(out/'SOURCE.py.identity.json',{'bytes':len(Path(__file__).read_bytes()),'sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})
 src=Path(__file__).read_bytes()
 with (out/'SOURCE.py').open('xb') as f:f.write(src);f.flush();os.fsync(f.fileno())
 write(out/'INPUT_BEFORE.json',before)
 sites=inp['sites/frozen_sites.json'];ls=inp['sites/labels.json']
 assert len(sites['sites'])==152 and sites['context_order']==list(range(8,16))
 roots={r['context_index']:r for r in sites['sites'] if r['sign']==0}
 assert len(roots)==8 and all(r['node_index']==0 and r['payload_index']==0 for r in roots.values())
 labels={r['context_index']:bytes.fromhex(r['utf8_hex']) for r in ls['labels']}
 for r in ls['labels']:
  b=labels[r['context_index']];assert len(b)==r['bytes'] and hashlib.sha256(b).hexdigest()==r['sha256']
 vectors={c:tuple(F(float(v)) for v in struct.unpack('<16f',bytes.fromhex(r['state_f32_hex']))) for c,r in roots.items()}
 pairs=[]
 for a in range(8,16):
  for b in range(a+1,16):
   ta=tuple(labels[a])+(256,);tb=tuple(labels[b])+(256,)
   conflicts=[j for j in range(min(len(ta),len(tb))) if ta[j]!=tb[j]]
   assert conflicts
   d=sum((abs(x-y) for x,y in zip(vectors[a],vectors[b])),F(0));m=4*d
   pairs.append({'context_pair':[a,b],'state_sha256':[hashlib.sha256(bytes.fromhex(roots[c]['state_f32_hex'])).hexdigest() for c in(a,b)],'conflicting_active_positions':conflicts,'first_byte_conflict':ta[0]!=tb[0],'l1_exact':ratio(d),'common_margin_upper_exact':ratio(m),'common_margin_upper':float(m),'first_byte_targets':[ta[0],tb[0]],'state_words':[roots[a]['state_f32_hex'],roots[b]['state_f32_hex']]})
 ordered=sorted(pairs,key=lambda r:F(*r['common_margin_upper_exact']))
 first=sorted([r for r in pairs if r['first_byte_conflict']],key=lambda r:F(*r['common_margin_upper_exact']))
 result={'schema':'saved-sign0-box-margin-diagnostic-v1','all_pairs':pairs,'nearest_any_active_token':ordered[0],'nearest_first_byte':first[0],'pairs':len(pairs),'first_byte_conflicting_pairs':len(first),'margin1_impossible_pairs':sum(F(*r['common_margin_upper_exact'])<1 for r in pairs),'minimum_common_margin_upper':ordered[0]['common_margin_upper'],'maximum_common_margin_upper':ordered[-1]['common_margin_upper'],'bound_B':4,'source_features_original_saved_f32':True,'tanh_reconstructed':False,'model_execution':False,'eval_read':False,'no_multiclass_feasibility_claim':True,'original_first_byte_true_vs_EOS_loss_is_different':True}
 write(out/'RESULT.json',result)
 _,after=read_inputs();write(out/'INPUT_AFTER.json',after);assert before==after
 passed=True
 print(json.dumps({k:result[k] for k in('schema','pairs','first_byte_conflicting_pairs','margin1_impossible_pairs','minimum_common_margin_upper','maximum_common_margin_upper','nearest_any_active_token','nearest_first_byte')},sort_keys=True))
except BaseException:
 write(out/'FAILURE.json',{'traceback':''.join(traceback.TracebackException.from_exception(sys.exc_info()[1],capture_locals=False).format())})
 raise
finally:
 write(out/'TERMINAL.json',{'passed':passed,'no_model_or_eval_execution':True})
