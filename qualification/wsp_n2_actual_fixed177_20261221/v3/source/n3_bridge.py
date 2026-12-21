"""Retained e6 values and full-input group identity for the new actual Actor call."""
from fractions import Fraction as F
from pathlib import Path,PurePosixPath
import gzip,json,struct
from value_io import need,sha,checked_file
from support_contract import LAWS
from contract import E6_KEY,N2_KEY
from n3_binding import same,parent_complete,bind_numeric_profile

def _unique_n2_artifact_index(items,label):
    need(type(items) is list,'N2 artifact list '+label)
    index={}
    for item in items:
        need(type(item) is dict and type(item.get('name')) is str
             and item['name'] not in index,'N2 unique artifact name '+label)
        need(type(item.get('bytes')) is int and item['bytes']>=0
             and type(item.get('sha256')) is str and len(item['sha256'])==64
             and all(c in '0123456789abcdef' for c in item['sha256']),
             'N2 artifact identity schema '+label)
        index[item['name']]=item
    return index

def bind_n2_action_streams(result,protocol,parent,pins):
    need(parent_complete(parent),'complete original N2 stream parent')
    need(result['scientific_key']==protocol['scientific_key']==parent['key']==N2_KEY,
         'one original N2 stream execution')
    need(parent['protocol_sha256']==pins['N2_PROTOCOL.json']['sha256'],
         'original N2 stream protocol pin')
    need(result['scientific_completed'] is True and type(result['exit_code']) is int
         and result['exit_code']==0 and result['status']=='STORED_EXACT_FULL_SAFE_FAILED',
         'completed original N2 negative result retained')
    pindex=_unique_n2_artifact_index(parent['artifacts'],'parent')
    rindex=_unique_n2_artifact_index(result['retained_scientific_files'],'retained streams')
    need('RESULT_PUBLIC.json' in pindex and same(pindex['RESULT_PUBLIC.json'],pins['N2_RESULT.json']),
         'original N2 parent binds full result')
    for role,name in (('STATE_ACTIONS.u8','N2_STATE_ACTIONS.u8'),('GROUP_ACTIONS.u8','N2_GROUP_ACTIONS.u8')):
        need(role in rindex and role in pindex,'original N2 stream present in both inventories '+role)
        need(same(rindex[role],pins[name]) and same(pindex[role],pins[name]),
             'same original N2 stream bytes in result and parent '+role)
    return True

class SavedE6Bridge:
    def __init__(self,p,binding,cases,profile,cost):
        self.cost=cost;self.p=p;self.root=Path(p['e6_execution_root'])/'work/scientific'
        pins=p['retained_inputs'];raw={k:checked_file(v) for k,v in pins.items()}
        d={k:json.loads(v) for k,v in raw.items() if k.endswith('.json')}
        proto,env,parent,term,r=(d[k] for k in ('E6_PROTOCOL.json','E6_ENVELOPE.json','E6_PARENT.json',
                                              'E6_TERMINAL.json','E6_RESULT.json'))
        for expected,name in ((env['protocol_pin'],'E6_PROTOCOL.json'),(parent['envelope'],'E6_ENVELOPE.json'),
                              (parent['scientific_result'],'E6_RESULT.json'),(term['process_receipt'],'E6_PARENT.json')):
            need(same(expected,pins[name]),'original e6 byte chain '+name)
        need(all(x['scientific_key']==E6_KEY for x in (proto,env,parent,term,r)),'one original e6 execution')
        need(all(parent[k] is True for k in ('success','scientific_completed','collection_complete',
             'worker_body_completed','all_pinned_bytes_unchanged_after','full_scientific_manifest_verified')),
             'completed e6 parent observations')
        need(parent['timeout'] is False and parent['errors']==[] and type(parent['child_exit_code']) is int
             and parent['child_exit_code']==0 and term['success'] is True and term['repeat_forbidden'] is True,
             'original clean nonreplayable e6 completion')
        need(type(term['actual_child_exit_code']) is int and term['actual_child_exit_code']==0
             and term['child_pid']==parent['child_pid'],'same original child terminal')
        need(proto['binding_pin']==p['binding_pin'] and proto['prior177']==p['prior177'],
             'same frozen worlds, saved baselines and original numerical profile')
        need(r['scientific_completed'] is True and r['finalization_complete'] is True
             and r['status']=='COMPLETE_FIXED177_SINGLE_CANDIDATE_DIAGNOSTIC'
             and r['support_cases']==177 and r['support_states']==76984,'whole e6 completion')
        need(r['candidate']['sha256']==proto['candidate_inputs']['checkpoint']['sha256']==
             'e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4','fixed whole e6 reference')
        need(r['all_cases_already_exposed'] is True and r['Fresh6_read'] is False
             and r['evaluation_law_claimed_candidate_own'] is False,'original exposed fixed-law scope')
        need(r['completed_cases']==[x['case_id'] for x in cases],'same177 original case axis')
        self.pins={}
        for item in r['fully_completed_artifacts']:
            n=item['path'];rel=PurePosixPath(n)
            need(not rel.is_absolute() and '..' not in rel.parts and n not in self.pins,'unique relative original artifact')
            self.pins[n]={'path':str(self.root/n),'bytes':item['bytes'],'sha256':item['sha256']}
        stored_profile=json.loads(checked_file(self.pins['NUMERIC_PROFILE_BEFORE.json']))
        bind_numeric_profile(profile,stored_profile)
        self.axes=d['CASE_AXIS.private.json'];manifest=d['MANIFEST.json']
        for name in ('CASE_AXIS.private.json','ROW_TO_GROUP.u32le','EXPORT_PROTOCOL_FROZEN.json'):
            need(same(manifest[name],pins[name]),'unaltered full-group archive member '+name)
        need(same(manifest['ORIGINAL_E6_RESULT.json'],pins['E6_RESULT.json'])
             and same(manifest['ORIGINAL_R3_RESULT.json'],p['prior177']['result']),'group export source identities')
        need(len(self.axes)==177,'all original case axis metadata')
        off=0
        for i,(axis,rec) in enumerate(zip(self.axes,cases)):
            need(axis['ordinal']==i and axis['case_id']==rec['case_id'] and axis['states']==rec['states']
                 and axis['first_global_row']==off,'complete state-order join')
            for role in ('H48','forward','actions'):
                item=axis[role];need(same(item,self.pins[item['path']]),'saved actual e6 source '+role)
            off+=rec['states']
        need(off==76984 and len(raw['ROW_TO_GROUP.u32le'])==307936,'complete row extent')
        self.ids=struct.unpack('<76984I',raw['ROW_TO_GROUP.u32le'])
        self.group_safe=raw['SAFE_GROUPS.u8'];self.row_safe=raw['SAFE_ROWS.u8']
        self.n2_rows=raw['N2_STATE_ACTIONS.u8'];self.n2_groups=raw['N2_GROUP_ACTIONS.u8']
        need(len(self.group_safe)==len(self.n2_groups)==48139 and len(self.row_safe)==len(self.n2_rows)==76984,
             'complete exact-score/safety arrays')
        need(all(0<x<64 for x in self.group_safe+self.row_safe)
             and all(0<=x<6 for x in self.n2_rows+self.n2_groups),'stored action and mask domains')
        np=d['N2_PROTOCOL.json'];nr=d['N2_RESULT.json'];safe=d['SAFE_RESULT.json'];sp=d['SAFE_PARENT.json']
        for role,name in (('SAFE_GROUPS','SAFE_GROUPS.u8'),('SAFE_ROWS','SAFE_ROWS.u8'),
                          ('SAFE_RESULT','SAFE_RESULT.json'),('SAFE_PROTOCOL','SAFE_PROTOCOL.json')):
            need(same(np['shared_inputs'][role],pins[name]),'same N2 full safety inputs '+role)
        need(parent_complete(sp) and sp['protocol_sha256']==pins['SAFE_PROTOCOL.json']['sha256'],
             'completed full-six safety computation')
        need(same({x['name']:x for x in sp['artifacts']}['RESULT_PUBLIC.json'],pins['SAFE_RESULT.json']),
             'full-six parent binds result')
        need(safe['scientific_completed'] is True and safe['original_required_allowed_retained'] is True
             and safe['complete_groups']==48139 and safe['complete_states']==76984,'complete filtered safety goal')
        for role,name in (('FULL_GROUP_ALLOWED_MASK.u8','SAFE_GROUPS.u8'),('FULL_ROW_ALLOWED_MASK_AFTER_OLD.u8','SAFE_ROWS.u8')):
            need(same({x['name']:x for x in safe['artifacts']}[role],pins[name]),'exact old safe mask '+role)
        bind_n2_action_streams(nr,np,d['N2_PARENT.json'],pins)
        self.actions=[None]*48139;self.row_unsafe=[];self.action_differences=[];self.rows_done=0
        self.meta={'original_e6_result':pins['E6_RESULT.json'],'original_e6_protocol':pins['E6_PROTOCOL.json'],
            'old_values_recomputed':False,'old_Actor_calls':0,'old_DP_calls':0,'all_worlds_exposed':True,
            'N2_exact_fullsafe_failure_retained':True,'required_allowed_intersection_retained':True,
            'full_group_archive_recomputed':False,'full_group_keys_read_in_N3':False}

    def case(self,ordinal,rec,masks):
        n=rec['states'];prefix='cases/%03d_%s'%(ordinal,rec['case_id']);readpins=[]
        name=prefix+'/candidate_ACTIONS.u8';a=list(checked_file(self.pins[name]));readpins.append(self.pins[name])
        need(len(a)==n and all(0<=v<6 and masks[j][v] for j,v in enumerate(a)),'saved e6 legal actions')
        self.cost['e6_saved_action_rows_read']+=n;values={}
        for law in LAWS:
            name=prefix+'/candidate_'+law+'_VALUES.json.gz';pin=self.pins[name]
            obj=json.loads(gzip.decompress(checked_file(pin)));readpins.append(pin)
            need(obj['case_id']==rec['case_id'] and obj['root']==rec['root'] and obj['law']==law
                 and obj['arm']=='support1_candidate' and len(obj['values_exact'])==n,'exact e6 value axes')
            values[law]=[F(x) for x in obj['values_exact']]
            self.cost['e6_exact_value_fraction_parses']+=n;self.cost['e6_value_files_read']+=1
        return {'actions':a,'values':values,'pins':readpins}

    def bind_current_inputs(self,ordinal,hpin,arr):
        axis=self.axes[ordinal];n=axis['states']
        need(same(hpin,axis['H48']),'current same-call H48 exactly matches original e6 capture pin')
        self.cost['same_call_H48_artifact_identity_checks']+=1
        terminal=arr[:,4:6].copy(order='C').tobytes(order='C')
        need(len(terminal)==axis['projected_terminal_bytes']==16*n
             and sha(terminal)==axis['projected_terminal_sha256'],'same two fixed terminal score words')
        self.cost['fixed_terminal_projection_identity_checks']+=1
        return {'H48_identity_method':'full retained artifact size/SHA against original completed e6 manifest',
                'original_H48':axis['H48'],'new_H48':hpin,'fixed_terminal_projection_sha256':sha(terminal),
                'H48_or_terminal_numerical_recomputation':False,'original_mask_source':'same frozen world raw masks'}

    def bind_actions(self,ordinal,actions,masks):
        axis=self.axes[ordinal];off=axis['first_global_row'];need(off==self.rows_done,'sequential full-state coverage')
        local=[];changed=[]
        for j,a in enumerate(actions):
            row=off+j;gid=self.ids[row];need(0<=gid<48139,'valid full-input group id')
            legal=sum((1<<k) for k,v in enumerate(masks[j]) if v)
            rs=self.row_safe[row];gs=self.group_safe[gid]
            need(rs&~legal==0 and gs&~rs==0,'same legal mask and group safety intersection')
            self.cost['group_join_rows']+=1
            if self.actions[gid] is None:
                self.actions[gid]=a;self.cost['actual_group_first_actions']+=1
            else:
                need(self.actions[gid]==a,'same full-input group must have one actual NumPy action')
                self.cost['actual_group_repeat_consistency_checks']+=1
            self.cost['actual_row_safe_membership_checks']+=1;self.cost['N2_exact_action_row_comparisons']+=1
            if not rs&(1<<a):local.append([row,gid,a,rs]);self.row_unsafe.append([row,gid,a,rs])
            if self.n2_rows[row]!=a:changed.append([row,gid,self.n2_rows[row],a]);self.action_differences.append(changed[-1])
        self.rows_done+=len(actions)
        return {'unsafe_rows':local,'actual_vs_N2_exact_action_changes':changed,
                'finite_unsafe_actions_do_not_stop_fixed_policy_value_diagnostic':True}

    def finish(self,out):
        need(self.rows_done==76984 and all(a is not None for a in self.actions),'complete group and row coverage')
        unsafe=[];changed=[]
        for gid,a in enumerate(self.actions):
            self.cost['actual_group_safe_membership_checks']+=1;self.cost['N2_exact_group_action_comparisons']+=1
            if not self.group_safe[gid]&(1<<a):unsafe.append([gid,a,self.group_safe[gid]])
            if a!=self.n2_groups[gid]:changed.append([gid,self.n2_groups[gid],a])
        out.save('ACTUAL_GROUP_ACTIONS.u8',bytes(self.actions))
        out.json('ACTUAL_FULL_SAFE_AND_NUMERIC_DIFFERENCES.private.json.gz',
            {'unsafe_groups':unsafe,'unsafe_rows':self.row_unsafe,'group_action_changes':changed,
             'row_action_changes':self.action_differences},True)
        return {'complete':True,'groups':48139,'states':76984,'unsafe_groups':len(unsafe),'unsafe_states':len(self.row_unsafe),
            'actual_vs_N2_exact_different_groups':len(changed),'actual_vs_N2_exact_different_rows':len(self.action_differences),
            'all_groups_safe':not unsafe,'all_rows_safe':not self.row_unsafe,'required_allowed_filter_retained':True,
            'same_H_mask_and_terminal_identity_bound':True,'general_NDU_or_deployment_admission':False,
            'unsafe_does_not_prove_root_value_decrease':True,'N2_negative_original_result_unchanged':True}
