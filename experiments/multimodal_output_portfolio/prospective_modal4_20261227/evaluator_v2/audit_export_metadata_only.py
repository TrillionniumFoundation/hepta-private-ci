"""Read already returned checkpoint JSON metadata, never NPZ/model/data words."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
ORIGINAL=ROOT.parent/'root_modal4_checkpoint_export_actual_v2/export_originals'
IDENTITY='a43b7cbc0cdc41e49a356c55885228ee2292c1c3e07b73852726c0a6108f99b9'


def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def main():
    originals={};values={}
    for name in ('EXPORT_RESULT.json','MODEL_FREEZE.proposed.json','PROCESS.json',
                 'first_checkpoint_export_v2.RECEIPT.json'):
        raw=(ORIGINAL/name).read_bytes();originals[name]={'path':str(ORIGINAL/name),**pin(raw)}
        values[name]=json.loads(raw)
    frozen=values['MODEL_FREEZE.proposed.json'];value=frozen['value']
    raw=json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')
    if hashlib.sha256(raw).hexdigest()!=IDENTITY or frozen['identity']!=IDENTITY:
        raise ValueError('Actual complete frozen metadata identity')
    if (values['EXPORT_RESULT.json']['model_freeze']!=frozen
            or values['EXPORT_RESULT.json']['passed'] is not True
            or values['first_checkpoint_export_v2.RECEIPT.json']['passed'] is not True):
        raise ValueError('Original returned export and receipt metadata agree')
    expected=(('original_static','baseline',0),('shared_static','shared',9),
              ('independent_direct','direct',9),('development_selected','shared',9))
    if tuple((a['name'],a['phase'],a['mask']) for a in value['arms'])!=expected:
        raise ValueError('Actual four fixed modes, including the duplicate selected arm')
    cp=value['checkpoint'];matrix=value['matrix']
    if (len(cp['arrays'])!=58 or matrix['hard_bundles']!=28 or matrix['hard_payloads']!=112
            or matrix['generation_named']+matrix['public_read_and_promotion_named']!=735
            or matrix['score_named_excluding_release']+77!=353
            or matrix['native_LINEARIZE']!=0 or matrix['q_steps']!=0):
        raise ValueError('Frozen original matrix, not a new evaluated or selected model')
    result={'schema':'ndu.modal4.n7.checkpoint-metadata-readback.v2',
        'complete_JSON_originals':originals,'model_freeze_identity':IDENTITY,
        'actual_stage_B':value['actual_stage_B'],'actual_stage_A':value['actual_stage_A'],
        'actual_checkpoint':{k:cp[k] for k in ('path','bytes','sha256')},
        'actual_arms':value['arms'],'original_matrix':matrix,
        'fixed_N7_counts':{'G_named':735,'G_phases':35,'hard_bundles':28,'hard_payloads':112,
            'S_named':353,'S_phases':30,'physical_ticks':0,'native_sessions':0},
        'actual_normal_and_archive_independent_admission_still_required':True,
        'this_readback_did_not_open_NPZ_or_restore_model':True,
        'new_target_media_embedding_CSV_reads':0,'candidate_imports_or_functions':0,
        'test_selection_or_model_updates':0,
        'scope':'Four previously returned JSON originals and exact metadata arithmetic only; not a complete export audit.'}
    target=ROOT/'CHECKPOINT_ACTUAL_METADATA_READBACK.json'
    raw=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode('utf8')
    with target.open('xb') as out:out.write(raw)
    if target.read_bytes()!=raw:raise OSError('Complete metadata readback')
    print(json.dumps({'result':str(target),**pin(raw),'matrix':result['fixed_N7_counts']}))


if __name__=='__main__':main()
