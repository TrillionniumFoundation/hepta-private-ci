"""Metadata/byte-copy preparation only; never opens the five scientific payloads."""
from pathlib import Path
import hashlib
import json
import os

ROOT=Path(__file__).absolute().parent
OLD=ROOT.parent/'belief49_shared_head_feasibility_v1'
REMOTE='/home/qian-qi/wsp0b80-b49-shared-head-exact-active-repair-v1'
ACTIVE=[1852,1786,960,1551,1762,367,236,1905,392,1534,263,1248,961,792,
        906,1778,1717,1913,1781,1944,1698,92,1448]
EXPECTED={'protocol':(8248,'d7743dca45e5d4e2dfdbbfe2e7ca8bcb060b587238f31740e1d651c1a95ddbb5'),
          'top_result':(13229,'10b02d03d5e75e72256f43926e4154ddf6093b20f759eb9c57d0641e6465c615')}


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def write(path,raw):
    if len(raw)>1<<20:raise ValueError('metadata per-file cap')
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view[:65536])
            if n<=0:raise ValueError('complete metadata write')
            view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)


def main():
    metadata=ROOT/'metadata';metadata.mkdir(mode=0o700,exist_ok=True)
    paths=dict(protocol=OLD/'REAL_PROTOCOL_FROZEN.json',
        top_result=OLD/'real_execution_v1/downloaded_output/RESULT.json',
        terminal=OLD/'real_execution_v1/H_ORIGINAL_TERMINAL.json',
        request=OLD/'REAL_H_REQUEST_FROZEN.json',start=OLD/'real_execution_v1/H_ORIGINAL_START.json',
        proposal=OLD/'real_execution_v1/downloaded_output/solve/SOLE_PROPOSAL.private.json')
    for phase in ('prepare','solve','actual'):
        for kind,basename in (('result','RESULT.json'),('seal','PHASE_SEAL.json')):
            paths[phase+'_'+kind]=OLD/'real_execution_v1/downloaded_output'/phase/basename
    refs={};values={};total=0
    for name,path in paths.items():
        n=path.stat().st_size
        if n>1<<20 or total+n>2<<20:raise ValueError('metadata preparation aggregate cap')
        raw=path.read_bytes();total+=len(raw)
        if len(raw)!=n:raise ValueError('metadata extent changed')
        if name in EXPECTED and (len(raw),hashlib.sha256(raw).hexdigest())!=EXPECTED[name]:
            raise ValueError('fixed predecessor identity')
        basename='OLD_'+name.upper()+'.private.json';write(metadata/basename,raw)
        refs[name]=dict(path=REMOTE+'/metadata/'+basename,**pin(raw))
        if name in ('protocol','top_result'):values[name]=json.loads(raw)
    old=values['protocol'];top=values['top_result']
    if old['event_key']!='wsp0b80-b49-shared-head-real-once-v1' or top['actual_teacher_realized'] is not False:
        raise ValueError('fixed original failed attempt')
    prepared=top['phases']['prepare'];roles=('hidden','scores','axis','parent','system')
    payloads={role:prepared['files'][role] for role in roles}
    index=dict(schema='hepta.b49-exact-active-inputs.v1',old_root=old['root'],old_event_key=old['event_key'],
        old_job_id='1a29e8e91f9-d253-b7bd',active_indices=ACTIVE,metadata=refs,payloads=payloads,
        prior_source_files=old['source_files'],worlds=177,support_states=1236,inequalities=1977,
        variable_parameters=49,protected_parameters=147,
        declared_payload_bytes=sum(ref['bytes'] for ref in payloads.values()),
        original_inputs_remain_at_their_fixed_ROG_paths=True,metadata_only_preparation=True,
        actual_payload_reads=0,new_QP=0,new_candidate=0)
    raw=(json.dumps(index,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    write(ROOT/'INPUT_INDEX_FROZEN.json',raw)
    profile=OLD/'source_review_v1/metadata/ORIGINAL_NUMERIC_PROFILE.json'
    praw=profile.read_bytes()
    if pin(praw)!={key:old['original_numeric_profile'][key] for key in ('bytes','sha256')}:
        raise ValueError('original complete numerical profile')
    write(metadata/'ORIGINAL_NUMERIC_PROFILE.json',praw)
    print(json.dumps(dict(metadata_files=len(refs)+1,index=pin(raw),metadata_bytes=total+len(praw),
        declared_payload_files=5,declared_payload_bytes=index['declared_payload_bytes'],
        actual_payload_reads=0,target_imports=0),sort_keys=True))


if __name__=='__main__':main()
