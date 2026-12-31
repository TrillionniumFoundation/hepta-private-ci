"""Read fixed archive bytes; no native call, model, or source Gram recomputation."""
from pathlib import Path
from fractions import Fraction
import hashlib,io,json,struct,tarfile,statistics
ARCHIVE=Path('/tmp/hia-trigram-cost-backup/PFT_HIA_Trigram_Paired_Cost_R2_20261231.private.tar.gz')
R=1<<62;RADIX=1<<31;U64=(1<<64)-1
def ident(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def members(raw):
 t=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz');out={}
 for m in t.getmembers():
  assert m.isfile() and m.name not in out and not Path(m.name).is_absolute() and '..' not in Path(m.name).parts
  out[m.name]=t.extractfile(m).read();assert len(out[m.name])==m.size
 return out
def input_rows(raw):
 assert len(raw)%8==0;v=struct.unpack('<'+'Q'*(len(raw)//8),raw);m,k=v[:2]
 assert 1<=m<=32 and 1<=k<=33 and len(v)==2+m+m*k and v[2:2+m]==(1,)*m
 a=tuple(tuple(x if x<1<<63 else x-(1<<64) for x in v[2+m+i*k:2+m+(i+1)*k]) for i in range(m))
 assert all(-R<x<R for row in a for x in row)
 return m,k,a
def decode(raw,m,k):
 assert len(raw)==33680
 v=struct.unpack_from('<3927Q',raw);signs=v[:561];digits=v[561:];used=k*(k+1)//2
 assert all(s in (0,1,U64) for s in signs) and all(0<=x<RADIX for x in digits)
 assert not any(signs[used:]) and not any(digits[6*used:])
 values=[]
 for i,s in enumerate(signs):
  dd=digits[6*i:6*i+6];assert (s==0)==(not any(dd))
  n=sum(d*(RADIX**j) for j,d in enumerate(dd));z=-n if s==U64 else s*n
  if i<used:assert abs(z)<=m*(R-1)**2;values.append(z)
 at=0
 for j in range(k):assert values[at]>=0;at+=k-j
 return tuple(values)
def main():
 raw=ARCHIVE.read_bytes();assert ident(raw)=={'bytes':640967,'sha256':'c377ef0c96f14e8bbf5d7af373b5bd140360d5c62c54db0602490c601dff5d8c'}
 files=members(raw);assert len(files)==117
 manifest=json.loads(files['RAW_ATTEMPT_MANIFEST.private.json'])
 assert len(manifest['members'])==115
 assert {r['path'] for r in manifest['members']}==set(files)-{'RAW_ATTEMPT_MANIFEST.private.json','FROZEN_INPUTS_AND_SOURCES.private.tar.gz'}
 for row in manifest['members']:assert ident(files[row['path']])=={k:row[k] for k in ('bytes','sha256')}
 nested=files['FROZEN_INPUTS_AND_SOURCES.private.tar.gz'];assert ident(nested)==manifest['source_archive']
 source=members(nested);pr=source['candidate/protocol.private.json']
 assert ident(pr)==manifest['protocol'];protocol=json.loads(pr)
 for row in protocol['inputs']:
  assert ident(source[row['path']])=={k:row[k] for k in ('bytes','sha256')}
 assert ident(source['candidate/trigram_unit_bridge.py'])['sha256']=='662358537b995adbb0ccb96984d29765c39be632e09ad859bae2614ef91ca063'
 assert ident(source['candidate/run_compare.py'])['sha256']=='d3befea26b0d9b6268083589060ab34709d99b1f89ba3dc1cb9e9c8cead3e7a8'
 expected={'configured_parent':'6b97fda536d8995c4d98f213a082169d6dfde539a155238d2de9770d6df428b8',
           'latest_retained':'acd84f6a7fab8ce7bed13cb45dbae6e8098769acc828bc915334b81a46be0d9c'}
 source_parts={};headers={}
 for row in protocol['records']:
  b=source[row['path']];value=json.loads(b);parent=value['parent']
  assert ident(b)=={k:row[k] for k in ('bytes','sha256')} and ident(b)['sha256']==expected[parent]
  header={k:x for k,x in value.items() if k not in ('signed_rows','integer_weights')}
  assert header==row['header'] and value['integer_weights']==['1']*32
  assert value['shape']==[32,32] and value['source_exponent']==124 and value['weight_exponent']==0 and value['Gram_denominator_exponent']==248
  assert value['ordered_coordinate_columns']==list(range(32))==value['ordered_physical_rows']
  assert value['quantization'] is False and value['residual_column_appended'] is False
  z=tuple(tuple(int(x) for x in r) for r in value['signed_rows'])
  assert all(str(x)==t for a,b in zip(z,value['signed_rows']) for x,t in zip(a,b))
  lo=tuple(tuple(((x>0)-(x<0))*(abs(x)%R) for x in r) for r in z)
  hi=tuple(tuple(((x>0)-(x<0))*(abs(x)//R) for x in r) for r in z)
  diff=tuple(tuple(a-b for a,b in zip(x,y)) for x,y in zip(lo,hi))
  source_parts[parent]=(lo,hi,diff);headers[parent]=header
 prefix='candidate/run/run/'
 report=json.loads(files[prefix+'result.private.json']);terminal=json.loads(files[prefix+'terminal.private.json'])
 assert ident(files[prefix+'result.private.json'])==terminal['result_identity']
 assert report['status']=='UNIT_TRIGRAM_124_QUALIFIED_AND_PAIRED_COST_COMPLETE'
 assert report['native_invocations']==48 and len(report['qualification']['synthetic_cases'])==6
 assert len(report['qualification']['pure_refusals'])==18 and all(x['rejected'] for x in report['qualification']['pure_refusals'])
 assert terminal['terminal_confirmed'] and terminal['exit_code']==terminal['unique_reap_returncode']==0 and not terminal['timed_out'] and not terminal['remaining_live_owned_members']
 assert report['protocol_sha256']==terminal['protocol_sha256']==ident(pr)['sha256']
 calls=json.loads(files[prefix+'NATIVE_CALLS.private.json']);assert calls['native_invocations']==48 and len(calls['calls'])==48
 decoded=[];inputs=[];prefixes=[];labels=[]
 for index,call in enumerate(calls['calls'],1):
  assert call['index']==index and type(call['packed_status']) is int and call['packed_status']==0
  assert call['input_whole_unchanged'] and call['output_outside_unchanged']
  artifacts={}
  for kind in ('input','workspace'):
   spec=call[kind+'_artifact'];b=files[prefix+spec['path']]
   assert ident(b)=={k:spec[k] for k in ('bytes','sha256')};artifacts[kind]=b
  m,k,a=input_rows(artifacts['input'])
  inputs.append((m,k,a));decoded.append(decode(artifacts['workspace'],m,k))
  prefixes.append(artifacts['workspace'][:31416]);labels.append(call['label'])
 groups=[];repeated={};repeat_comparisons=actual_bindings=0
 for start in range(0,48,3):
  label=labels[start];assert labels[start:start+3]==[label]*3
  m,k,_=inputs[start];assert all(x[:2]==(m,k) for x in inputs[start:start+3])
  lo,hi,dd=(x[2] for x in inputs[start:start+3])
  assert all(d==a-b and abs(a+R*b)<R*R for x,y,z in zip(lo,hi,dd) for a,b,d in zip(x,y,z))
  if label.startswith('synthetic/'):name=label.split('/')[1]
  else:
   name=label.split('/')[1];assert name in source_parts
   assert (lo,hi,dd)==source_parts[name];actual_bindings+=3
   for part in range(3):
    key=(name,part)
    if key in repeated:assert prefixes[start+part]==repeated[key];repeat_comparisons+=1
    else:repeated[key]=prefixes[start+part]
  values=[]
  for a,b,c in zip(*decoded[start:start+3]):
   first=(1+R)*a;second=first+(R+R*R)*b;value=second-R*c
   assert max(abs(first),abs(second),abs(value))<1<<254 and abs(value)<=m*(R*R-1)**2
   values.append(value)
  at=0
  for j in range(k):assert values[at]>=0;at+=k-j
  wide_raw=files[prefix+name+'.wide.private.json'];wide=json.loads(wide_raw)
  assert wide['schema']=='pft.host-wide-unit-Gram-den248.v1'
  assert wide['rows']==m and wide['columns']==k and wide['denominator_exponent']==248
  assert wide['magnitude_limb_capacity']==9 and wide['limb_base']==RADIX
  assert wide['native_six_limb_output_relabelled'] is False and wide['Typed_source_admission_replaced'] is False
  assert wide['upper_triangle_integer_decimals']==[str(v) for v in values]
  groups.append({'label':label,'shape':[m,k],'wide_sha256':ident(wide_raw)['sha256'],'equal_to_saved_wide':True})
 assert actual_bindings==30 and repeat_comparisons==24 and len(groups)==16
 ratios={}
 for p in report['parents']:
  parent=p['parent'];assert p['input_sha256']==expected[parent] and p['source_header']==headers[parent]
  assert ident(files[prefix+parent+'.wide.private.json'])=={'bytes':p['output_bytes'],'sha256':p['output_sha256']}
  sample=p['samples'];assert len(sample)==12 and len(p['warmups'])==3
  medians={}
  for alg in ('native_bridge','python_rowwise','python_columnsum'):
   chosen=[x for x in sample if x['algorithm']==alg];assert len(chosen)==4
   assert all(x['pass'] and x['output_sha256']==p['output_sha256'] for x in chosen)
   medians[alg]=statistics.median(x['including_serialization_wall_ns'] for x in chosen)
   assert medians[alg]==p['medians'][alg]['including_serialization_wall_ns']
  best=min(('python_rowwise','python_columnsum'),key=lambda n:medians[n])
  ratio=medians['native_bridge']/medians[best]
  assert best==p['best_predeclared_python_baseline'] and ratio==p['native_over_best_python_including_serialization'] and ratio>1
  ratios[parent]={'native_over_best_python_including_serialization_wall':ratio,'samples_per_algorithm':4,'statistical_significance_claimed':False}
 result={'schema':'pft.trigram-r2-independent-byte-peer.v1','archive':ident(raw),'manifest_files_checked':115,
  'nested_source_archive':ident(nested),'source_files_bound_by_protocol':len(protocol['inputs']),
  'helper_sha256':ident(source['candidate/trigram_unit_bridge.py'])['sha256'],
  'driver_sha256':ident(source['candidate/run_compare.py'])['sha256'],'result':ident(files[prefix+'result.private.json']),
  'native_status_and_canonical_prefixes_checked':48,'original_B_decomposition_input_bindings':actual_bindings,
  'same_parent_component_repeat_prefix_comparisons':repeat_comparisons,'saved_scalar_compositions':groups,
  'ratios_recomputed_from_saved_samples':ratios,'terminal_confirmed_exit0':True,
  'new_native_calls':0,'new_Gram_evaluations':0,'new_model_calls':0,
  'raw_allocation_canaries_independently_reobserved':False,
  'scope':'Pinned archive bytes, original B lift identity, saved output composition and stored timing arithmetic only'}
 return result
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,separators=(',',':')))
