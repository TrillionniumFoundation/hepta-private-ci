"""Independent reception of existing byte/rational witnesses; no scientific re-evaluation."""
from pathlib import Path
from fractions import Fraction
import hashlib
import io
import json
import zipfile

P = Path(__file__).resolve().parent
checks = 0
def require(value):
    global checks
    checks += 1
    assert value
def sha(b):
    return hashlib.sha256(b).hexdigest()
def pin(p):
    b = p.read_bytes()
    return {'name': p.name, 'bytes': len(b), 'sha256': sha(b),
            'git_blob': hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}
def r(x):
    return Fraction(int(x[0]), int(x[1]))
def canonical(row):
    return {int(i): Fraction(int(a), int(b)) for i,a,b in row['terms']}, r(row['rhs'])

cfg = json.loads((P/'INPUT.json').read_bytes())
obs = json.loads((P/'ROOT_EXECUTION_OBSERVATIONS.json').read_bytes())
require(obs['terminal']['exit_code'] == 0)
require(obs['launch']['session_id'] == 11821)
terminal = json.loads(obs['terminal']['output'])
require(terminal['status'] == 'COMPLETE_SIBLING320_REDUNDANCY_AND_UNCHANGED_BOUND_LINK')
raws = {}
for role, p in cfg['files'].items():
    b = Path(p['path']).read_bytes()
    require(len(b) == p['bytes'] and sha(b) == p['sha256'])
    raws[role] = b
source = Path(cfg['source']['path']).read_bytes()
require(len(source) == cfg['source']['bytes'] and sha(source) == cfg['source']['sha256'])
out = P/'actual_one'
expected = {'ADMISSION.json','FEATURES.json','REDUNDANCY.json','SYSTEM_CHECK.json',
            'BOUND_CARRY.json','RESULT.json','RECEIPT.json','MANIFEST.json'}
require({p.name for p in out.iterdir()} == expected)
bytes_by_name = {n:(out/n).read_bytes() for n in expected}
values = {n:json.loads(b) for n,b in bytes_by_name.items()}
manifest = values['MANIFEST.json']['files']
require({x['name'] for x in manifest} == expected-{'MANIFEST.json'} and len(manifest) == 7)
for x in manifest:
    b = bytes_by_name[x['name']]
    require(len(b) == x['bytes'] and sha(b) == x['sha256'])
require(sum(map(len,bytes_by_name.values())) == terminal['bytes'] == 179097)
ad = values['ADMISSION.json']['result']
require(ad['source'] == cfg['source'] and ad['input_files'] == cfg['files'])
require(ad['stdin_sha256'] == sha((P/'INPUT.json').read_bytes()))
result, receipt = values['RESULT.json'], values['RECEIPT.json']
require(result['exit_code'] == receipt['exit_code'] == 0)
require(result['counts'] == receipt['counts'] == terminal['counts'])
require({k:result['counts'][k] for k in cfg['fixed_menu']} == cfg['fixed_menu'])
require(result['counts']['checks'] == 261233)

with zipfile.ZipFile(io.BytesIO(raws['bundle'])) as z:
    members = {name:z.read(name) for name in z.namelist()}
require(len(members) == 16)
contract = json.loads(members['INPUT_CONTRACT.json'])
for name,p in contract['original_files'].items():
    require(len(members[name]) == p['bytes'] and sha(members[name]) == p['sha256'])
controller = json.loads(members['controller.json'])
features = values['FEATURES.json']['result']['all32']
require(len(features) == 32)
for k,f in enumerate(features):
    c,j = divmod(k,4)
    tree = json.loads(members['tree_%02d.json'%c])
    nodes = tree['policy_nodes']
    h0 = bytes.fromhex(nodes[0]['state_f32_hex'])
    key = (len(h0).to_bytes(8,'big')+h0+(16).to_bytes(8,'big')+bytes.fromhex('0000803f')*4).hex()
    actor = controller['domains']['actor_feature'][key]['observations']
    public = controller['domains']['public_history'][key]['observations']
    n,m = 2*j+1,2*j+2
    require(f['context'] == c and f['parent_action'] == j and f['nodes'] == [n,m])
    require(f['feature_hex'] == actor[n] == actor[m])
    require(len(bytes.fromhex(actor[n])) == f['feature_bytes'] == 88)
    require(f['state_hex'] == nodes[n]['state_f32_hex'] == nodes[m]['state_f32_hex'])
    require(bytes.fromhex(actor[n])[64:] == bytes.fromhex(f['budget_mask_hex']))
    require(f['D_exact'] == f['L_q_exact'] == ['0','1'])
    for i,p in zip((n,m),f['public_key_byte_pins']):
        b = bytes.fromhex(public[i])
        require(len(b) == p['bytes'] and sha(b) == p['sha256'] == nodes[i]['public_history_sha256'])
    require(f['same_public_key'] == (public[n] == public[m]) == (j == 0))

matrix = json.loads(raws['matrix'])
lp = json.loads(raws['transport_system'])['result']
require(len(matrix['E']) == 232 and len(matrix['F']) == 2112)
require(len(lp['all_exact_E']) == 232 and len(lp['all_exact_new_F']) == 3624)
for a,b in zip(matrix['E'],lp['all_exact_E']):
    require(canonical(a) == canonical(b))
for a,b in zip(matrix['F'],lp['all_exact_new_F']):
    require(canonical(a) == canonical(b))
records = values['REDUNDANCY.json']['result']['all160_equalities']
directions = values['REDUNDANCY.json']['result']['all320_direction_witnesses']
require(len(records) == 160 and len(directions) == 320)
seen = set()
for k,z in enumerate(records):
    c,j,a = k//20,(k%20)//5,k%5
    n,m = 2*j+1,2*j+2
    ei = 14*c+2+a if j == 0 else 112+15*c+5*(j-1)+a
    cols = [45*c+5*n+a,45*c+5*m+a]
    target = ({cols[0]:Fraction(-1),cols[1]:Fraction(1)},Fraction(0))
    require((z['context'],z['parent_action'],z['action'],z['E_index']) == (c,j,a,ei))
    require(z['columns'] == cols and canonical(z['existing_equality']) == canonical(matrix['E'][ei]) == target)
    require(matrix['E'][ei]['kind'] == z['kind'] == ('alias' if j == 0 else 'feature_alias'))
    seen.add(ei)
    require(z['direction_witness_indices'] == [2*k,2*k+1])
    for di,sign in zip(z['direction_witness_indices'],(1,-1)):
        w = directions[di]
        require((w['context'],w['parent_action'],w['action'],w['sign'],w['existing_E_index']) == (c,j,a,sign,ei))
        require(r(w['equality_multiplier']) == sign)
        require(canonical(w['greater_equal_inequality']) == ({col:sign*v for col,v in target[0].items()},Fraction(0)))
    for rr,node in zip(z['reach_rows'],(n,m)):
        flow = {45*c+j:Fraction(-1,2),**{45*c+5*node+act:Fraction(1) for act in range(5)}}
        require(rr['node'] == node and canonical(rr['row']) == canonical(matrix['E'][rr['E_index']]) == (flow,Fraction(0)))
require(seen == {i for i,z in enumerate(matrix['E']) if z['kind'] in ('alias','feature_alias')})
system = values['SYSTEM_CHECK.json']['result']
require(system['original32_quality_indices'] == [i for i,z in enumerate(matrix['F']) if z['kind']=='quality'])
require(system['existing280_root_lipschitz_indices'] == list(range(1832,2112)))
for offset,(c,d,a,sign) in enumerate((c,d,a,s) for c in range(8) for d in range(c+1,8) for a in range(5) for s in (1,-1)):
    z = matrix['F'][1832+offset]
    require(z['kind'] == 'shared_root_lipschitz' and z['contexts'] == [c,d] and z['action'] == a and z['sign'] == sign)
    require(canonical(z)[0] == {45*c+a:Fraction(sign),45*d+a:Fraction(-sign)})
bound = values['BOUND_CARRY.json']['result']['profiles']
upper = json.loads(raws['upper_result'])['profile_gaps']
lower = json.loads(raws['strict_result'])['profile_bounds']
require(len(bound) == len(upper) == len(lower) == 3)
for b,u,l in zip(bound,upper,lower):
    require(b['profile'] == u['profile'] == l['profile'])
    require(r(b['accepted_upper_unchanged']) == r(u['selected_global_upper']))
    require(r(b['accepted_lower_unchanged']) == r(l['new_strongest_rigorous_lower']))
    require(r(b['accepted_optimality_gap_unchanged']['lo']) == 0)
    require(r(b['accepted_optimality_gap_unchanged']['hi']) == r(u['selected_global_upper'])-r(l['new_strongest_rigorous_lower']))

normal = {'schema':'hepta.root.sibling320-v2.normal','complete':True,'normal_exit_code':0,
          'original_launch_chunk':'f4e391','original_session':11821,'original_terminal_chunk':'6877c0',
          'full_output_bytes_verified':179097,'files':[pin(out/n) for n in sorted(expected)],
          'independent_checks':checks,'producer_checks':261233,
          'all32_full_feature_and64_public_byte_pins_independently_checked':True,
          'all160_equalities320_signed_directions_and64_reach_rows_checked':True,
          'all_original232_E2112_F_retained_in_saved_LP':True,
          'all_nine_input_and_source_postimages_match':True,
          'new_LP_or_R_or_model_or_F32_numeric_evaluation':False,
          'new_bound_improvement':False,'unchanged_bound_links':bound,
          'resource_receipt':receipt,'original_v1_failure_preserved':True}
(P/'ROOT_NORMAL.json').write_text(json.dumps(normal,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(normal,ensure_ascii=False))
