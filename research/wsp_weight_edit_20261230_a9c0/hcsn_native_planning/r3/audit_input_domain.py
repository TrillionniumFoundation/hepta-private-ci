"""R3 domain audit only: no original integer reference, native solve or model call."""
import argparse,hashlib,io,json,sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('--r2',type=Path,required=True);R2=parser.parse_args().r2
def sha(raw):return hashlib.sha256(raw).hexdigest()
raw=(R2/'PROTOCOL.private.json').read_bytes()
assert sha(raw)=='facd9fa72b070106ce41bd3890823b0165f8e8d6228178ab355d29d3c35885b4'
p=json.loads(raw);inputs=p['inputs']
def checked(row):
 raw=Path(row['path']).read_bytes();assert len(raw)==row['bytes'] and sha(raw)==row['sha256'];return raw
packed=Path(inputs['packed_source']['path']).parent;sys.path.insert(0,str(packed))
import qualify_packed as qualify
joined=qualify.review_build();source=checked(inputs['packed_source']).decode();core=json.loads(checked(inputs['packed/build_v1/core.json']))
fn=next(f for f in core['functions'] if f['name']=='ridge_q28_packed161');blocks={b['id']:b for b in fn['blocks']}
gates={name:blocks['ridge_q28_packed161_'+name] for name in ['inspect_a','inspect_b','reject_domain']}
for name in ['inspect_a','inspect_b']:
 constants=[o['attrs']['value'] for o in gates[name]['ops'] if o['op']=='const']
 assert -(1<<28) in constants and (1<<28) in constants and not (8<<28) in constants
 body=source.split('block ridge_q28_packed161_'+name+'(',1)[1].split('\nblock ',1)[0]
 assert '{"value":-268435456}' in body and '{"value":268435456}' in body
assert 3 in [o['attrs']['value'] for o in gates['reject_domain']['ops'] if o['op']=='const']
with np.load(io.BytesIO(checked(inputs['selected_normal_system'])),allow_pickle=False) as z:a=z['A'].copy()
e=-np.floor(np.log2(np.diag(a))/2+.5).astype(np.int64);d=np.ldexp(np.ones(161),e);ap=d[:,None]*a*d[None,:]
assert sha(ap.astype('<f8').tobytes())=='1e6dfc1a6204cd17c3ca384636d7f32fd2cade42fbad2ab945937323da0ecda3'
aq=np.rint(ap*(1<<28)).astype('<i8');lower=[(i,j,int(aq[i,j])) for i in range(161) for j in range(i+1) if abs(int(aq[i,j]))>(1<<28)]
assert lower
result={'schema':'hepta.wsp.equilibration-r3.input-domain-audit.v1','status':'BLOCKED_BEFORE_REFERENCE_OR_NATIVE_BY_ACTUAL_INPUT_DOMAIN',
 'actual_input_abs_max_Q28':1<<28,'intermediate_abs_max_Q28':8<<28,'requested_A_scale':1,
 'actual_A_prime_max_abs':float(np.max(np.abs(ap))),'quantized_A_prime_max_abs':int(np.max(np.abs(aq))),
 'dense_out_of_domain_entries':int((np.abs(aq)>(1<<28)).sum()),'packed_out_of_domain_entries':len(lower),
 'first_packed_out_of_domain':{'row':lower[0][0],'column':lower[0][1],'value':lower[0][2]},
 'expected_first_core_status_from_source':3,'actual_core_status':None,'reference_calls':0,'native_calls':0,'new_fits':0,
 'copy_calls':0,'model_forwards':0,'test_reads':0,'source_gate_changed':False,'lambda_changed':False,'ordering_changed':False,
 'source_bound_checked_in_HIA_and_Core':True,'joined_build':joined,'source_sha256':sha(Path(__file__).read_bytes()),'R2_protocol_sha256':sha(raw),'production_changes':0}
for name,value in [('CORE_GATE_BLOCKS.public.json',gates),('RESULT_R3.public.json',result)]:
 with (ROOT/name).open('x') as f:json.dump(value,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps(result,sort_keys=True))
