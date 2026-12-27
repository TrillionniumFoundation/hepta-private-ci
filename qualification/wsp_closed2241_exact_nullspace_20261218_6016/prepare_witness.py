"""Extract a small, byte-bound existing witness. No elimination or rank calculation."""
from pathlib import Path
from fractions import Fraction
import ast,gzip,hashlib,io,json,math,struct,zipfile

ROOT=Path(__file__).resolve().parent
WORKSPACE=ROOT.parents[1]
PINS={
 'certificate':('research_tmp/closed2241_necessary_outer_lp_20261218_v1/execution/output/EXACT_SEPARATION_CERTIFICATE.json',12770,'294735a1bf2261932ff7822d73fe56e7a8d4bf9300c242bdbffb87694eb8a1c8'),
 'outer':('research_tmp/closed2241_necessary_outer_lp_20261218_v1/execution/output/EXACT_NECESSARY_OUTER_SYSTEM.json.gz',502636,'0b1f795f689d620ce00f0b2549db13b4349eb49e6a41ca48f3057d340c64ec34'),
 'combined2241':('research_tmp/fresh128_closed854_hcapture_20261218_v1/critical_originals/output/COMBINED2241_PROTECTED_INPUTS.private.npz',914454,'bd79d65fb68943431a7ce1cb37373b4b11e504e5e22a78eba679436e03ca041b'),
}
def need(ok,why):
 if not ok:raise ValueError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(o):return (json.dumps(o,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def put(name,b):
 p=ROOT/name
 with p.open('xb') as f:f.write(b)
 return {'path':name,'bytes':len(b),'sha256':sha(b)}
def fraction(o):
 need(set(o)=={'numerator','denominator'},'fraction schema')
 n,d=int(o['numerator']),int(o['denominator']);need(str(n)==o['numerator'] and str(d)==o['denominator'] and d>0,'canonical decimal')
 f=Fraction(n,d);need(f.numerator==n and f.denominator==d,'reduced fraction');return f
def array(z,name,descr,shape,width):
 raw=z.read(name+'.npy');need(raw[:6]==b'\x93NUMPY','NPY magic')
 version=tuple(raw[6:8]);need(version in ((1,0),(2,0),(3,0)),'NPY version')
 start=10 if version==(1,0) else 12
 size=struct.unpack_from('<H' if start==10 else '<I',raw,8)[0]
 header=ast.literal_eval(raw[start:start+size].decode('utf-8' if version==(3,0) else 'latin1'))
 need(header=={'descr':descr,'fortran_order':False,'shape':shape},'NPY dtype/order/shape '+name)
 data=raw[start+size:];need(len(data)==math.prod(shape)*width,'NPY extent '+name)
 return data
def word(data,index):return f'{struct.unpack_from("<Q",data,8*index)[0]:016x}'
def main():
 raw={};bindings={}
 for key,(rel,length,digest) in PINS.items():
  p=WORKSPACE/rel;need(p.is_file() and not p.is_symlink(),'regular source '+key)
  s=p.stat();b=p.read_bytes();after=p.stat()
  need((s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),'stable source '+key)
  need(len(b)==length and sha(b)==digest,'complete original source SHA '+key)
  raw[key]=b;bindings[key]={'path':str(p),'bytes':length,'sha256':digest}
 cert=json.loads(raw['certificate']);outer=json.loads(gzip.decompress(raw['outer']))
 indices=cert['positive_indices'];weights=cert['positive_weights']
 need(len(indices)==len(weights)==50 and indices==sorted(set(indices)),'50 original ordered positive rows')
 need(len(outer['rows'])==5632,'complete original outer')
 with zipfile.ZipFile(io.BytesIO(raw['combined2241'])) as z:
  need(len(z.namelist())==len(set(z.namelist()))==10,'original NPZ member count')
  h=array(z,'hidden49','<f8',(2241,49),8);q=array(z,'BP4_q','<f8',(2241,6),8)
  labels=array(z,'desired_actions','|u1',(2241,),1);masks=array(z,'masks','|b1',(2241,6),1)
  world=array(z,'world_indices','<i4',(2241,),4);states=array(z,'local_states','<i4',(2241,),4)
 rows=[]
 for i,(k,weight) in enumerate(zip(indices,weights)):
  r=outer['rows'][k];pos=r['position'];w=r['winner'];u=r['competitor']
  need(r['row']==k and 0<=pos<2241 and w==labels[pos],'original comparison/label identity')
  need((w==1 and u in (4,5)) or (u==1 and w in (4,5)),'WAIT-only support')
  need(masks[pos*6+w]==masks[pos*6+u]==1 and r['editable_action_count']==1,'original legal/editable count')
  need(r['strict_relaxed_to_weak']==(u<w),'original first-argmax strictness')
  need(fraction(weight)>0,'original positive multiplier')
  fraction(r['rhs_for_A_times_Q_minus_R'])
  terminal=u if w==1 else w
  rows.append({'support_order':i,'original_comparison_row':k,'saved_position':pos,
    'world_index':struct.unpack_from('<i',world,4*pos)[0],'local_state':struct.unpack_from('<i',states,4*pos)[0],
    'winner':w,'competitor':u,'WAIT_sign':1 if w==1 else -1,
    'original_strict_comparison':u<w,'hidden49_F64_words':[word(h,pos*49+j) for j in range(49)],
    'fixed_terminal_action':terminal,'fixed_terminal_F64_word':word(q,pos*6+terminal),
    'original_positive_lambda':weight,'original_R4_outer_rhs':r['rhs_for_A_times_Q_minus_R']})
 need(len({r['saved_position'] for r in rows})==50,'50 distinct source states')
 witness={'schema':'hepta.closed2241-exact-nullspace-original50.v1','source_pins':bindings,
  'full_source_hashes_checked_before_extraction':True,'rows':rows,
  'historical_full196_L2_radius_squared':16,'fixed_B_distance_squared':outer['fixed_B_distance_squared'],
  'remaining_Q_radius_squared':outer['remaining_Q_radius_squared'],'gamma100':outer['gamma100'],
  'all_actual_finite_F32_original_radius_solutions_satisfy_original_outer':outer['all_actual_finite_F32_original_radius_solutions_satisfy_this_outer'],
  'matrix_shape':[49,50],'integerization_power':69,
  'ideal_terminal_scope':'Original saved binary64 BP4 terminal scores are fixed constants; no new analytic Belief evaluation.',
  'extraction_counts':{'rank':0,'eliminations':0,'linear_solves':0,'model_forwards':0,'Actor':0,'DP':0,'new_weights':0}}
 data=canonical(witness);packed=gzip.compress(data,compresslevel=9,mtime=0)
 a=put('WITNESS.private.json.gz',packed)
 receipt={'schema':'hepta.closed2241-exact-nullspace-extraction.v1','witness':a,'uncompressed_bytes':len(data),
  'uncompressed_sha256':sha(data),'complete_sources':bindings,'source_files_retained':True,
  'rows':50,'matrix_shape':[49,50],'rank_computed':False,'new_linear_solves':0,'new_models':0,
  'extractor_sha256':sha(Path(__file__).read_bytes())}
 put('EXTRACTION_RECEIPT.json',canonical(receipt));print(json.dumps(receipt,sort_keys=True))
if __name__=='__main__':main()
