"""Independent identity-only inventory join and prospective evaluation scope."""
import csv
import hashlib
import io
import json
from fractions import Fraction as F
from pathlib import Path

ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent
A=BASE/'ndu_withheld_metadata_audit_v1'
D=BASE/'ndu_text_block_prospective_evaluation_v2'
CHECKS=[]

def check(ok,label):
    CHECKS.append({'check':label,'passed':bool(ok)})
    if not ok: raise ValueError(label)

def read(p): return json.loads(Path(p).read_bytes())

def pin(p):
    b=Path(p).read_bytes()
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def main():
    for directory in (A,D):
        for member in read(directory/'MANIFEST.json')['members']:
            check(pin(member['path'])=={k:member[k]for k in ('bytes','sha256')},'Frozen delivered member '+str(member['path']))
    for member in read(A/'SOURCE_PINS.json')['inputs']:
        check(pin(member['path'])=={k:member[k]for k in ('bytes','sha256')},'Original input pin '+str(member['path']))
    m=A/'metadata_originals'
    info=list(csv.DictReader(io.StringIO((m/'EPIC_100_video_info.csv').read_text())))
    split=list(csv.DictReader(io.StringIO((m/'epic_100_splits.csv').read_text())))
    publisher=list(csv.DictReader(io.StringIO((m/'publisher_md5.csv').read_text())))
    I={r['video_id']:r for r in info};S={r['video_id']:r for r in split}
    P={Path(r['file_remote_path']).stem:r for r in publisher if Path(r['file_remote_path']).suffix.lower()=='.mp4'}
    check(len(info)==len(I)==len(split)==len(S)==len(P)==700 and len(publisher)==3375,'All original table rows and unique videos')
    check(set(I)==set(S)==set(P),'Complete three-table identity join')
    exposures=read(A/'EXPOSURE_LEDGER.json')
    groups={r['participant_id']for r in exposures['known_rows']}
    by_cohort={k:{r['participant_id']for r in exposures['known_rows']if r['cohort']==k}for k in ('original16','range_development16')}
    check(len(groups)==32 and all(len(s)==16 for s in by_cohort.values()) and not set.intersection(*by_cohort.values()),'Two distinct exposed participant lists')
    check(groups==set(exposures['participant_wide_exclusion']),'Participant-wide exclusion')
    inventory={r['episode_id']:r for r in read(A/'CANDIDATE_INVENTORY.metadata.json')['rows']}
    remaining=[]
    for vid,r in I.items():
        s=S[vid];p=P[vid];candidate=inventory[vid]
        group=vid.split('_',1)[0]
        eligible=(s['ar_train']=='TRUE' or s['ar_val']=='TRUE') and F(r['duration'])>=F(6,5) and group not in by_cohort['original16']
        accepted=eligible and group not in groups
        check(candidate['original_registry_eligible']==eligible and candidate['not_excluded_by_known_metadata']==accepted,'Independent eligibility '+vid)
        check(candidate['participant_id']==group and candidate['publisher_md5']==p['md5'] and candidate['publisher_version']==p['version'] and candidate['duration_word']==r['duration'],'Original publisher identity '+vid)
        if accepted: remaining.append(vid)
    check(sorted(remaining)==['P17_01','P17_02','P17_03','P17_04','P37_101','P37_102','P37_103'],'Exact residual seven videos')
    residual=read(A/'RESIDUAL_INVENTORY_AND_GATES.json')
    check({r['episode_id']for r in residual['rows']}==set(remaining) and residual['remaining_group_count_upper_bound']==2,'Original four-group design unsatisfiable')
    proposal=read(D/'IDENTITY_SELECTION_INPUT.proposed.json')
    check([r['episode_id']for r in proposal['test_proposed']]==['P17_01','P37_101'],'Deterministic identity-only proposal')
    check({p for ids in proposal['entire_participant_embargo'].values()for p in ids}==set(remaining),'Whole-participant test exclusion')
    check([r['episode_id']for r in proposal['train']]==['P25_05','P30_113'],'Training uses declared development')
    check(proposal['authority']=='DENY_ALL' and proposal['science_authorized'] is False,'No premature scientific run')
    check(exposures['complete_for_all_historical_project_or_owner_data_access'] is False and exposures['foundation_pretraining_overlap']=='UNKNOWN','Historical uncertainty not relabelled')
    result={'schema':'ndu.root.metadata-and-prospective-scope-review.v1','passed':True,'checks':len(CHECKS),
        'source_audit_manifest':pin(A/'MANIFEST.json'),'prospective_v2_manifest':pin(D/'MANIFEST.json'),
        'official_video_rows':700,'publisher_rows':3375,'exposed_participants':32,
        'remaining_videos':remaining,'remaining_participants':['P17','P37'],
        'four_new_participant_v1_fulfilled':False,'four_new_participant_v1_impossible_in_frozen_inventory':True,
        'new_metadata_media_target_encoder_generation_calls':0,
        'root_scope_decision':'Prepare an honest forward evaluation after development freezes; report disjointness from the two bound manifests and unknown wider history/pretraining. Complete project-wide never-label-read proof is not a required or claimed gate.',
        'science_started_by_this_review':False,'pending_actual_execution':['final training checkpoint','new private/public producer','frozen test runner and call budget'],
        'population_or_unseen_training_claim':False}
    (ROOT/'RESULT.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
    (ROOT/'CHECKS.json').write_text(json.dumps(CHECKS,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:result[k]for k in ('passed','checks','remaining_videos','science_started_by_this_review')},ensure_ascii=False))

if __name__=='__main__':main()
