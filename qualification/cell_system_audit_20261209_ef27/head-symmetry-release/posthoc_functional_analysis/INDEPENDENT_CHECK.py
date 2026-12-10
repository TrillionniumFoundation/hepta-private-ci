import ast,hashlib,json,math,pathlib,struct,zipfile
from fractions import Fraction as F
base=pathlib.Path('/workspace/scratch/ef27b88c9cac/head_symmetry_release_research/kaggle_collected/head-symmetry-release-attempt')
p=base/'output/arrays.npz'
expected='b48938621adb6de2e7bdd99f6409ca52bfca36c8a0e628011c434973054b5a96'
assert hashlib.sha256(p.read_bytes()).hexdigest()==expected
source=base/'vendor/scripts/hepta_pred1/models.py'
source_sha=hashlib.sha256(source.read_bytes()).hexdigest()
assert source_sha=='cc0ede61a20e7b37cfa45ce375068395670da2166c8a3aec7a3a9a27dbf993aa'
members={}
def enc(q):return {'numerator':str(q.numerator),'denominator':str(q.denominator),'display_approximation':float(q)}
with zipfile.ZipFile(p) as z:
 def array(name):
  raw=z.read(name+'.npy');assert raw[:6]==b'\x93NUMPY'
  ver=tuple(raw[6:8]);assert ver in [(1,0),(2,0),(3,0)]
  width=2 if ver==(1,0) else 4
  size=int.from_bytes(raw[8:8+width],'little');start=8+width+size
  h=ast.literal_eval(raw[8+width:start].decode())
  assert h['descr']=='<f8' and not h['fortran_order']
  shape=h['shape'];assert 1<=len(shape)<=2 and all(type(n)is int and 0<n<=100 for n in shape)
  count=math.prod(shape);assert len(raw)==start+count*8
  values=struct.unpack('<'+'d'*count,raw[start:]);assert all(math.isfinite(v) for v in values)
  a=[F.from_float(v) for v in values]
  members[name+'.npy']={'shape':shape,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
  return a if len(shape)==1 else [a[i*shape[1]:(i+1)*shape[1]] for i in range(shape[0])]
 def params(prefix,width):
  d={k:array(prefix+'__p__'+k) for k in ['Wh','bh','Wy','by']}
  assert len(d['Wh'])==width+2 and all(len(r)==width for r in d['Wh'])
  assert len(d['bh'])==len(d['Wy'])==width and all(len(r)==3 for r in d['Wy'])
  d.update(w=d['Wh'][width],b=d['bh'],a=[r[0]-r[1] for r in d['Wy']],c=d['by'][0]-d['by'][1])
  return d
 def groups(d):
  g={};constants=[]
  for a,w,b in zip(d['a'],d['w'],d['b']):
   if not a:continue
   if not w:constants.append((enc(a),enc(b)));continue
   sign=1 if w>0 else -1;key=(sign*w,sign*b);g[key]=g.get(key,F(0))+sign*a
  g={k:v for k,v in g.items() if v}
  return {'nonzero_canonical_group_count':len(g),'constant_output_bias':enc(d['c']),'zero_slope_constant_terms':constants,
          'groups':[{'w':enc(w),'b':enc(b),'a':enc(a)} for (w,b),a in sorted(g.items())]}
 parent=params('parent',4)
 assert all(a==0 for a in parent['a']) and all(b==0 for b in parent['b']) and all(w!=0 for w in parent['w'])
 arms=['active_zero','active_effective','active_public','balanced_zero','balanced_effective']
 results={};directions={};all_p={}
 for arm in arms:
  before,after=params(arm+'__before',8),params(arm+'__after',8);all_p[arm]=(before,after)
  assert before['w'][:4]==before['w'][4:]==parent['w'] and all(b==0 for b in before['b'])
  A=[];P=[];B=[]
  for j in range(4):
   assert before['a'][j]+before['a'][j+4]==0
   A.append((after['a'][j]-before['a'][j])+(after['a'][j+4]-before['a'][j+4]))
   P.append(before['a'][j]*(after['w'][j]-before['w'][j])+before['a'][j+4]*(after['w'][j+4]-before['w'][j+4]))
   B.append(before['a'][j]*(after['b'][j]-before['b'][j])+before['a'][j+4]*(after['b'][j+4]-before['b'][j+4]))
  lower=sum((B[j]/2)*(abs(parent['w'][j])/(1+abs(parent['w'][j])))**2 for j in range(4))
  directions[arm]={'A':list(map(enc,A)),'P':list(map(enc,P)),'B':list(map(enc,B)),'all_B_positive':all(b>0 for b in B),
                   'all_B_zero':all(b==0 for b in B),'R1_specific_parent_tangent_distance_lower_bound':enc(lower) if all(b>=0 for b in B) else None}
  results[arm]={'before':groups(before),'after':groups(after)}
 assert directions['active_effective']['all_B_positive']
 assert all(directions[a]['all_B_zero'] for a in arms if a!='active_effective')
 public=all_p['active_public'][1]
 dw=[public['w'][j+4]-public['w'][j] for j in range(4)]
 db=[public['b'][j+4]-public['b'][j] for j in range(4)]
 assert all(w==0 for w in dw)
 upper=sum(abs(public['a'][j+4])*abs(db[j]) for j in range(4))
 result={'schema':'hepta.posthoc.independent-exact-tanh-parameter-review.v1','status':'passed','archive_sha256':expected,'original_model_source_sha256':source_sha,
         'analysis_scope':'Exact dyadic parameter interpretation; real scalar logit0-logit1 on initial fast=0/action=(t,0), via predict_from_state; not forward of an empty episode.',
         'no_numpy_import':True,'new_model_imports':0,'new_forward_or_activation_evaluations':0,'new_optimizer_steps':0,'new_scientific_tasks':0,
         'parent':groups(parent),'arms':results,'directions':directions,
         'public_four_unit_surrogate':{'construction':'Keep top w,b; sum pair output coefficients; preserve c.','all_pair_slopes_equal':True,
           'global_real_line_logodds_uniform_upper_bound':enc(upper),'pair_delta_bias':list(map(enc,db)),
           'scope':'This scalar slice only; no full-probability/all-trajectory bound asserted.'},
         'members_read':members}
assert hashlib.sha256(p.read_bytes()).hexdigest()==expected
print(json.dumps(result,sort_keys=True))
