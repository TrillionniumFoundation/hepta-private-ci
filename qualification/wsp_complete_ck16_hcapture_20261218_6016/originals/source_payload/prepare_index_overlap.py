"""Read saved bytes only: freeze two-root replacements and sixteen absent H rows."""
from pathlib import Path
import gzip,hashlib,io,json,os,resource,tarfile,time
import numpy as np

ROOT=Path('/tmp/wsp601614-closed16-hcapture-preparation-20261218-v1')
OLD=ROOT/'recovered31/verified_originals'
TWO=Path('/tmp/wsp601614-complete2-ck-execution-20261218-v1')
TWO_PREP=Path('/tmp/wsp601614-complete2-ck-preparation-20261218-v1')
REPO=Path('/workspace/scratch/601614ff46a5/repos/wsp_delivery/qualification')
WORLD_ORDER=['iid_17','iid_60']
PINS=[]
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p,expected=None):
    b=p.read_bytes();pin={'path':str(p),'bytes':len(b),'sha256':sha(b)}
    if expected is not None:assert (pin['bytes'],pin['sha256'])==(expected['bytes'],expected['sha256']),str(p)
    PINS.append(pin);return b
def doc(p,expected=None):return json.loads(read(p,expected))
def put(name,obj):
    b=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with (ROOT/name).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    return {'path':name,'bytes':len(b),'sha256':sha(b)}
def same(a,b):return a.dtype==b.dtype and a.shape==b.shape and a.tobytes()==b.tobytes()

def main():
    start=time.monotonic();cpu=time.process_time()
    # All inputs existed before this preparation; this program calls no Actor, graph DP or head.
    old_result=doc(OLD/'output/RESULT.json')
    old_plan=doc(OLD/'source_payload/INPUTS_AND_MERGE_PLAN_FROZEN.json')
    old_merge=doc(OLD/'output/MERGED_INPUTS_FROZEN.json',old_result['merge_freeze'])
    old_raw=read(OLD/'output/COMBINED2272_PROTECTED_INPUTS.private.npz',old_result['combined2272'])
    refs_raw=read(OLD/'output/COMBINED2272_ROW_IDENTITIES.json',old_result['row_identities'])
    refs=json.loads(refs_raw)['rows']
    selector_raw=read(REPO/'wsp_fresh128_target_selector_20261218_6016/SELECTOR_FROZEN.json')
    selector=json.loads(selector_raw)
    assert sha(selector_raw)==old_plan['prior_selector_sha256']
    base_freeze=doc(REPO/'wsp_closed854_hcapture_20261218_6016/output/H_CAPTURE_FROZEN.json')
    new_result=doc(TWO/'output/RESULT.json')
    freeze_raw=read(TWO/'output/ALL_NEW_POLICIES_FROZEN.json',new_result['frozen_policies'])
    freeze=json.loads(freeze_raw)
    assert new_result['status']=='COMPLETED_TWO_PREVIOUS_K_SHORTCUTS'
    assert freeze['protocol_sha256']==new_result['protocol_sha256']=='f01018717630835fece2f45700279d7510f5e31bb631130967b7945f535cda5b'
    specs={'hidden49':((2272,49),'<f8'),'BP4_q':((2272,6),'<f8'),'masks':((2272,6),'|b1'),
      'desired_actions':((2272,),'|u1'),'world_indices':((2272,),'<i4'),'local_states':((2272,),'<i4'),
      'global_ids':((2272,),'<i8'),'domain':((2272,),'|u1'),'reference_head':((4,49),'<f8'),
      'old1387_target_position':((),'<i8')}
    with np.load(io.BytesIO(old_raw),allow_pickle=False) as z:
        assert len(z.files)==len(specs) and set(z.files)==set(specs)
        arrays={k:z[k] for k in specs}
    assert all(arrays[k].shape==shape and arrays[k].dtype==np.dtype(dt) for k,(shape,dt) in specs.items())
    assert arrays['domain'].tolist()==[0]*1387+[1]*885 and len(refs)==2272
    keys=[tuple(map(int,x)) for x in zip(arrays['domain'],arrays['world_indices'],arrays['local_states'])]
    assert len(set(keys))==2272
    expected=[{'domain':'design161','world_index':int(arrays['world_indices'][i]),
       'state':int(arrays['local_states'][i]),'global_state':int(arrays['global_ids'][i])} for i in range(1387)]
    offsets={};offset=0
    old_replacements={x['old_combined_root_row']:x for x in old_plan['worlds']}
    for wi,w in enumerate(selector['worlds']):
        assert w['world']==selector['world_order'][wi];offsets[w['world']]=offset
        for row in w['required_rows']:
            i=len(expected);s=row['state'];is_replaced=i in old_replacements
            assert keys[i]==(1,wi,s) and int(arrays['global_ids'][i])==offset+s
            assert int(arrays['desired_actions'][i])==(1 if is_replaced else row['action'])
            assert sum(1<<a for a,b in enumerate(arrays['masks'][i]) if b)==row['legal_mask']
            expected.append({'domain':'fresh128','world':w['world'],'world_index':wi,'state':s,
                'global_state':offset+s,'source_policy':'FORCED_WAIT_V3' if is_replaced else w['source_policy']})
        offset+=w['states']
    assert len(expected)==2241 and offset==56392
    for w in old_plan['worlds']:
        for row in w['new_H_rows']:
            i=len(expected);assert i==row['combined_row']
            assert keys[i]==(1,row['world_index'],row['state']) and int(arrays['global_ids'][i])==row['global_state']
            assert int(arrays['desired_actions'][i])==row['action']
            expected.append({'domain':'fresh128','world':row['world'],'world_index':row['world_index'],
              'state':row['state'],'global_state':row['global_state'],'source_policy':'FORCED_WAIT_V3'})
    assert expected==refs and old_merge['replacement_rows']==[1847,1948,2202]
    reports=[];new_keys=[];positions=[];full_fields_decoded=0;inner_pins_verified=0
    for tag in WORLD_ORDER:
        wi=selector['world_order'].index(tag);sel=selector['worlds'][wi]
        rec=next(x for x in freeze['worlds'] if x['world']==tag)
        assert rec['root_BP4_in_CK'] is True and rec['root_action']==rec['root_BP4_action']==1
        assert rec['existing_qualified_H_states']==[0]
        assert rec['fixed_law_union_closure']==rec['switching_support_closure']
        assert sel['source_policy']=='SQ' and sel['union_closure']==[0]
        pos=[i for i,k in enumerate(keys) if k[:2]==(1,wi)]
        assert len(pos)==1 and keys[pos[0]]==(1,wi,0);pos=pos[0];positions.append(pos)
        assert int(arrays['desired_actions'][pos])==rec['root_prior_shortcut_action'] in (4,5)
        policy=read(TWO/'output'/rec['policy_file']['path'],rec['policy_file'])
        witness=json.loads(gzip.decompress(read(TWO/'output'/rec['Boolean_file']['path'],rec['Boolean_file'])))
        assert len(policy)==sel['states'] and witness['world']==tag
        tar_raw=read(TWO_PREP/'inputs'/f'{tag}.tar.gz',sel['world_archive'])
        with tarfile.open(fileobj=io.BytesIO(tar_raw),mode='r:gz') as tf:
            names=tf.getnames();assert len(names)==len(set(names))==6
            members={n:tf.extractfile(n).read() for n in names}
        m=json.loads(members['WORLD_CONTENT_MANIFEST.json'])
        for pin in m['files']:
            b=members[pin['path']];assert len(b)==pin['bytes'] and sha(b)==pin['sha256'];inner_pins_verified+=1
        for role,n in [('original_INPUTS','INPUTS.private.json.gz'),('original_FULL_FORWARD','FULL_FORWARD.private.npz')]:
            assert len(members[n])==sel[role]['bytes'] and sha(members[n])==sel[role]['sha256']
        world=json.loads(gzip.decompress(members['INPUTS.private.json.gz']))
        with np.load(io.BytesIO(members['FULL_FORWARD.private.npz']),allow_pickle=False) as z:
            data={k:z[k] for k in ['legal_masks','matched_bp4_f32__actions','matched_bp4_f32__q']}
        full_fields_decoded+=3
        assert len(world['states'])==sel['states'] and world['root']==0
        assert data['matched_bp4_f32__actions'].dtype==np.uint8 and sha(data['matched_bp4_f32__actions'].tobytes())==sel['original_BP4_policy_sha256']
        assert same(data['matched_bp4_f32__q'][0],arrays['BP4_q'][pos]) and same(data['legal_masks'][0],arrays['masks'][pos])
        assert int(data['matched_bp4_f32__actions'][0])==1
        rows=[]
        for s in rec['missing_H_states']:
            key=(1,wi,s);assert key not in keys and key not in new_keys
            a=policy[s];assert witness['K_full'][s] is True and witness['eligible_masks_full'][s]&(1<<a)
            assert data['legal_masks'][s,a]
            rows.append({'combined_row':2272+len(new_keys),'domain':1,'world':tag,'world_index':wi,
              'state':s,'global_state':offsets[tag]+s,'tick':world['states'][s]['tick'],'action':a,
              'saved_BP4_action':int(data['matched_bp4_f32__actions'][s]),'source_policy':'COMPLETE_CK_V1'})
            new_keys.append(key)
        assert [r['state'] for r in rows]==rec['missing_H_switching_support_states']
        reports.append({'world':tag,'world_index':wi,'states':sel['states'],'root':0,'split':sel['split'],
          'index_within_split':sel['index'],'original_signature_sha256':sel['signature_sha256'],
          'original_world_archive':sel['world_archive'],'original_INPUTS':sel['original_INPUTS'],
          'original_FULL_FORWARD':sel['original_FULL_FORWARD'],'original_required_states':[0],
          'proposal_policy':rec['policy_file'],'Boolean_witness':rec['Boolean_file'],
          'new_union_closure':rec['switching_support_closure'],'new_separate_fixed_law_closures':rec['separate_fixed_law_closures'],
          'old_combined_root_row':pos,'old_root_target':int(arrays['desired_actions'][pos]),'new_root_target':1,
          'old_root_H49_word_sha256':sha(arrays['hidden49'][pos].tobytes()),
          'old_root_q_word_sha256':sha(arrays['BP4_q'][pos].tobytes()),'root_H_reused':True,
          'new_H_count':len(rows),'new_H_rows':rows,
          'original_root_capture':next(x for x in base_freeze['worlds'] if x['world']==tag)['capture']})
    assert positions==[1599,2043] and len(new_keys)==16
    changed=arrays['desired_actions'].copy();changed[positions]=1
    assert np.flatnonzero(changed!=arrays['desired_actions']).tolist()==positions
    plan={'schema':'hepta.completeck16-capture-and2288-merge-plan.v1','world_order':WORLD_ORDER,
      'old_rows_reused':2272,'new_H_rows':16,'combined_rows':2288,'old_design_rows':1387,'fresh_rows_after_merge':901,
      'new_selected_closure_rows':18,'existing_root_H_reused':2,'new_H_captured_now':0,
      'old_combined2272':old_result['combined2272'],'original_row_identity_pin':old_result['row_identities'],
      'old_merge_freeze_sha256':old_result['merge_freeze']['sha256'],
      'proposal_protocol_sha256':freeze['protocol_sha256'],'proposal_freeze_sha256':sha(freeze_raw),
      'prior_selector_sha256':sha(selector_raw),
      'prior_policy_specification_sha256':selector['concatenated_world_order_uint8_policy_sha256'],
      'replacement_combined_positions':positions,'old_label_vector_sha256':sha(arrays['desired_actions'].tobytes()),
      'replacement_old_prefix_label_sha256':sha(changed.tobytes()),'old_new_H_overlap':[],
      'original_row_identity_bytes_reconstruction_verified':True,'all_original2272_other_fields_immutable':True,
      'original2272_infeasibility_theorem_unchanged':True,
      'old99_positive_support_labels_changed':[{'row':3980,'combined_row':1599,'old_required':4,'new_required':1},
                                               {'row':5117,'combined_row':2043,'old_required':5,'new_required':1}],
      'old99_certificate_not_directly_reusable_does_not_prove_new_feasibility':True,
      'other287_worlds_retained_by_original_policy_reference':True,'worlds':reports,
      'only_future_actual_Actor_rows':[r for w in reports for r in w['new_H_rows']],
      'shared_weight_solution_claim':False}
    plan_pin=put('INPUTS_AND_MERGE_PLAN_FROZEN.json',plan)
    result={'status':'SAVED_DATA_ONLY_PREPARATION_COMPLETE','source_sha256':sha(Path(__file__).read_bytes()),
      'plan':plan_pin,'input_reads':PINS,'metadata_rows_checked':2272,'original_world_archives_read':2,
      'original_state_records_decoded':1010,'saved_forward_array_roles_decoded':full_fields_decoded,
      'inner_content_pins_verified':inner_pins_verified,'new_missing_H':16,'existing_root_H_reused':2,
      'new_Actor':0,'new_head':0,'new_hidden':0,'new_optimizer':0,'new_Boolean_DP':0,'new_value_DP':0,
      'new_support_traversal':0,'new_weight_edit':0,'new_world':0,'new_entropy':0,
      'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start,
      'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    pin=put('PREPARATION_OVERLAP_RESULT.json',result)
    print(json.dumps({'status':result['status'],'plan':plan_pin,'result':pin,'new_Actor':0,'new_DP':0,'new_solver':0}))
if __name__=='__main__':main()
