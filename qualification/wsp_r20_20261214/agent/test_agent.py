"""Fault injection against isolated copies of the real pinned adapter. No production I/O."""
import copy
import json
from pathlib import Path
import struct
import sys
import agent as a
from fresh import assess, qualify
from native import Engine, Rejected, digest, prepare_tape, require


class MemoryDocument:
    def __init__(self,data):
        self.data=data

    def __truediv__(self, other):
        return self

    def read_bytes(self):
        return self.data


def check(ref,kernels):
    registry=a.read_registry()
    model=a.Circuit(ref)
    src=model.a.raw
    native=Engine(kernels)
    plan=a.propose(model,registry)
    checks={}
    def reject(name,reason,op):
        try:
            op()
        except Rejected as err:
            require(str(err)==reason,name+'_REASON')
            checks[name]=reason
            return
        raise RuntimeError(name+'_ACCEPTED')
    reject('changed_source','UNREGISTERED_CHECKPOINT',lambda:a.source_check(src[:-1]+bytes([src[-1]^1])))
    reject('wrong_native_object','HIA_OBJECT_PIN',lambda:Engine(MemoryDocument(b'native object substitute')))
    reject('duplicate_key','DUPLICATE_KEY',lambda:a.strict_json(b'{"version":1,"version":2}'))
    # Recompute a plausible top-level digest after making a false statement.
    fake=copy.deepcopy(plan)
    fake['inspection']['fit']['hits']+=1
    fake['evidence_sha256']=digest(a.canonical(fake['inspection']))
    invalid={'self_hashed_evidence':fake}
    for label,key,val in [('forbidden_opcode','operation','EDIT_ACT'),('relabeled_control','role','matched_control'),
                          ('invented_target','expected_sha256','0'*64),('support_outside_allowlist','columns',[915]),
                          ('wrong_word_count','expected_words',7)]:
        doc=copy.deepcopy(plan)
        doc['operations'][0][key]=val
        invalid[label]=doc
    fake=copy.deepcopy(plan)
    fake['operations'].pop()
    invalid['omitted_comparator']=fake
    fake=copy.deepcopy(plan)
    fake['new_day']={'status':'VERIFIED','passes':True}
    invalid['self_declared_pass']=fake
    fake=copy.deepcopy(plan)
    fake['limits']['max_words']=100
    invalid['budget_override']=fake
    for label,wrong in invalid.items():
        reject(label,'PLAN_NOT_RECOMPUTED',lambda:a.execute(model,registry,native,wrong,ref))
    require(native.forwards==0,'REJECT_BEFORE_NATIVE')
    reject('fake_new_day','UNATTESTED_NEW_DAY',lambda:assess(ref,model,{},'keep8',
        MemoryDocument(b'{"verified_after":true,"status":"VERIFIED","passes":true}')))
    require(assess(ref,model,{},'keep8',None)['passes'] is None,'ABSENCE_NOT_FAILURE')

    name,tape,target,reference=next(a.generate(model,registry))
    require(name=='keep8' and len(tape)==96,'TEST_FIXTURE')
    builder=bytearray(src)
    for index,old,new in struct.iter_unpack('<III',tape):
        struct.pack_into('<I',builder,472+4*index,new)
    require(digest(builder)==target,'FIXTURE_PIN')
    for label,i in [('act_guard',0),('scorer1_guard',67),('off_support',1610)]:
        im=bytearray(builder)
        im[472+i*4]^=1
        reject(label,'WRITE_SCOPE',lambda:prepare_tape(src,im,a.SUPPORTS['keep8'],digest(im)))
    reject('destination_pin','CANDIDATE_PIN',lambda:prepare_tape(src,builder,a.SUPPORTS['keep8'],'0'*64))

    # Corrupt the last entry only. Earlier valid writes must not be applied.
    index,old,new=struct.unpack('<III',tape[-12:])
    require(index==2378,'B3_WORD')
    for label,change in [
        ('stale_final_word',(index,old^1,new)),('word_outside_image',(2379,old,new)),
        ('nonfinite_destination',(index,old,0x7f800000)),('no_change',(index,old,old)),
        ('duplicate_index',struct.unpack('<III',tape[-24:-12])),
        ('reversed_last_index',struct.unpack('<III',tape[:12]))]:
        changed=tape[:-12]+struct.pack('<III',*change)
        work=bytearray(src)
        require(native.raw(work,changed,0)==1 and work==src,'NONATOMIC_'+label)
        checks[label]='HIA_REJECT_UNCHANGED'
    work=bytearray(src)
    struct.pack_into('<I',work,472,0x7fc00000)
    prior=bytes(work)
    require(native.raw(work,tape,0)==1 and work==prior,'NONFINITE_LOCKED')
    checks['untouched_nonfinite']='HIA_REJECT_UNCHANGED'
    work=bytearray(src)
    require(native.raw(work,tape,1)==1 and work==src,'PREMATURE_INVERSE')
    checks['inverse_before_forward']='HIA_REJECT_UNCHANGED'
    require(native.raw(work,tape,0)==0 and work==builder,'RAW_FORWARD')
    require(native.raw(work,tape,0)==1 and work==builder,'DUPLICATE_APPLICATION')
    require(native.raw(work,tape,1)==0 and work==src,'RAW_INVERSE')
    checks['double_application']='HIA_REJECT_AND_RESTORED'
    reject('after_write_wrong_hash','HIA_TARGET_MISMATCH',
           lambda:native.preview(src,tape,'0'*64,lambda _:None))
    require(native.forwards==native.inverses==1,'ERROR_ROLLBACK')
    reject('failure_on_eighth_arm','INJECTED_REVIEW_FAILURE',
           lambda:a.execute(model,registry,native,plan,ref,inject='fail_during_review'))
    require(native.forwards==native.inverses==9 and native.chosen==0,'BATCH_ROLLBACK')
    result=a.execute(model,registry,native,plan,ref)
    require(result['source_after']==result['source_before']==a.SOURCE,'SOURCE_RESTORED')
    saved=a.strict_json((a.HERE/'receipt.json').read_bytes())
    a.check_document(saved,result,'REPLAY_MISMATCH')
    fake=copy.deepcopy(saved)
    fake['decision']['action']='OFFLINE_REVIEW_ONLY'
    reject('forged_verdict','RECEIPT_MISMATCH',lambda:a.check_document(result,fake,'RECEIPT_MISMATCH'))
    fake=copy.deepcopy(saved)
    fake['metrics']['keep8']['held']['pair']-=.1
    reject('forged_metric','RECEIPT_MISMATCH',lambda:a.check_document(result,fake,'RECEIPT_MISMATCH'))
    require(native.minimum([7,2,2,5])==1,'HIA_STABLE_TIE')
    require(native.minimum([8,5,1,4])==2,'HIA_INTERIOR_WINNER')
    # Synthetic branch tests only. No synthetic score enters the real eligibility path.
    fake_panels=copy.deepcopy(result['metrics'])
    for k in a.SUPPORTS:
        fake_panels[k]['validation']['flips']=1
    require(a.nominate(native,fake_panels)['choice'] is None,'NO_ELIGIBLE')
    row={'pair_loss':.4,'nll':1.,'flips_all':0,'known':2,'pairs':1}
    sample={'keep8':row,'source':{'pair_loss':.6,'nll':2.},
            'external_quarter':{'pair_loss':.55,'nll':1.8},
            'external_eighth':{'pair_loss':.5,'nll':1.5}}
    require(qualify(sample,'keep8'),'SYNTHETIC_BRANCH')
    row['flips_all']=1
    require(not qualify(sample,'keep8'),'FRESH_RETENTION')
    test_history=copy.deepcopy(result['metrics'])
    for n in ('external_quarter','external_eighth'):
        test_history[n]['held']=test_history['source']['held']
    demo={'keep8':{'original_row_budget':True}}
    for fresh,expected in [
        ({'status':'UNAVAILABLE'},'RETAIN_SOURCE'),
        ({'status':'VERIFIED','proposal':'free7','passes':True},'RETAIN_SOURCE'),
        ({'status':'VERIFIED','proposal':'keep8','passes':False},'RETAIN_SOURCE'),
        ({'status':'VERIFIED','proposal':'keep8','passes':True},'OFFLINE_REVIEW_ONLY')]:
        require(a.disposition('keep8',test_history,demo,fresh)['action']==expected,'EXIT_BRANCH')
    require((ref/'WSP12/review/source/latest.safetensors').read_bytes()==src,'CHECKPOINT_FINAL')
    return dict(rejected_cases=checks,rejection_count=len(checks),
                hia_rejected_without_mutation=sum(x=='HIA_REJECT_UNCHANGED' for x in checks.values()),
                preview_inverses_before_clean_run=9,clean_previews=8,clean_verified_inverses=8,
                raw_double_apply_inverse=1,held_result_reproduced=True,synthetic_exit_paths=4,
                source_after=digest(src),emitted_parameter_bytes=0,deployment_authorized=False)


if __name__=='__main__':
    print(json.dumps(check(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=2))
