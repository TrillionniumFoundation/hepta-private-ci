"""Original-byte and saved-value audit; no Actor, value/occupancy DP or RNG."""
import ast
from fractions import Fraction as F
import gzip,hashlib,io,json,resource,struct,time,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
ARMS=['parent','reference','r3','accepted_lp','f32_q147']
LAWS=['learned','independent']
def sha(raw): return hashlib.sha256(raw).hexdigest()
def q(x):
    return F(int(x[0],16),int(x[1],16)) if isinstance(x,list) else F(int(x['numerator_hex'],16),int(x['denominator_hex'],16))
def enc(v): return {'numerator_hex':hex(v.numerator),'denominator_hex':hex(v.denominator),'display_float':float(v)}
def public_view(x):
    if isinstance(x,dict):
        if set(x)=={'numerator_hex','denominator_hex','display_float'}: return x['display_float']
        return {k:public_view(v) for k,v in x.items()}
    if isinstance(x,list): return [public_view(v) for v in x]
    return x
def npy(raw):
    assert raw[:6]==b'\x93NUMPY' and raw[6] in (1,2,3)
    start=10 if raw[6]==1 else 12
    n=int.from_bytes(raw[8:start],'little');h=ast.literal_eval(raw[start:start+n].decode())
    assert h['fortran_order'] is False
    return h,raw[start+n:]
def main():
    resource.setrlimit(resource.RLIMIT_CPU,(10,11));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
    cpu,wall=time.process_time(),time.monotonic()
    ap=ROOT/'Hepta_WSP_Joint196_Fresh16_Five_Arm_Completed_R1_20261220.private.zip'
    op=ROOT/'Hepta_WSP_Fresh5_Occupancy_Completed_20261220_R1.private.zip'
    assert sha(ap.read_bytes())=='77e6033d35f938d0f63c3473541f177b038ce18733af3a3e4972631fe03b086b'
    assert sha(op.read_bytes())=='fa41afa3caa1b25049c8ebcb730f667958e0e8acff968c6d81c8e0a433cb3f47'
    worlds,changed=[],[];total=0;value_checks=0;root_checks=0;npzs=0
    with zipfile.ZipFile(ap) as z,zipfile.ZipFile(op) as oz:
        manifest=json.loads(z.read('MANIFEST.json'))
        assert len(z.namelist())==len(set(z.namelist()))==359
        assert {x['path'] for x in manifest['files']}|{'MANIFEST.json'}==set(z.namelist())
        for pin in manifest['files']:
            raw=z.read(pin['path']);assert len(raw)==pin['bytes'] and sha(raw)==pin['sha256']
        raw=z.read('event/run/RESULT.json')
        assert sha(raw)=='d295c773ecf645390023f750c48c757d62b44740fe89ef815d599cbce1b390a4'
        original=json.loads(raw);public=json.loads(z.read('delivery/public/RESULT_AGGREGATE.json'))
        for key in ['aggregate','world_reports','arms','main_contrasts','all_declared_contrasts','protocol_sha256']:
            assert public[key]==public_view(original[key])
        owner=json.loads(z.read('event/OUTER_RESULT.json'));supervisor=json.loads(z.read('event/SUPERVISOR_RESULT.json'))
        assert owner['status']==supervisor['status']=='COMPLETE' and owner['exit_code']==supervisor['exit_code']==0
        assert original['status']=='COMPLETE_WORKER_PENDING_SUPERVISOR_ACCOUNTING' and not original['quality_admission']
        protocol=json.loads(z.read('event/preparation/PROTOCOL_FROZEN.json'))
        assert sha(z.read('event/preparation/PROTOCOL_FROZEN.json'))==original['protocol_sha256']
        assert protocol['models']['f32_q147']['sha256']=='57645267cdc92df5504804a9bfde44fe4debc46688fd70a45c58b8c591624156'
        for arm in ARMS: assert sha(z.read('event/inputs/models/'+arm+'.json.gz'))==protocol['models'][arm]['sha256']
        for index in range(16):
            stem='event/run/private/world_%02d/'%index
            receipt=json.loads(z.read(stem+'WORLD_COMPLETE.json'));n=receipt['states'];root=receipt['root'];total+=n
            assert receipt['global_index']==index and receipt['split']==('iid' if index<8 else 'ood')
            actions={}
            for arm in ARMS:
                with zipfile.ZipFile(io.BytesIO(z.read(stem+arm+'_ORIGINAL_FORWARD.npz'))) as nz:
                    h,b=npy(nz.read('actions.npy'));assert h['descr']=='<i8' and h['shape']==(n,) and len(b)==8*n
                    actions[arm]=struct.unpack('<'+'q'*n,b);assert all(0<=a<6 for a in actions[arm])
                    h,mask=npy(nz.read('legal_masks.npy'));assert h['descr']=='|b1' and h['shape']==(n,6) and len(mask)==6*n
                    assert set(mask)<={0,1} and all(mask[6*i+a] for i,a in enumerate(actions[arm]))
                    if arm=='parent': fixed_mask=mask
                    else: assert mask==fixed_mask
                    npzs+=1
            assert actions['f32_q147']==actions['accepted_lp']
            positions=[i for i,(a,b) in enumerate(zip(actions['f32_q147'],actions['r3'])) if a!=b]
            assert len(positions)==receipt['action_changes']['f32_q147']['r3']
            changed.extend({'world':index,'state':i,'old_action':actions['r3'][i],'new_action':actions['f32_q147'][i]} for i in positions)
            data=json.loads(gzip.decompress(z.read(stem+'ALL_EXACT_VALUES.json.gz')))['values']
            world={'world':index,'split':receipt['split'],'states':n,'root':root,'laws':{}}
            for law in LAWS:
                values={arm:[q(x) for x in data[law][arm]] for arm in ARMS}
                assert all(len(x)==n for x in values.values())
                for arm in ARMS:
                    assert values[arm][root]==q(receipt['root_utility'][law][arm]);root_checks+=1
                comparisons={}
                for arm in ['accepted_lp','r3','parent']:
                    diff=[a-b for a,b in zip(values['f32_q147'],values[arm])];value_checks+=n
                    saved=receipt['all_state_comparisons'][law]['f32_q147'][arm]
                    counts={'positive':sum(x>0 for x in diff),'equal':sum(x==0 for x in diff),'negative':sum(x<0 for x in diff)}
                    assert all(saved[k]==v for k,v in counts.items())
                    assert min(diff)==q(saved['minimum']) and max(diff)==q(saved['maximum']) and sum(diff)==q(saved['sum'])
                    comparisons[arm]=counts|{'root_delta':enc(diff[root]),'minimum':enc(min(diff)),'maximum':enc(max(diff))}
                    if arm=='accepted_lp': assert all(x==0 for x in diff)
                assert values['f32_q147'][root]==values['r3'][root]==values['reference'][root]
                world['laws'][law]=comparisons
            worlds.append(world)
        aggregate={}
        for split in ['iid','ood']:
            aggregate[split]={};selected=[w for w in worlds if w['split']==split]
            for law in LAWS:
                aggregate[split][law]={}
                for arm in ['accepted_lp','r3','parent']:
                    mean=sum((q(w['laws'][law][arm]['root_delta']) for w in selected),F())/len(selected)
                    saved=original['aggregate'][split][law]['f32_q147']['versus'][arm]
                    assert mean==q(saved['mean_root_delta'])
                    counts={k:sum(w['laws'][law][arm][k] for w in selected) for k in ['positive','equal','negative']}
                    for key,value in counts.items(): assert value==saved['all_state_'+key+'_count']
                    aggregate[split][law][arm]=counts|{'mean_root_delta':enc(mean)}
        mapping=json.loads(oz.read('ARCHIVE_INPUT_MAP.json'));assert len(mapping)==86
        fixed={'manifest':'event/run/MANIFEST.json','original_protocol':'event/preparation/PROTOCOL_FROZEN.json',
               'original_result':'event/run/RESULT.json','outer':'event/OUTER_RESULT.json',
               'supervisor':'event/SUPERVISOR_RESULT.json','value_core':'event/inputs/vendor/fixed_value_core.py'}
        for pin in mapping:
            raw=oz.read(pin['archive_path']);assert len(raw)==pin['bytes'] and sha(raw)==pin['sha256']
            assert raw==z.read(fixed.get(pin['logical'],'event/run/'+pin['logical']))
        raw=oz.read('run/RESULT.json');assert sha(raw)=='9cf74a771b15a1a3bc952bbde8a9c9338f19c789eb44e25ec8c6c119b74f18e9'
        occ=json.loads(raw);assert occ['status']=='COMPLETE' and occ['changed_actions']==len(changed)==5
        recorded=set()
        for w in occ['worlds']:
            for law,d in w['laws'].items():
                assert d['exact_PDI'] and q(d['root_delta'])==0
                for row in d['changed_rows']:
                    assert q(row['occupancy'])==q(row['root_contribution'])==0 and q(row['advantage'])>0
                    recorded.add((w['world'],row['state'],row['r3_action'],row['candidate_action']))
        assert recorded=={(x['world'],x['state'],x['old_action'],x['new_action']) for x in changed}
        raw=oz.read('run/'+occ['full_vectors']['name'])
        assert len(raw)==occ['full_vectors']['bytes'] and sha(raw)==occ['full_vectors']['sha256']
    result={'schema':'hepta.root-original-fivearm-recovery-review.v1','passed':True,
        'original_archive_content_files_verified':len(manifest['files']),'same_candidate_as_native13452':True,
        'original_worker_status_preserved':original['status'],'original_owner_and_supervisor_complete':True,
        'public_decimal_projection_matches_original_exact_results':True,
        'states':total,'saved_npz_action_mask_reads':npzs,'stored_root_value_identity_checks':root_checks,
        'stored_state_value_difference_checks':value_checks,'occupancy_original_input_bindings_verified':len(mapping),
        'changed_actions':changed,'aggregate':aggregate,'all_32_roots_equal_to_R3_and_old_LP':True,
        'new_Actor_or_value_DP_or_occupancy_DP_or_RNG_or_optimizer_calls':0,'occupancy_algorithm_reexecuted':False,
        'new_independent_quality_trial':False,'quality_admission':False,
        'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-wall}
    with (ROOT/'ROOT_RECOVERY_REVIEW.json').open('x') as f:json.dump(result,f,ensure_ascii=False,indent=2);f.write('\n')
    print(json.dumps({k:v for k,v in result.items() if k!='aggregate'}))
if __name__=='__main__': main()
